// ЗАГОТОВКА екрана огляду. Цю теку (features/review/) веде Богдан (Б-9) — замінить повністю.
// Інтерфейс: ReviewScreen({ analysisId, result }) — result за docs/contract.md §2,
// відео — videoUrl(analysisId, "rendered" | "original") з ../../api.

import { videoUrl, type AnalysisResult } from "../../api";

export interface ReviewScreenProps {
  analysisId: string;
  result: AnalysisResult;
}

export default function ReviewScreen({ analysisId, result }: ReviewScreenProps) {
  const src = videoUrl(analysisId, "rendered");
  return (
    <section className="stack">
      <h1>Повторень: {result.rep_count}</h1>
      {!result.usable && result.warnings.map((w) => <p key={w} className="warning">{w}</p>)}
      {src && <video className="video" src={src} controls playsInline preload="metadata" />}
      <ul>
        {result.mistakes.map((m) => (
          <li key={m.code}>
            <strong>{m.name}</strong> — повторення {m.reps.join(", ")}; до {m.max_excess}° за межею
          </li>
        ))}
      </ul>
      <details>
        <summary>JSON результату</summary>
        <pre className="json">{JSON.stringify(result, null, 2)}</pre>
      </details>
    </section>
  );
}
