// Тренер після аналізу (TASK кроки 3–4): користувачі, LLM-рев'ю з вердиктами судді, відповіді на
// запитання, план наступного тренування й прогрес. Бекенд: backend/app/routes/{users,critique,plans}.py.

import { ApiError } from "./errors";

export type Verdict = "confirmed" | "rejected" | "uncertain";
export type TaskStatus = "processing" | "done" | "failed";

export interface User {
  id: string;
  name: string;
  created_at: string;
}

export interface Review {
  summary: string;
  mistakes: { code: string; name: string; text: string }[];
  advice: string[];
  questions: string[];
  source: "llm" | "rules";
  model: string | null;
}

export interface VerdictItem {
  error_id: number;
  rep_index: number;
  code: string;
  time_s: number;
  verdict: Verdict;
  reason: string;
}

export interface Critique {
  status: TaskStatus;
  error: string | null;
  source: string | null;
  model: string | null;
  review: Review | null;
  verdicts: VerdictItem[];
}

export interface Answer {
  question: string;
  answer: string;
}

export interface ProgressInfo {
  previous_id?: string;
  fixed: { code: string; name: string }[];
  remaining: { code: string; name: string; before: number; after: number; trend: "improved" | "worse" | "same" }[];
  new: { code: string; name: string }[];
  rep_count: { before: number | null; after: number | null };
}

export interface PlanContent {
  summary: string;
  focus: { title: string; cue: string; code: string | null }[];
  drills: { name: string; dosage: string; why: string }[];
  load: { weight: string; sets: number; reps: number; note: string };
  filming: string[];
  progress: ProgressInfo | null;
  source: "llm" | "rules";
  model: string | null;
}

export interface Plan {
  id: string;
  analysis_id: string;
  user_id: string | null;
  status: TaskStatus;
  error: string | null;
  created_at: string;
  plan: PlanContent | null;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch {
    throw new ApiError("Немає зв'язку з сервером", 0);
  }
  if (!res.ok) {
    let text = `Помилка сервера (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") text = body.detail;
    } catch {
      /* тіло не JSON */
    }
    throw new ApiError(text, res.status);
  }
  return res.json() as Promise<T>;
}

const post = <T>(url: string, body?: unknown) =>
  request<T>(url, {
    method: "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

const analysisUrl = (id: string, tail: string) => `/api/analyses/${encodeURIComponent(id)}/${tail}`;

export const loginByName = (name: string) => post<User>("/api/users", { name });

export const startCritique = (analysisId: string) => post<{ status: TaskStatus }>(analysisUrl(analysisId, "critique"));
export const getCritique = (analysisId: string) => request<Critique>(analysisUrl(analysisId, "critique"));

export const saveAnswers = (analysisId: string, answers: Answer[]) =>
  post<Answer[]>(analysisUrl(analysisId, "answers"), { answers });
export const getAnswers = (analysisId: string) => request<Answer[]>(analysisUrl(analysisId, "answers"));

export const startPlan = (analysisId: string) => post<Plan>(analysisUrl(analysisId, "plan"));
export const getLatestPlan = (analysisId: string) => request<Plan>(analysisUrl(analysisId, "plan"));

export const getProgress = (analysisId: string) =>
  request<{ previous_id: string | null; progress: ProgressInfo | null }>(analysisUrl(analysisId, "progress"));
