import { act, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as client from "../api/client";
import HistoryPage from "./HistoryPage";

afterEach(() => vi.restoreAllMocks());

async function renderHistory() {
  render(
    <MemoryRouter>
      <HistoryPage />
    </MemoryRouter>,
  );
  await act(async () => {});
}

describe("HistoryPage", () => {
  it("показує аналізи й веде на огляд або статус", async () => {
    vi.spyOn(client, "listAnalyses").mockResolvedValue([
      { id: "a2", exercise: "squats", source: "live", created_at: "2026-11-22T10:05:00Z", status: "processing", rep_count: null, mistakes: [] },
      { id: "a1", exercise: "pushups", source: "upload", created_at: "2026-11-22T10:00:00Z", status: "done", rep_count: 8, mistakes: ["hip_sag"] },
    ]);
    await renderHistory();
    const links = screen.getAllByRole("link");
    expect(links[0]).toHaveAttribute("href", "/analyses/a2");
    expect(links[1]).toHaveAttribute("href", "/review/a1");
    expect(screen.getByText("8 повт.")).toBeInTheDocument();
    expect(screen.getByText("Помилок: 1")).toBeInTheDocument();
    expect(screen.getByText(/наживо/)).toBeInTheDocument();
  });

  it("порожня історія", async () => {
    vi.spyOn(client, "listAnalyses").mockResolvedValue([]);
    await renderHistory();
    expect(screen.getByText("Ще немає жодного аналізу.")).toBeInTheDocument();
  });

  it("помилка сервера", async () => {
    vi.spyOn(client, "listAnalyses").mockRejectedValue(new Error("Немає зв'язку з сервером"));
    await renderHistory();
    expect(screen.getByRole("alert")).toHaveTextContent("Немає зв'язку з сервером");
  });
});
