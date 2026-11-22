import { Link, Navigate, useParams } from "react-router-dom";

import { EXERCISE_NAMES } from "../api";
import { useAnalysisPolling } from "../hooks/useAnalysisPolling";

export default function StatusPage() {
  const { id = "" } = useParams();
  const { record, error } = useAnalysisPolling(id);

  if (record?.status === "done") return <Navigate to={`/review/${id}`} replace />;

  if (record?.status === "failed") {
    return (
      <section className="stack">
        <h1>Не вдалося проаналізувати відео</h1>
        <p className="error" role="alert">
          {record.error ?? "Невідома помилка"}
        </p>
        <Link className="button" to={`/upload?exercise=${record.exercise}`}>
          Спробувати ще раз
        </Link>
      </section>
    );
  }

  return (
    <section className="stack status-page" aria-live="polite">
      <h1>Аналізуємо відео…</h1>
      <div className="spinner" aria-hidden />
      {record && <p className="muted">{EXERCISE_NAMES[record.exercise]}. Зазвичай це триває до хвилини.</p>}
      {error && <p className="error">{error}</p>}
    </section>
  );
}
