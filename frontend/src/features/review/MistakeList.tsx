// Помилки всього відео: назва, частка повторень, амплітуда понад норму, порада.
// Клік по помилці показує її графік і перемотує на найгірший момент; по номеру — на те повторення.

import type { AnalysisResult } from "../../api";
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
      <h2 id="review-mistakes">Помилки</h2>
      {result.mistakes.length === 0 && (
        <p className="muted">Помилок, що повторюються хоча б у половині повторень, немає.</p>
      )}
      <ul className="list review-mistakes">
        {result.mistakes.map((m) => (
          <li key={m.code} className={m.code === selectedRule ? "card review-mistake selected" : "card review-mistake"}>
            <button type="button" className="review-mistake-head" onClick={() => show(m.code)}>
              <strong>{m.name}</strong>
              <span className="badge bad">
                до {formatDegrees(m.max_excess)}
                {unit(m.code)} понад норму
              </span>
            </button>
            <p className="muted">
              {shareText(m.reps, result.rep_count, m.share)}, у середньому на {formatDegrees(m.mean_excess)}
              {unit(m.code)}
            </p>
            <p>{m.tip}</p>
            <div className="review-chips" aria-label="Повторення з помилкою">
              {m.reps.map((index) => {
                const rep = result.reps.find((r) => r.index === index);
                const mistake = rep && repMistake(rep, m.code);
                if (!rep || !mistake) return null;
                return (
                  <button
                    key={index}
                    type="button"
                    className="chip"
                    onClick={() => {
                      onSelectRule(m.code);
                      onSeek(mistake.worst_s);
                    }}
                  >
                    №{index}: +{formatDegrees(mistake.excess)}
                    {unit(m.code)}
                  </button>
                );
              })}
            </div>
          </li>
        ))}
      </ul>
      {passed.length > 0 && (
        <div className="review-passed">
          <p className="muted">Без помилок:</p>
          <ul className="review-chips">
            {passed.map((rule) => (
              <li key={rule.code}>
                <button
                  type="button"
                  className={rule.code === selectedRule ? "chip ok selected" : "chip ok"}
                  onClick={() => onSelectRule(rule.code)}
                >
                  ✓ {rule.name} ({ruleNorm(rule)})
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
