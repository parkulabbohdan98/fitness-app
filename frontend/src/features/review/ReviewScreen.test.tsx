import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import type { AnalysisResult } from "../../api";
import pushups from "./fixtures/pushups_copy_of_push_up_1.json";
import squats from "./fixtures/squats_subject_019.json";
import { formatDegrees } from "./model";
import ReviewScreen from "./ReviewScreen";

// Справжній результат analyze() на subject_019_squat_bad_side.mp4 (7 повторень, недостатня глибина)
const result = squats as AnalysisResult;

/** jsdom не перемотує <video> — підміняємо currentTime, щоб перевірити, куди перемотали. */
function trackSeek(container: HTMLElement) {
  const video = container.querySelector("video") as HTMLVideoElement;
  const state = { time: 0 };
  Object.defineProperty(video, "currentTime", {
    configurable: true,
    get: () => state.time,
    set: (v: number) => {
      state.time = v;
    },
  });
  return state;
}

describe("ReviewScreen", () => {
  it("підсумок: кількість повторень і вердикт", () => {
    render(<ReviewScreen analysisId="a1" result={result} />, { wrapper: MemoryRouter });
    expect(screen.getByRole("heading", { name: "7 повторень" })).toBeInTheDocument();
    expect(screen.getByText("Є над чим попрацювати")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("помилка: частка повторень, амплітуда понад норму і порада", () => {
    render(<ReviewScreen analysisId="a1" result={result} />, { wrapper: MemoryRouter });
    const mistake = result.mistakes[0];
    expect(screen.getByText(`до ${formatDegrees(mistake.max_excess)}° понад норму`)).toBeInTheDocument();
    expect(screen.getByText(/у 6 з 7 повторень \(86%\)/)).toBeInTheDocument();
    expect(screen.getAllByText(mistake.tip).length).toBeGreaterThan(0);
  });

  it("пройдені правила показані окремо", () => {
    render(<ReviewScreen analysisId="a1" result={result} />, { wrapper: MemoryRouter });
    expect(screen.getByRole("button", { name: /(Надмірний нахил|Нахил).*\(/ })).toBeInTheDocument();
  });

  it("клік по помилці перемотує на її найгірший момент", () => {
    const { container } = render(<ReviewScreen analysisId="a1" result={result} />, { wrapper: MemoryRouter });
    const seek = trackSeek(container);
    const worst = result.reps
      .flatMap((r) => r.mistakes)
      .filter((m) => m.code === "shallow_depth")
      .sort((a, b) => b.excess - a.excess)[0];
    fireEvent.click(screen.getByRole("button", { name: /Недостатня глибина.*понад норму/ }));
    expect(seek.time).toBe(worst.worst_s);
  });

  it("клік по номеру повторення в таблиці перемотує на його початок", () => {
    const { container } = render(<ReviewScreen analysisId="a1" result={result} />, { wrapper: MemoryRouter });
    const seek = trackSeek(container);
    const table = screen.getByRole("table");
    fireEvent.click(within(table).getByRole("button", { name: /^4/ }));
    expect(seek.time).toBe(result.reps[3].start_s);
  });

  it("таблиця: червоним рівно ті клітинки, де є помилка", () => {
    render(<ReviewScreen analysisId="a1" result={result} />, { wrapper: MemoryRouter });
    const total = result.reps.reduce((n, r) => n + r.mistakes.length, 0);
    expect(screen.getByRole("table").querySelectorAll("td.bad")).toHaveLength(total);
  });

  it("графік правила: межа є, а лінії без NaN", () => {
    const { container } = render(<ReviewScreen analysisId="a1" result={result} />, { wrapper: MemoryRouter });
    fireEvent.click(within(screen.getByRole("group", { name: "Правило на графіку" })).getAllByRole("button")[2]);
    expect(screen.getByTestId("chart-limit")).toBeInTheDocument();
    const paths = Array.from(container.querySelectorAll("path.chart-line"));
    expect(paths.length).toBeGreaterThan(0);
    paths.forEach((p) => expect(p.getAttribute("d")).not.toContain("NaN"));
  });

  it("без rendered_video показує оригінал з поясненням", () => {
    const noRender = { ...result, rendered_video: null } as unknown as AnalysisResult;
    const { container } = render(<ReviewScreen analysisId="a1" result={noRender} />, { wrapper: MemoryRouter });
    expect(container.querySelector("video")?.getAttribute("src")).toContain("kind=original");
    expect(screen.getByText(/показано оригінал/)).toBeInTheDocument();
  });

  it("непридатне відео — попередження на видноті", () => {
    const bad = { ...result, usable: false, warnings: ["Людину видно лише у 30% кадрів"] };
    render(<ReviewScreen analysisId="a1" result={bad} />, { wrapper: MemoryRouter });
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Результат може бути неточним");
    expect(alert).toHaveTextContent("Людину видно лише у 30% кадрів");
  });

  it("віджимання: кут у лікті, усі правила в таблиці, графіки без NaN", () => {
    const pushResult = pushups as AnalysisResult;
    const { container } = render(<ReviewScreen analysisId="p1" result={pushResult} />, { wrapper: MemoryRouter });
    expect(screen.getByText("Віджимання")).toBeInTheDocument();
    expect(screen.getByText(/Кут у лікті/)).toBeInTheDocument();
    expect(screen.getByRole("table").querySelectorAll("thead th")).toHaveLength(pushResult.rules.length + 1);
    for (const button of within(screen.getByRole("group", { name: "Правило на графіку" })).getAllByRole("button")) {
      fireEvent.click(button);
      container.querySelectorAll("path.chart-line").forEach((p) => expect(p.getAttribute("d")).not.toContain("NaN"));
    }
  });

  it("без помилок і без повторень не падає", () => {
    const empty = { ...result, rep_count: 0, reps: [], mistakes: [] };
    render(<ReviewScreen analysisId="a1" result={empty} />, { wrapper: MemoryRouter });
    expect(screen.getByText("Повторень не знайдено")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
