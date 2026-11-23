// Робота без бекенду (VITE_USE_MOCKS=1): аналізи живуть у пам'яті вкладки,
// результат — приклад з docs/team/contract.md, «обробка» триває MOCK_PROCESSING_MS.

import { ApiError } from "./errors";
import example from "./fixtures/analysis_example.json";
import type {
  AnalysisRecord,
  AnalysisResult,
  CreatedAnalysis,
  Exercise,
  HistoryItem,
  Source,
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
