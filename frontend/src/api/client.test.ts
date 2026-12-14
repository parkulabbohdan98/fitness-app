import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  MAX_DURATION_S,
  MAX_UPLOAD_MB,
  getAnalysis,
  getStats,
  listAnalyses,
  liveSocketUrl,
  validateVideoDuration,
  validateVideoFile,
  videoUrl,
} from "./client";

function file(name: string, size: number): File {
  const f = new File(["x"], name);
  Object.defineProperty(f, "size", { value: size });
  return f;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("validateVideoFile", () => {
  it("приймає дозволені формати", () => {
    expect(validateVideoFile(file("set.MP4", 1000))).toBeNull();
    expect(validateVideoFile(file("live.webm", 1000))).toBeNull();
  });

  it("відхиляє порожній файл", () => {
    expect(validateVideoFile(file("empty.mp4", 0))).toBe("Файл порожній");
  });

  it("відхиляє інший формат і завеликий файл", () => {
    expect(validateVideoFile(file("photo.jpg", 1000))).toMatch(/формат/);
    expect(validateVideoFile(file("big.mp4", (MAX_UPLOAD_MB + 1) * 1024 * 1024))).toMatch(/завеликий/);
  });
});

describe("validateVideoDuration", () => {
  it("пропускає до 2 хв і невідому тривалість", () => {
    expect(validateVideoDuration(MAX_DURATION_S)).toBeNull();
    expect(validateVideoDuration(Number.NaN)).toBeNull();
    expect(validateVideoDuration(Number.POSITIVE_INFINITY)).toBeNull();
  });

  it("відхиляє довше за ліміт", () => {
    expect(validateVideoDuration(121)).toBe("Відео задовге: 121 с, максимум 120 с");
  });
});

describe("REST", () => {
  it("getAnalysis повертає JSON", async () => {
    const body = { id: "a1", status: "processing" };
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(getAnalysis("a1")).resolves.toEqual(body);
    expect(fetchMock).toHaveBeenCalledWith("/api/analyses/a1");
  });

  it("помилка сервера → ApiError з текстом detail", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Аналіз не знайдено" }), { status: 404 })),
    );
    const err = await getAnalysis("nope").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.message).toBe("Аналіз не знайдено");
    expect(err.status).toBe(404);
  });

  it("мережа недоступна → зрозуміле повідомлення", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(listAnalyses()).rejects.toThrow("Немає зв'язку з сервером");
  });

  it("getStats передає тижні й часовий пояс браузера", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await getStats(4);
    const url = fetchMock.mock.calls[0][0] as string;
    expect(url).toMatch(/^\/api\/stats\?weeks=4&tz=.+/);
    expect(decodeURIComponent(url.split("tz=")[1])).toBe(Intl.DateTimeFormat().resolvedOptions().timeZone);
  });

  it("URL відео й WebSocket", () => {
    expect(videoUrl("a1", "original")).toBe("/api/analyses/a1/video?kind=original");
    expect(liveSocketUrl()).toMatch(/^ws:\/\/.+\/ws\/live$/);
  });
});
