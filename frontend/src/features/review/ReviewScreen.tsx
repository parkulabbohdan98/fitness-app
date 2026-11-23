// Екран огляду результату аналізу (Б-9, issue #173). Дані — AnalysisResult з docs/team/contract.md §2.
// Підсумок → відео з лініями тіла → помилки → графіки → таблиця по повтореннях.
// Клік по помилці, повторенню чи графіку перемотує відео на відповідний момент.

import { useMemo, useRef, useState } from "react";

import { EXERCISE_NAMES, videoUrl, type AnalysisResult } from "../../api";
import MistakeList from "./MistakeList";
import RepTable from "./RepTable";
import SeriesChart from "./SeriesChart";
import { defaultRuleCode, formatDegrees, REP_ANGLE_NAMES, repAt, ruleNorm, verdict } from "./model";
import "./review.css";

export interface ReviewScreenProps {
  analysisId: string;
  result: AnalysisResult;
}

export default function ReviewScreen({ analysisId, result }: ReviewScreenProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [selectedRule, setSelectedRule] = useState<string | null>(() => defaultRuleCode(result));

  // Контракт: rendered_video може бути null, якщо рендер не вдався, — тоді показуємо оригінал
  const hasRendered = Boolean(result.rendered_video);
  const src = videoUrl(analysisId, hasRendered ? "rendered" : "original");
  const summary = verdict(result);
  const activeRep = repAt(result.reps, currentTime)?.index ?? null;
  const t = result.series.t ?? [];
  const repSeries = result.series[result.rep_angle] ?? [];
  const rule = result.rules.find((r) => r.code === selectedRule) ?? null;

  const badReps = useMemo(
    () => new Set(result.reps.filter((rep) => rep.mistakes.length > 0).map((rep) => rep.index)),
    [result.reps],
  );
  const ruleBadReps = useMemo(
    () =>
      new Set(
        result.reps.filter((rep) => rep.mistakes.some((m) => m.code === selectedRule)).map((rep) => rep.index),
      ),
    [result.reps, selectedRule],
  );
  const markers = useMemo(
    () =>
      result.reps.flatMap((rep) =>
        rep.mistakes
          .filter((m) => m.code === selectedRule)
          .map((m) => ({
            t: m.worst_s,
            v: m.value,
            label: `Повторення ${rep.index}: +${formatDegrees(m.excess)}°`,
          })),
      ),
    [result.reps, selectedRule],
  );

  function seek(time: number) {
    setCurrentTime(time);
    const video = videoRef.current;
    if (!video) return;
    video.currentTime = time;
    video.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
  }

  return (
    <section className="stack review">
      <header className="card stack review-summary">
        <p className="muted">{EXERCISE_NAMES[result.exercise] ?? result.exercise}</p>
        <div className="review-headline">
          <h1>Повторень: {result.rep_count}</h1>
          <span className={`badge ${summary.tone}`}>{summary.text}</span>
        </div>
        <p className="muted">
          Тривалість {result.duration_s.toFixed(1)} с · знято {result.side === "right" ? "справа" : "зліва"}
        </p>
        {result.warnings.length > 0 && (
          <ul className={result.usable ? "review-warnings" : "review-warnings unusable"} role="alert">
            {!result.usable && <li className="warning">Результат може бути неточним:</li>}
            {result.warnings.map((w) => (
              <li key={w} className="warning">
                {w}
              </li>
            ))}
          </ul>
        )}
      </header>

      {src && (
        <div className="stack review-video">
          <video
            ref={videoRef}
            className="video"
            src={src}
            controls
            playsInline
            preload="metadata"
            onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
            onSeeked={(e) => setCurrentTime(e.currentTarget.currentTime)}
          />
          {!hasRendered && <p className="muted">Відео з лініями тіла зробити не вдалося — показано оригінал.</p>}
        </div>
      )}

      <MistakeList result={result} selectedRule={selectedRule} onSelectRule={setSelectedRule} onSeek={seek} />

      <section className="stack review-section" aria-labelledby="review-charts">
        <h2 id="review-charts">Графіки</h2>
        <div className="card">
          <SeriesChart
            title={`${REP_ANGLE_NAMES[result.rep_angle] ?? result.rep_angle}, смуги — повторення`}
            t={t}
            values={repSeries}
            duration={result.duration_s}
            reps={result.reps}
            badReps={badReps}
            currentTime={currentTime}
            onSeek={seek}
          />
        </div>
        {result.rules.length > 0 && (
          <div className="card stack">
            <div className="review-rule-tabs" role="group" aria-label="Правило на графіку">
              {result.rules.map((r) => (
                <button
                  key={r.code}
                  type="button"
                  className="chip"
                  aria-pressed={r.code === selectedRule}
                  onClick={() => setSelectedRule(r.code)}
                >
                  {r.name}
                </button>
              ))}
            </div>
            {rule && (
              <>
                <SeriesChart
                  title={`${rule.name}: норма ${ruleNorm(rule)}, зафарбовано — за межею`}
                  t={t}
                  values={result.series[rule.series] ?? []}
                  duration={result.duration_s}
                  reps={result.reps}
                  badReps={ruleBadReps}
                  limit={rule.limit}
                  direction={rule.direction}
                  markers={markers}
                  currentTime={currentTime}
                  onSeek={seek}
                />
                <p className="muted">{rule.tip}</p>
              </>
            )}
          </div>
        )}
      </section>

      <RepTable reps={result.reps} rules={result.rules} activeRep={activeRep} onSeek={seek} />
    </section>
  );
}
