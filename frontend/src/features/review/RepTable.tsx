// Таблиця по повтореннях: метрика кожного правила, червоним — за межею, з `excess`.
// Клік по номеру повторення перемотує на його початок, по клітинці з помилкою — на найгірший момент.

import type { Rep, Rule } from "../../api";
import { formatDegrees, formatTime, repMistake, ruleNorm } from "./model";

export interface RepTableProps {
  reps: Rep[];
  rules: Rule[];
  activeRep: number | null;
  onSeek: (t: number) => void;
}

function formatValue(value: number | null | undefined, unit: string): string {
  return value === null || value === undefined ? "—" : `${Math.round(value)}${unit}`;
}

export default function RepTable({ reps, rules, activeRep, onSeek }: RepTableProps) {
  if (reps.length === 0) return null;
  return (
    <section className="stack review-section" aria-labelledby="review-reps">
      <h2 id="review-reps" className="section-title">
        Повторення
      </h2>
      <div className="review-table-wrap">
        <table className="review-table">
          <thead>
            <tr>
              <th scope="col">№</th>
              {rules.map((rule) => (
                <th key={rule.code} scope="col">
                  {rule.name}
                  <span className="review-norm">{ruleNorm(rule)}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {reps.map((rep) => (
              <tr key={rep.index} className={rep.index === activeRep ? "active" : undefined}>
                <th scope="row">
                  <button type="button" className="link-button" onClick={() => onSeek(rep.start_s)}>
                    {rep.index}
                    <span className="review-norm">{formatTime(rep.start_s)}</span>
                  </button>
                </th>
                {rules.map((rule) => {
                  const mistake = repMistake(rep, rule.code);
                  const value = formatValue(rep.metrics[rule.metric], rule.unit);
                  if (!mistake) {
                    return (
                      <td key={rule.code} className="ok">
                        {value}
                      </td>
                    );
                  }
                  return (
                    <td key={rule.code} className="bad">
                      <button type="button" className="link-button" onClick={() => onSeek(mistake.worst_s)}>
                        {value}
                        <span className="review-excess">
                          +{formatDegrees(mistake.excess)}
                          {rule.unit}
                        </span>
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="faint small">Підсвічено повторення, яке зараз на відео. Натисни на номер, щоб перемотати.</p>
    </section>
  );
}
