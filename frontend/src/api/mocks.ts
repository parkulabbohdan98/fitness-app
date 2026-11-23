// Робота без бекенду (VITE_USE_MOCKS=1): аналізи живуть у пам'яті вкладки,
// результат — приклад з docs/team/contract.md, «обробка» триває MOCK_PROCESSING_MS.

import { ApiError } from "./errors";
import example from "./fixtures/analysis_example.json";
import type {
  AnalysisRecord,
  AnalysisResult,
  CreatedAnalysis,
  Exercise,
  DayStat,
  HistoryItem,
  LastSet,
  Source,
  Stats,
} from "./types";

export const MOCK_PROCESSING_MS = 3000;
export const EXAMPLE_ID = "example";
export const exampleResult = example as AnalysisResult;

interface MockEntry {
  record: AnalysisRecord;
  readyAt: number;
  videoUrl: string;
}

const store = new Map<string, MockEntry>();

function seed() {
  if (store.has(EXAMPLE_ID)) return;
  store.set(EXAMPLE_ID, {
    record: {
      id: EXAMPLE_ID,
      status: "done",
      exercise: exampleResult.exercise,
      source: "upload",
      created_at: "2026-11-22T10:00:00Z",
      error: null,
      result: exampleResult,
    },
    readyAt: 0,
    videoUrl: "",
  });
}

export function resetMocks() {
  store.clear();
}

export async function createAnalysis(
  file: Blob,
  exercise: Exercise,
  source: Source,
  onProgress?: (fraction: number) => void,
): Promise<CreatedAnalysis> {
  for (const f of [0.25, 0.5, 0.75, 1]) {
    await new Promise((r) => setTimeout(r, 100));
    onProgress?.(f);
  }
  const id = crypto.randomUUID();
  const url = typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : "";
  store.set(id, {
    record: {
      id,
      status: "processing",
      exercise,
      source,
      created_at: new Date().toISOString(),
      error: null,
      result: null,
    },
    readyAt: Date.now() + MOCK_PROCESSING_MS,
    videoUrl: url,
  });
  return { id, status: "processing" };
}

export async function getAnalysis(id: string): Promise<AnalysisRecord> {
  seed();
  const entry = store.get(id);
  if (!entry) throw new ApiError("Аналіз не знайдено", 404);
  const { record } = entry;
  if (record.status === "processing" && Date.now() >= entry.readyAt) {
    record.status = "done";
    record.result = { ...exampleResult, exercise: record.exercise, source: record.source };
  }
  return structuredClone(record);
}

export async function listAnalyses(limit: number): Promise<HistoryItem[]> {
  seed();
  const items = [...store.values()].map(({ record }) => ({
    id: record.id,
    exercise: record.exercise,
    source: record.source,
    created_at: record.created_at,
    status: record.status,
    rep_count: record.result?.rep_count ?? null,
    mistakes: record.result?.mistakes.map((m) => m.code) ?? [],
  }));
  items.sort((a, b) => b.created_at.localeCompare(a.created_at));
  return items.slice(0, limit);
}

export function videoUrl(id: string): string {
  return store.get(id)?.videoUrl ?? "";
}

/** YYYY-MM-DD за місцевим часом. */
function localDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function isoWeek(d: Date): number {
  const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  const day = t.getUTCDay() || 7;
  t.setUTCDate(t.getUTCDate() + 4 - day);
  const yearStart = Date.UTC(t.getUTCFullYear(), 0, 1);
  return Math.ceil(((t.getTime() - yearStart) / 86400000 + 1) / 7);
}

function mondayOf(d: Date): Date {
  const m = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  m.setDate(m.getDate() - ((m.getDay() + 6) % 7));
  return m;
}

/** Демо-статистика: стабільна «історія» за минулі дні + аналізи, створені в цій вкладці. */
export async function getStats(weeks: number, now = new Date()): Promise<Stats> {
  seed();
  const start = mondayOf(now);
  start.setDate(start.getDate() - (weeks - 1) * 7);
  const today = localDay(now);
  const days = new Map<string, DayStat>();
  const add = (date: string, reps: number) => {
    const d = days.get(date) ?? { date, workouts: 0, reps: 0 };
    d.workouts += 1;
    d.reps += reps;
    days.set(date, d);
  };
  for (const d = new Date(start); localDay(d) < today; d.setDate(d.getDate() + 1)) {
    const h = (d.getDate() * 37 + d.getMonth() * 11 + d.getDay() * 5) % 10;
    if (h >= 5) add(localDay(d), [6, 9, 14, 21, 28][h - 5]);
  }
  const last: Record<Exercise, LastSet | null> = { pushups: null, squats: null };
  const done = [...store.values()]
    .map((e) => e.record)
    .filter((r) => r.status === "done")
    .sort((a, b) => a.created_at.localeCompare(b.created_at));
  for (const r of done) {
    const day = localDay(new Date(r.created_at));
    if (day >= localDay(start)) add(day, r.result?.rep_count ?? 0);
    last[r.exercise] = {
      id: r.id,
      created_at: r.created_at,
      rep_count: r.result?.rep_count ?? null,
      mistakes: r.result?.mistakes.map((m) => m.code) ?? [],
    };
  }
  const list = [...days.values()].sort((a, b) => a.date.localeCompare(b.date));
  const active = new Set(list.map((d) => localDay(mondayOf(new Date(`${d.date}T12:00:00`)))));
  const week = mondayOf(now);
  if (!active.has(localDay(week))) week.setDate(week.getDate() - 7);
  let streak = 0;
  while (active.has(localDay(week))) {
    streak += 1;
    week.setDate(week.getDate() - 7);
  }
  const thisMonday = localDay(mondayOf(now));
  return {
    days: list,
    total_workouts: list.reduce((n, d) => n + d.workouts, 0),
    streak_weeks: streak,
    this_week: { week: isoWeek(now), workouts: list.filter((d) => d.date >= thisMonday).reduce((n, d) => n + d.workouts, 0) },
    last,
  };
}
