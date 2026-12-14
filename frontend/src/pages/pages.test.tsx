import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../api/client";
import { STATS_WEEKS } from "../api/client";
import type { AnalysisRecord, Stats } from "../api/types";
import { POLL_INTERVAL_MS } from "../hooks/useAnalysisPolling";
import ExercisePage from "./ExercisePage";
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

const STATS: Stats = {
  days: [{ date: "2026-11-20", workouts: 2, reps: 25 }],
  total_workouts: 2,
  streak_weeks: 3,
  this_week: { week: 48, workouts: 2 },
  last: {
    pushups: null,
    squats: { id: "s1", created_at: "2026-11-20T10:00:00Z", rep_count: 7, mistakes: [] },
  },
};

describe("HomePage", () => {
  beforeEach(() => {
    document.documentElement.removeAttribute("data-theme");
    localStorage.clear();
  });

  async function renderHome() {
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    );
    await act(async () => {});
  }

  it("картки вправ ведуть на вибір способу; календар і серія зі статистики", async () => {
    vi.spyOn(client, "getStats").mockResolvedValue(STATS);
    await renderHome();
    expect(screen.getByRole("link", { name: /Присідання/ })).toHaveAttribute("href", "/exercise/squats");
    expect(screen.getByRole("link", { name: /Віджимання/ })).toHaveAttribute("href", "/exercise/pushups");
    expect(screen.getByText("Ще не було")).toBeInTheDocument();
    expect(screen.getByText("Тиждень 48 · 2 тренування")).toBeInTheDocument();
    const calendar = screen.getByRole("region", { name: "Календар тренувань" });
    expect(within(calendar).getByText("Серія 3 тижні")).toBeInTheDocument();
    expect(calendar.querySelectorAll(".heatmap-week")).toHaveLength(STATS_WEEKS);
  });

  it("без статистики картки все одно ведуть далі", async () => {
    vi.spyOn(client, "getStats").mockRejectedValue(new Error("Немає зв'язку з сервером"));
    await renderHome();
    expect(screen.getByRole("alert")).toHaveTextContent("Немає зв'язку з сервером");
    expect(screen.getByRole("link", { name: /Присідання/ })).toHaveAttribute("href", "/exercise/squats");
  });

  it("перемикач теми", async () => {
    vi.spyOn(client, "getStats").mockResolvedValue(STATS);
    await renderHome();
    fireEvent.click(screen.getByRole("button", { name: "Світла тема" }));
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(localStorage.getItem("theme")).toBe("light");
    fireEvent.click(screen.getByRole("button", { name: "Темна тема" }));
    expect(document.documentElement.dataset.theme).toBe("dark");
  });
});

describe("ExercisePage", () => {
  function renderExercise(path: string) {
    render(
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/exercise/:exercise" element={<ExercisePage />} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("веде на живий підхід і завантаження з обраною вправою", () => {
    renderExercise("/exercise/squats");
    expect(screen.getByRole("heading", { name: "Присідання" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Живий підхід/ })).toHaveAttribute("href", "/live?exercise=squats");
    expect(screen.getByRole("link", { name: /Завантажити відео/ })).toHaveAttribute("href", "/upload?exercise=squats");
  });

  it("невідома вправа — 404", () => {
    renderExercise("/exercise/plank");
    expect(screen.getByRole("heading", { name: "Сторінку не знайдено" })).toBeInTheDocument();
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

  it("після обриву мережі той самий файл можна відправити ще раз", async () => {
    const spy = vi
      .spyOn(client, "createAnalysis")
      .mockRejectedValueOnce(new client.ApiError("Немає зв'язку з сервером", 0))
      .mockResolvedValueOnce({ id: "a1", status: "processing" });
    const { container } = renderUpload();
    fireEvent.change(container.querySelector("input[type=file]")!, {
      target: { files: [new File(["x"], "set.mp4")] },
    });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Аналізувати" }));
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Немає зв'язку з сервером");
    expect(container.querySelector(".file-card.invalid")).toBeNull();

    const button = screen.getByRole("button", { name: "Аналізувати" });
    expect(button).toBeEnabled();
    await act(async () => {
      fireEvent.click(button);
    });
    expect(spy).toHaveBeenCalledTimes(2);
    expect(screen.getByText("статус page")).toBeInTheDocument();
  });

  it("не пускає відео довше 2 хв", () => {
    const create = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:x");
    URL.revokeObjectURL ??= () => {};
    const { container } = renderUpload();
    fireEvent.change(container.querySelector("input[type=file]")!, {
      target: { files: [new File(["x"], "long.webm")] },
    });
    expect(create).toHaveBeenCalled();
    const video = container.querySelector("video")!;
    Object.defineProperty(video, "duration", { value: 121 });
    fireEvent.loadedMetadata(video);
    expect(screen.getByRole("alert")).toHaveTextContent("Відео задовге: 121 с, максимум 120 с");
    expect(screen.getByRole("button", { name: "Аналізувати" })).toBeDisabled();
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

  it("невідомий аналіз — 404, без нескінченного очікування", async () => {
    vi.spyOn(client, "getAnalysis").mockRejectedValue(new client.ApiError("Аналіз не знайдено", 404));
    renderStatus();
    await act(async () => {});
    expect(screen.getByRole("heading", { name: "Сторінку не знайдено" })).toBeInTheDocument();
    expect(screen.queryByText("Аналізуємо відео…")).not.toBeInTheDocument();
  });

  it("некоректний id (422) — сторінка не знайдена, опитування зупинено", async () => {
    const spy = vi
      .spyOn(client, "getAnalysis")
      .mockRejectedValue(new client.ApiError("Помилка запиту: некоректне поле «analysis_id»", 422));
    renderStatus();
    await act(async () => {});
    expect(screen.getByRole("heading", { name: "Сторінку не знайдено" })).toBeInTheDocument();
    expect(screen.queryByText("Аналізуємо відео…")).not.toBeInTheDocument();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 3);
    });
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it("показує помилку аналізу", async () => {
    vi.spyOn(client, "getAnalysis").mockResolvedValue(record("failed", { error: "Людину не знайдено" }));
    renderStatus();
    await act(async () => {});
    expect(screen.getByRole("alert")).toHaveTextContent("Людину не знайдено");
  });
});
