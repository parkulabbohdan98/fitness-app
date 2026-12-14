// Клієнт REST API (docs/team/contract.md §3). З VITE_USE_MOCKS=1 працює без бекенду (див. mocks.ts).

import { getCurrentUser, pendingPlanFor, setPendingPlan } from "../user";
import { ApiError } from "./errors";
import * as mocks from "./mocks";
import type {
  AnalysisRecord,
  CreatedAnalysis,
  Exercise,
  HistoryItem,
  Source,
  Stats,
  VideoKind,
} from "./types";

export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === "1";

export { ApiError };

export const ALLOWED_EXTENSIONS = [".mp4", ".mov", ".webm", ".avi"];
export const MAX_UPLOAD_MB = 200;
/** Ліміт тривалості відео (docs/team/contract.md §3), с. */
export const MAX_DURATION_S = 120;

async function errorFrom(res: Response): Promise<ApiError> {
  let text = `Помилка сервера (${res.status})`;
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") text = body.detail;
  } catch {
    /* тіло не JSON */
  }
  return new ApiError(text, res.status);
}

async function getJson<T>(url: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url);
  } catch {
    throw new ApiError("Немає зв'язку з сервером", 0);
  }
  if (!res.ok) throw await errorFrom(res);
  return res.json() as Promise<T>;
}

/** Перевірка файлу перед відправкою; повертає текст помилки або null. */
export function validateVideoFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!ALLOWED_EXTENSIONS.some((ext) => name.endsWith(ext))) {
    return `Непідтримуваний формат. Дозволено: ${ALLOWED_EXTENSIONS.join(", ")}`;
  }
  if (file.size === 0) {
    return "Файл порожній";
  }
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
    return `Файл завеликий: максимум ${MAX_UPLOAD_MB} МБ`;
  }
  return null;
}

/** Тривалість з метаданих <video>; невідому (NaN, Infinity у .webm) пропускаємо — її перевірить сервер. */
export function validateVideoDuration(seconds: number): string | null {
  if (!Number.isFinite(seconds) || seconds <= MAX_DURATION_S) return null;
  return `Відео задовге: ${Math.round(seconds)} с, максимум ${MAX_DURATION_S} с`;
}

/** POST /api/analyses з прогресом відправки (0..1). */
export function createAnalysis(
  file: Blob,
  filename: string,
  exercise: Exercise,
  source: Source = "upload",
  onProgress?: (fraction: number) => void,
): Promise<CreatedAnalysis> {
  if (USE_MOCKS) return mocks.createAnalysis(file, exercise, source, onProgress);

  return new Promise((resolve, reject) => {
    const form = new FormData();
    form.append("video", file, filename);
    form.append("exercise", exercise);
    form.append("source", source);
    // Чия сесія — бекенд бере з cookie входу; тут лише план, якщо його обрали кнопкою «Записати наступне»
    const user = getCurrentUser();
    const planId = user ? pendingPlanFor(exercise) : null;
    if (planId) form.append("plan_id", planId);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/analyses");
    xhr.responseType = "json";
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(e.loaded / e.total);
    };
    xhr.onload = () => {
      if (xhr.status === 202 || xhr.status === 200) {
        if (planId) setPendingPlan(null); // план «використано» — наступне відео вже без нього
        resolve(xhr.response as CreatedAnalysis);
      } else {
        const detail = xhr.response?.detail;
        reject(
          new ApiError(
            typeof detail === "string" ? detail : `Помилка сервера (${xhr.status})`,
            xhr.status,
          ),
        );
      }
    };
    xhr.onerror = () => reject(new ApiError("Немає зв'язку з сервером", 0));
    xhr.send(form);
  });
}

export function getAnalysis(id: string): Promise<AnalysisRecord> {
  if (USE_MOCKS) return mocks.getAnalysis(id);
  return getJson(`/api/analyses/${encodeURIComponent(id)}`);
}

export function listAnalyses(limit = 20): Promise<HistoryItem[]> {
  if (USE_MOCKS) return mocks.listAnalyses(limit);
  return getJson(`/api/analyses?limit=${limit}`);
}

/** Тижнів у календарі головного екрана. */
export const STATS_WEEKS = 17;

/** Часовий пояс браузера (IANA), щоб дні календаря збігалися з місцевими. */
export function browserTimeZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

export function getStats(weeks = STATS_WEEKS): Promise<Stats> {
  if (USE_MOCKS) return mocks.getStats(weeks);
  return getJson(`/api/stats?weeks=${weeks}&tz=${encodeURIComponent(browserTimeZone())}`);
}

/** URL відео для <video src>; бекенд підтримує Range, тож перемотка працює. */
export function videoUrl(id: string, kind: VideoKind = "rendered"): string {
  if (USE_MOCKS) return mocks.videoUrl(id);
  return `/api/analyses/${encodeURIComponent(id)}/video?kind=${kind}`;
}

/** Адреса WebSocket живого режиму на тому ж хості (ws:// або wss://). */
export function liveSocketUrl(): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/live`;
}
