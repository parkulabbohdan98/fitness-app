import { afterEach, describe, expect, it, vi } from "vitest";

import * as mocks from "./mocks";

afterEach(() => {
  vi.useRealTimers();
  mocks.resetMocks();
});

describe("mocks", () => {
  it("є готовий приклад для екрана огляду", async () => {
    const r = await mocks.getAnalysis(mocks.EXAMPLE_ID);
    expect(r.status).toBe("done");
    expect(r.result?.rep_count).toBe(3);
  });

  it("новий аналіз спершу processing, потім done", async () => {
    const progress: number[] = [];
    const { id } = await mocks.createAnalysis(new Blob(["v"]), "pushups", "upload", (f) => progress.push(f));
    expect(progress.at(-1)).toBe(1);
    expect((await mocks.getAnalysis(id)).status).toBe("processing");

    vi.useFakeTimers();
    vi.setSystemTime(Date.now() + mocks.MOCK_PROCESSING_MS + 1);
    const done = await mocks.getAnalysis(id);
    expect(done.status).toBe("done");
    expect(done.result?.exercise).toBe("pushups");

    const history = await mocks.listAnalyses(20);
    expect(history.map((h) => h.id)).toContain(id);
  });

  it("демо-статистика: календар не порожній, останній присід з прикладу", async () => {
    const now = new Date(2026, 10, 23, 12);
    const stats = await mocks.getStats(17, now);
    expect(stats.days.length).toBeGreaterThan(10);
    expect(stats.days.every((d) => d.date <= "2026-11-23")).toBe(true);
    expect(stats.total_workouts).toBe(stats.days.reduce((n, d) => n + d.workouts, 0));
    expect(stats.this_week.week).toBe(48);
    expect(stats.last.squats?.id).toBe(mocks.EXAMPLE_ID);
    expect(stats.last.pushups).toBeNull();
  });

  it("невідомий id → 404", async () => {
    await expect(mocks.getAnalysis("nope")).rejects.toMatchObject({ status: 404 });
  });
});
