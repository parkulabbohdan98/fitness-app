import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../api/client";
import type { AnalysisRecord } from "../api/types";
import { POLL_INTERVAL_MS } from "../hooks/useAnalysisPolling";
import HomePage from "./HomePage";
import StatusPage from "./StatusPage";
import UploadPage from "./UploadPage";

function record(status: AnalysisRecord["status"], extra: Partial<AnalysisRecord> = {}): AnalysisRecord {
  return {
    id: "a1",
    status,
    exercise: "squats",
    source: "upload",
    created_at: "2026-11-22T10:00:00Z",
    error: null,
    result: null,
    ...extra,
  };
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("HomePage", () => {
  it("посилання ведуть з обраною вправою; є підказка про камеру", () => {
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Присідання" }));
    expect(screen.getByRole("link", { name: "Завантажити відео" })).toHaveAttribute(
      "href",
      "/upload?exercise=squats",
    );
    expect(screen.getByRole("link", { name: "Живий підхід" })).toHaveAttribute("href", "/live?exercise=squats");
    expect(screen.getByLabelText("Як поставити камеру")).toBeInTheDocument();
  });
});

describe("UploadPage", () => {
  function renderUpload() {
    return render(
      <MemoryRouter initialEntries={["/upload?exercise=squats"]}>
        <Routes>
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/analyses/:id" element={<p>статус {"page"}</p>} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("не пускає непідтримуваний файл", () => {
    const { container } = renderUpload();
    const input = container.querySelector("input[type=file]")!;
    fireEvent.change(input, { target: { files: [new File(["x"], "photo.png")] } });
    expect(screen.getByRole("alert")).toHaveTextContent("Непідтримуваний формат");
    expect(screen.getByRole("button", { name: "Аналізувати" })).toBeDisabled();
  });

  it("відправляє відео й переходить на статус", async () => {
    const spy = vi.spyOn(client, "createAnalysis").mockImplementation(async (_f, _n, _e, _s, onProgress) => {
      onProgress?.(1);
      return { id: "a1", status: "processing" };
    });
    const { container } = renderUpload();
    fireEvent.change(container.querySelector("input[type=file]")!, {
      target: { files: [new File(["x"], "set.mp4")] },
    });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Аналізувати" }));
    });
    expect(spy).toHaveBeenCalledWith(expect.any(File), "set.mp4", "squats", "upload", expect.any(Function));
    expect(screen.getByText("статус page")).toBeInTheDocument();
  });
});

describe("StatusPage", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  function renderStatus() {
    return render(
      <MemoryRouter initialEntries={["/analyses/a1"]}>
        <Routes>
          <Route path="/analyses/:id" element={<StatusPage />} />
          <Route path="/review/:id" element={<p>огляд</p>} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("опитує раз на 2 с і відкриває огляд, коли готово", async () => {
    const spy = vi
      .spyOn(client, "getAnalysis")
      .mockResolvedValueOnce(record("processing"))
      .mockResolvedValueOnce(record("done"));
    renderStatus();
    await act(async () => {});
    expect(screen.getByText("Аналізуємо відео…")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS);
    });
    expect(spy).toHaveBeenCalledTimes(2);
    expect(screen.getByText("огляд")).toBeInTheDocument();
  });

  it("показує помилку аналізу", async () => {
    vi.spyOn(client, "getAnalysis").mockResolvedValue(record("failed", { error: "Людину не знайдено" }));
    renderStatus();
    await act(async () => {});
    expect(screen.getByRole("alert")).toHaveTextContent("Людину не знайдено");
  });
});
