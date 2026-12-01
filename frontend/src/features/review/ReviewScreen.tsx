// Екран огляду результату аналізу (Б-9, issue #173). Дані — AnalysisResult з docs/team/contract.md §2.
// Підсумок → відео з лініями тіла і смугою повторень → помилки → графіки → таблиця по повтореннях.
// Клік по помилці, повторенню чи графіку перемотує відео на відповідний момент.
// Вигляд — docs/design-system.pen, екран «Review · розбір».

import { Activity } from "lucide-react";
import { useMemo, useRef, useState } from "react";

import { EXERCISE_NAMES, videoUrl, type AnalysisResult } from "../../api";
import { Alert, Chip, Tag } from "../../components/ui";
import { ScreenHeader } from "../../components/ui/layout";
import { clock, dayLabel, plural } from "../../lib/format";
import MistakeList from "./MistakeList";
import RepTable from "./RepTable";
import SeriesChart from "./SeriesChart";
import { defaultRuleCode, formatDegrees, formatTime, REP_ANGLE_NAMES, repAt, ruleNorm, verdict } from "./model";
import "./review.css";

export interface ReviewScreenProps {
  analysisId: string;
  result: AnalysisResult;
  /** Коли зроблено аналіз (для шапки); необовʼязково */
  createdAt?: string;
}

const VERDICT_TONES = { ok: "ok", bad: "error", warn: "warn" } as const;

export default function ReviewScreen({ analysisId, result, createdAt }: ReviewScreenProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [selectedRule, setSelectedRule] = useState<string | null>(() => defaultRuleCode(result));

  // Контракт: rendered_video може бути null, якщо рендер не вдався, — тоді показуємо оригінал
  const hasRendered = Boolean(result.rendered_video);
  const src = videoUrl(analysisId, hasRendered ? "rendered" : "original");
  const summary = verdict(result);
  const current = repAt(result.reps, currentTime);
  const activeRep = current?.index ?? null;
  const t = result.series.t ?? [];
  const repSeries = result.series[result.rep_angle] ?? [];
  const rule = result.rules.find((r) => r.code === selectedRule) ?? null;
  const span = result.duration_s > 0 ? result.duration_s : 1;
  const nowMistake = current?.mistakes[0]
    ? result.rules.find((r) => r.code === current.mistakes[0].code)?.name ?? null
    : null;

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

  const pct = (s: number) => `${(Math.min(Math.max(s, 0), span) / span) * 100}%`;

  return (
    <div className="stack review">
      <ScreenHeader
        back="/history"
        aside={createdAt && <span className="muted small">{`${dayLabel(createdAt)}, ${clock(createdAt)}`}</span>}
        eyebrow={EXERCISE_NAMES[result.exercise] ?? result.exercise}
      />

      <header className="review-summary">
        <div className="review-headline">
          <h1 className="review-count">
            <strong>{result.rep_count}</strong>{" "}
            <span>{plural(result.rep_count, "повторення", "повторення", "повторень")}</span>
          </h1>
          <Tag tone={VERDICT_TONES[summary.tone]}>{summary.text}</Tag>
        </div>
        <p className="muted small">
          Тривалість {result.duration_s.toFixed(1)} с · знято {result.side === "right" ? "справа" : "зліва"}
        </p>
        {result.source === "live" && (
          <p className="muted small">Тут усі спроби. Наживо лічильник зараховує лише чисті повторення, тож там число може бути меншим.</p>
        )}
        {result.warnings.length > 0 && (
          <Alert
            tone={result.usable ? "warn" : "error"}
            title={result.usable ? "Зверни увагу" : "Результат може бути неточним:"}
            role="alert"
          >
            <ul>
              {result.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </Alert>
        )}
      </header>

      {src && (
        <div className="review-video">
          <div className="review-player">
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
            <div className="review-player-pills" aria-hidden>
              {hasRendered && (
                <span className="review-pill">
                  <Activity /> Лінії тіла
                </span>
              )}
              {nowMistake && <span className="review-pill error">{nowMistake}</span>}
            </div>
          </div>
          {!hasRendered && <p className="muted small">Відео з лініями тіла зробити не вдалося — показано оригінал.</p>}
          {result.reps.length > 0 && (
            <div className="review-timeline" role="group" aria-label="Повторення на відео">
              <span className="review-timeline-track" />
              {result.reps.map((rep) => (
                <button
                  key={rep.index}
                  type="button"
                  className={badReps.has(rep.index) ? "review-timeline-rep bad" : "review-timeline-rep"}
                  style={{ left: pct(rep.start_s), width: `calc(${pct(rep.end_s)} - ${pct(rep.start_s)})` }}
                  aria-label={`Повторення ${rep.index}`}
                  onClick={() => seek(rep.start_s)}
                />
              ))}
              <span className="review-timeline-now" style={{ left: pct(currentTime) }} />
            </div>
          )}
          <div className="review-time mono muted">
            <span>
              {formatTime(currentTime)}
              {activeRep !== null && ` · повторення ${activeRep}`}
            </span>
            <span>{formatTime(result.duration_s)}</span>
          </div>
        </div>
      )}

      <MistakeList result={result} selectedRule={selectedRule} onSelectRule={setSelectedRule} onSeek={seek} />

      <section className="stack review-section" aria-labelledby="review-charts">
        <h2 id="review-charts" className="section-title">
          Графіки
        </h2>
        <div className="card">
          <SeriesChart
            title={REP_ANGLE_NAMES[result.rep_angle] ?? result.rep_angle}
            subtitle="Смуги — повторення, червоні — з помилкою"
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
          <div className="card stack-sm">
            <div className="chips" role="group" aria-label="Правило на графіку">
              {result.rules.map((r) => (
                <Chip key={r.code} pressed={r.code === selectedRule} onClick={() => setSelectedRule(r.code)}>
                  {r.name}
                </Chip>
              ))}
            </div>
            {rule && (
              <>
                <SeriesChart
                  title={`${rule.name}: норма ${ruleNorm(rule)}`}
                  subtitle="Червона лінія — межа, заштриховано — за нею"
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
                <p className="muted small">{rule.tip}</p>
              </>
            )}
          </div>
        )}
      </section>

      <RepTable reps={result.reps} rules={result.rules} activeRep={activeRep} onSeek={seek} />
    </div>
  );
}
