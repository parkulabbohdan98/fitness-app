// Помилки всього відео: назва, частка повторень, амплітуда понад норму, порада.
// Клік по помилці показує її графік і перемотує на найгірший момент; по номеру — на те повторення.

import { Check, Lightbulb, Play } from "lucide-react";

import type { AnalysisResult } from "../../api";
import { Chip, Tag } from "../../components/ui";
import { formatDegrees, passedRules, repMistake, ruleNorm, shareText, worstMoment } from "./model";

export interface MistakeListProps {
  result: AnalysisResult;
  selectedRule: string | null;
  onSelectRule: (code: string) => void;
  onSeek: (t: number) => void;
}

export default function MistakeList({ result, selectedRule, onSelectRule, onSeek }: MistakeListProps) {
  const passed = passedRules(result);
  const unit = (code: string) => result.rules.find((r) => r.code === code)?.unit ?? "°";

  function show(code: string) {
    onSelectRule(code);
    const moment = worstMoment(result.reps, code);
    if (moment) onSeek(moment.mistake.worst_s);
  }

  return (
    <section className="stack review-section" aria-labelledby="review-mistakes">
      <h2 id="review-mistakes" className="section-title">
        Помилки
      </h2>
      {result.mistakes.length === 0 && (
        <p className="muted">Помилок, що повторюються хоча б у половині повторень, немає.</p>
      )}
      <ul className="review-mistakes">
        {result.mistakes.map((m) => (
          <li key={m.code} className={m.code === selectedRule ? "card review-mistake selected" : "card review-mistake"}>
            <button type="button" className="review-mistake-head" onClick={() => show(m.code)}>
              <strong>{m.name}</strong>
              <Tag tone="error">
                до {formatDegrees(m.max_excess)}
                {unit(m.code)} понад норму
              </Tag>
            </button>
            <p className="muted small">
              {shareText(m.reps, result.rep_count, m.share)}, у середньому на {formatDegrees(m.mean_excess)}
              {unit(m.code)}
            </p>
            <p className="review-tip">
              <Lightbulb aria-hidden />
              <span>{m.tip}</span>
            </p>
            <div className="chips" aria-label="Повторення з помилкою">
              {m.reps.map((index) => {
                const rep = result.reps.find((r) => r.index === index);
                const mistake = rep && repMistake(rep, m.code);
                if (!rep || !mistake) return null;
                return (
                  <Chip
                    key={index}
                    icon={Play}
                    onClick={() => {
                      onSelectRule(m.code);
                      onSeek(mistake.worst_s);
                    }}
                  >
                    №{index}: +{formatDegrees(mistake.excess)}
                    {unit(m.code)}
                  </Chip>
                );
              })}
            </div>
          </li>
        ))}
      </ul>
      {passed.length > 0 && (
        <div className="stack-sm">
          <p className="muted small">Без помилок:</p>
          <ul className="chips review-passed">
            {passed.map((rule) => (
              <li key={rule.code}>
                <Chip tone="ok" icon={Check} pressed={rule.code === selectedRule} onClick={() => onSelectRule(rule.code)}>
                  {rule.name} ({ruleNorm(rule)})
                </Chip>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
