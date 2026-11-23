import { useEffect, useState } from "react";

import { getAnalysis, type AnalysisRecord } from "../api";

export const POLL_INTERVAL_MS = 2000;

interface PollState {
  record: AnalysisRecord | null;
  error: string | null;
  /** Сервер відповів 404 — опитування зупинено */
  notFound: boolean;
}

/** Опитує GET /api/analyses/{id} раз на 2 с, поки статус processing. */
export function useAnalysisPolling(id: string): PollState {
  const [state, setState] = useState<PollState>({ record: null, error: null, notFound: false });

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function tick() {
      try {
        const record = await getAnalysis(id);
        if (cancelled) return;
        setState({ record, error: null, notFound: false });
        if (record.status === "processing") timer = setTimeout(tick, POLL_INTERVAL_MS);
      } catch (e) {
        if (cancelled) return;
        const err = e as Error & { status?: number };
        setState((s) => ({ ...s, error: err.message, notFound: err.status === 404 }));
        // Мережа могла моргнути — пробуємо далі; 404 — ні
        if (err.status !== 404) timer = setTimeout(tick, POLL_INTERVAL_MS);
      }
    }

    tick();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [id]);

  return state;
}
