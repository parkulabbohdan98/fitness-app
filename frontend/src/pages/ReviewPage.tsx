// Обгортка екрана огляду: вантажить аналіз і віддає його компоненту Богдана
// (frontend/src/features/review/). Якщо аналіз ще в обробці — веде на сторінку статусу.

import { useEffect, useState } from "react";
import { Navigate, useParams } from "react-router-dom";

import { getAnalysis, USE_MOCKS, type AnalysisRecord } from "../api";
import CoachPanel from "../features/coach/CoachPanel";
import AnalysisFailed from "../components/AnalysisFailed";
import { Spinner } from "../components/ui";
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

  if (error) return <AnalysisFailed message={error} />;
  if (!record) {
    return (
      <div className="page-center" aria-live="polite">
        <Spinner size={56} />
        <p className="muted">Завантаження…</p>
      </div>
    );
  }
  if (record.status === "processing") return <Navigate to={`/analyses/${id}`} replace />;
  if (record.status === "failed" || !record.result) {
    return <AnalysisFailed message={record.error} exercise={record.exercise} />;
  }
  return (
    <>
      <ReviewScreen analysisId={record.id} result={record.result} createdAt={record.created_at} />
      {/* Тренер: рев'ю ШІ, запитання, план. У демо-режимі без бекенду його немає */}
      {!USE_MOCKS && <CoachPanel analysisId={record.id} exercise={record.exercise} result={record.result} />}
    </>
  );
}
