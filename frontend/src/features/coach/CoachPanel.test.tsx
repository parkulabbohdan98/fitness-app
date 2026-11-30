import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as coach from "../../api/coach";
import { ApiError } from "../../api/errors";
import type { AnalysisResult } from "../../api";
import squats from "../review/fixtures/squats_subject_019.json";
import { pendingPlanFor, setCurrentUser } from "../../user";
import CoachPanel from "./CoachPanel";

const result = squats as unknown as AnalysisResult;

const critique: coach.Critique = {
  status: "done",
  error: null,
  source: "llm",
  model: "gemini",
  review: {
    summary: "Сім повторень, глибини бракує.",
    mistakes: [{ code: "shallow_depth", name: "Недостатня глибина", text: "У 6 з 7 повторень." }],
    advice: ["Сідай на лаву, щоб відчути глибину."],
    questions: ["Чи тягнуло литки?", "Чи була вага важкою?"],
    source: "llm",
    model: "gemini",
  },
  verdicts: [
    { error_id: 1, rep_index: 1, code: "shallow_depth", time_s: 1.6, verdict: "confirmed", reason: "Видно на кадрі." },
    { error_id: 2, rep_index: 3, code: "forward_lean", time_s: 8.3, verdict: "rejected", reason: "Скелет зсунувся." },
  ],
};

const plan: coach.Plan = {
  id: "plan-1",
  analysis_id: "a1",
  user_id: "u1",
  status: "done",
  error: null,
  created_at: "2026-11-24T10:00:00Z",
  plan: {
    summary: "Глибина й п'яти.",
    focus: [{ title: "Глибше", cue: "Таз нижче колін", code: "shallow_depth" }],
    drills: [{ name: "Присідання на бокс", dosage: "3 × 8", why: "глибина" }],
    load: { weight: "без ваги", sets: 3, reps: 5, note: "Спершу техніка." },
    filming: ["Камера збоку на рівні стегна."],
    progress: null,
    source: "llm",
    model: "gemini",
  },
};

function renderPanel() {
  return render(
    <MemoryRouter initialEntries={["/review/a1"]}>
      <Routes>
        <Route path="/review/:id" element={<CoachPanel analysisId="a1" exercise="squats" result={result} />} />
        <Route path="/exercise/:exercise" element={<p>Сторінка вправи</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  localStorage.clear();
  setCurrentUser({ id: "u1", name: "Богдан" });
  vi.spyOn(coach, "getCritique").mockResolvedValue(critique);
  vi.spyOn(coach, "getAnswers").mockResolvedValue([]);
  vi.spyOn(coach, "getProgress").mockResolvedValue({
    previous_id: "a0",
    progress: {
      fixed: [{ code: "heel_lift", name: "Відрив п'ят від підлоги" }],
      remaining: [{ code: "shallow_depth", name: "Недостатня глибина", before: 15, after: 9, trend: "improved" }],
      new: [],
      rep_count: { before: 5, after: 7 },
    },
  });
  vi.spyOn(coach, "getLatestPlan").mockRejectedValue(new ApiError("План ще не складали", 404));
});

afterEach(() => vi.restoreAllMocks());

describe("CoachPanel", () => {
  it("показує рев'ю, прогрес і вердикти судді", async () => {
    renderPanel();
    expect(await screen.findByText("Сім повторень, глибини бракує.")).toBeInTheDocument();
    expect(screen.getByText("✓ Відрив п'ят від підлоги")).toBeInTheDocument();
    expect(screen.getByText(/15° → 9° \(краще\)/)).toBeInTheDocument();
    expect(screen.getByText("хибна тривога")).toBeInTheDocument();
    expect(screen.getByText("Скелет зсунувся.")).toBeInTheDocument();
  });

  it("запускає рев'ю, якщо його ще не було", async () => {
    vi.mocked(coach.getCritique)
      .mockRejectedValueOnce(new ApiError("Рев'ю ще не запускали", 404))
      .mockResolvedValue(critique);
    const start = vi.spyOn(coach, "startCritique").mockResolvedValue({ status: "processing" });
    renderPanel();
    expect(await screen.findByText("Сім повторень, глибини бракує.")).toBeInTheDocument();
    expect(start).toHaveBeenCalledWith("a1");
  });

  it("відповіді → план → «Записати наступне» прив'язує наступне відео до плану", async () => {
    const save = vi.spyOn(coach, "saveAnswers").mockResolvedValue([]);
    const start = vi.spyOn(coach, "startPlan").mockResolvedValue({ ...plan, status: "processing", plan: null });
    renderPanel();
    fireEvent.change(await screen.findByLabelText("Чи тягнуло литки?"), { target: { value: "Так" } });
    vi.mocked(coach.getLatestPlan).mockResolvedValue(plan);
    fireEvent.click(screen.getByRole("button", { name: "Скласти план наступного тренування" }));

    expect(await screen.findByText("План наступного тренування")).toBeInTheDocument();
    expect(save).toHaveBeenCalledWith("a1", [{ question: "Чи тягнуло литки?", answer: "Так" }]);
    expect(start).toHaveBeenCalledWith("a1");
    // Не глобальний .cue (велика червона плашка живого режиму) — він ламав верстку плану
    const cue = screen.getByText("«Таз нижче колін»");
    expect(cue).toHaveClass("coach-cue");
    expect(cue).not.toHaveClass("cue");
    expect(screen.getByText("3 × 5")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Записати наступне тренування" }));
    await waitFor(() => expect(screen.getByText("Сторінка вправи")).toBeInTheDocument());
    expect(pendingPlanFor("squats")).toBe("plan-1");
    expect(pendingPlanFor("pushups")).toBeNull();
  });

  it("помилка рев'ю не ламає екран", async () => {
    vi.mocked(coach.getCritique).mockRejectedValue(new ApiError("Немає зв'язку з сервером", 0));
    renderPanel();
    expect(await screen.findByText("Рев'ю тренера недоступне")).toBeInTheDocument();
  });
});
