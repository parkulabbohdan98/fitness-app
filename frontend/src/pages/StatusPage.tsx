import { ScanLine } from "lucide-react";
import { Navigate, useParams } from "react-router-dom";

import { EXERCISE_NAMES } from "../api";
import AnalysisFailed from "../components/AnalysisFailed";
import { Alert, Spinner } from "../components/ui";
import { useAnalysisPolling } from "../hooks/useAnalysisPolling";
import NotFoundPage from "./NotFoundPage";

export default function StatusPage() {
  const { id = "" } = useParams();
  const { record, error, notFound } = useAnalysisPolling(id);

  if (record?.status === "done") return <Navigate to={`/review/${id}`} replace />;
  if (notFound) return <NotFoundPage />;
  if (record?.status === "failed") return <AnalysisFailed message={record.error} exercise={record.exercise} />;

  return (
    <div className="page-center" aria-live="polite">
      <Spinner icon={ScanLine} />
      <div className="stack-sm">
        <h1>Аналізуємо відео…</h1>
        {record && <p className="muted">{EXERCISE_NAMES[record.exercise]}. Зазвичай це триває до хвилини.</p>}
      </div>
      <p className="faint small">Можна закрити сторінку — результат з'явиться в історії.</p>
      {error && (
        <div className="full-width">
          <Alert tone="warn" title={error} />
        </div>
      )}
    </div>
  );
}
