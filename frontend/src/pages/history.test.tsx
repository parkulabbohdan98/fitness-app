import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../api/client";
import type { HistoryItem } from "../api/types";
import { ApiError } from "../api/errors";
import { getCurrentUser, setCurrentUser } from "../user";
import UserCard from "../components/UserCard";
import HistoryPage, { groupByDay } from "./HistoryPage";

beforeEach(() => {
  localStorage.clear();
  setCurrentUser({ id: "u1", name: "Маша" });
  // UserCard звіряє вхід з сервером — у тестах сервера немає
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const ITEMS: HistoryItem[] = [
  { id: "a2", exercise: "squats", source: "live", created_at: "2026-11-22T10:05:00Z", status: "processing", rep_count: null, mistakes: [] },
  { id: "a1", exercise: "pushups", source: "upload", created_at: "2026-11-22T10:00:00Z", status: "done", rep_count: 8, mistakes: ["hip_sag"] },
  { id: "a0", exercise: "squats", source: "upload", created_at: "2026-11-20T09:00:00Z", status: "failed", rep_count: null, mistakes: [] },
];

async function renderHistory() {
  render(
    <MemoryRouter>
      <HistoryPage />
    </MemoryRouter>,
  );
  await act(async () => {});
}

/** Інша вкладка натиснула «Вийти»: localStorage змінився, браузер шле сюди подію storage. */
async function logoutInOtherTab() {
  localStorage.removeItem("wt.user");
  await act(async () => {
    window.dispatchEvent(new StorageEvent("storage", { key: "wt.user", newValue: null }));
  });
}

describe("UserCard", () => {
  it("вихід в іншій вкладці — картка одразу показує вхід", async () => {
    render(<UserCard />);
    await act(async () => {});
    expect(screen.getByText("Маша")).toBeInTheDocument();

    await logoutInOtherTab();

    expect(screen.queryByText("Маша")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Увійти" })).toBeInTheDocument();
  });

  it("довгий логін має підказку з повним ім'ям", async () => {
    const name = "W".repeat(50);
    setCurrentUser({ id: "u2", name });
    render(<UserCard />);
    await act(async () => {});
    expect(screen.getByText(name)).toHaveAttribute("title", name);
  });
});

describe("HistoryPage", () => {
  it("без входу — форма входу, а не чужі аналізи", async () => {
    setCurrentUser(null);
    const list = vi.spyOn(client, "listAnalyses");
    await renderHistory();
    expect(list).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Увійти" })).toBeInTheDocument();
    expect(screen.getByLabelText("Пароль")).toHaveAttribute("type", "password");
  });

  it("вихід в іншій вкладці — замість історії форма входу", async () => {
    vi.spyOn(client, "listAnalyses").mockResolvedValue([]);
    await renderHistory();
    expect(screen.getByText("Ще немає жодного аналізу.")).toBeInTheDocument();

    await logoutInOtherTab();

    expect(screen.queryByText("Ще немає жодного аналізу.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Увійти" })).toBeInTheDocument();
  });

  it("сесія протухла (401) — показує вхід і забуває користувача", async () => {
    vi.spyOn(client, "listAnalyses").mockRejectedValue(new ApiError("Увійди", 401));
    await renderHistory();
    expect(screen.getByRole("button", { name: "Увійти" })).toBeInTheDocument();
    expect(getCurrentUser()).toBeNull();
  });

  it("показує аналізи й веде на огляд або статус", async () => {
    vi.spyOn(client, "listAnalyses").mockResolvedValue(ITEMS);
    await renderHistory();
    const rows = screen.getAllByRole("link").filter((a) => a.getAttribute("href")?.match(/^\/(analyses|review)\//));
    expect(rows.map((a) => a.getAttribute("href"))).toEqual(["/analyses/a2", "/review/a1", "/review/a0"]);
    expect(screen.getByText(/· відео · 8 повт\.$/)).toBeInTheDocument();
    expect(screen.getByText("Помилок: 1")).toBeInTheDocument();
    expect(screen.getByText("обробляється")).toBeInTheDocument();
    expect(screen.getByText("помилка")).toBeInTheDocument();
    expect(screen.getByText(/наживо/)).toBeInTheDocument();
  });

  it("фільтр за вправою", async () => {
    vi.spyOn(client, "listAnalyses").mockResolvedValue(ITEMS);
    await renderHistory();
    fireEvent.click(within(screen.getByRole("group", { name: "Вправа" })).getByRole("button", { name: "Віджимання" }));
    expect(screen.getAllByText("Віджимання").length).toBeGreaterThan(1);
    expect(screen.queryByText("обробляється")).not.toBeInTheDocument();
  });

  it("порожня історія", async () => {
    vi.spyOn(client, "listAnalyses").mockResolvedValue([]);
    await renderHistory();
    expect(screen.getByText("Ще немає жодного аналізу.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Почати" })).toHaveAttribute("href", "/");
  });

  it("помилка сервера і повторний запит", async () => {
    const spy = vi
      .spyOn(client, "listAnalyses")
      .mockRejectedValueOnce(new Error("Немає зв'язку з сервером"))
      .mockResolvedValueOnce(ITEMS);
    await renderHistory();
    expect(screen.getByRole("alert")).toHaveTextContent("Немає зв'язку з сервером");
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Оновити" }));
    });
    expect(spy).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByText("Помилок: 1")).toBeInTheDocument();
  });
});

describe("groupByDay", () => {
  it("групує поспіль ідучі аналізи одного дня", () => {
    const groups = groupByDay(ITEMS);
    expect(groups.map((g) => g.items.map((i) => i.id))).toEqual([["a2", "a1"], ["a0"]]);
  });
});
