// Обгортка екрана огляду: вантажить аналіз і віддає його компоненту Богдана
// (frontend/src/features/review/). Якщо аналіз ще в обробці — веде на сторінку статусу.

import { useEffect, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";

import { getAnalysis, type AnalysisRecord } from "../api";
import ReviewScreen from "../features/review/ReviewScreen";

export default function ReviewPage() {
  const { id = "" } = useParams();
  const [record, setRecord] = useState<AnalysisRecord | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setRecord(null);
    setError(null);
    getAnalysis(id)
      .then((r) => !cancelled && setRecord(r))
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (error) {
    return (
      <section className="stack">
        <p className="error">{error}</p>
        <Link className="button" to="/">
          На головну
        </Link>
      </section>
    );
  }
  if (!record) return <p className="muted">Завантаження…</p>;
  if (record.status === "processing") return <Navigate to={`/analyses/${id}`} replace />;
  if (record.status === "failed" || !record.result) {
    return (
      <section className="stack">
        <h1>Не вдалося проаналізувати відео</h1>
        <p className="error">{record.error ?? "Невідома помилка"}</p>
        <Link className="button" to="/">
          Спробувати ще раз
        </Link>
      </section>
    );
  }
  return <ReviewScreen analysisId={record.id} result={record.result} />;
}
