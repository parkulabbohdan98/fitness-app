import { describe, expect, it } from "vitest";

import { buildCalendar, calendarRange, levelFor } from "./calendar";

// Понеділок, 23 листопада 2026
const TODAY = new Date(2026, 10, 23, 12);

describe("buildCalendar", () => {
  it("17 тижнів з понеділка, сьогодні — останній тиждень, майбутні дні порожні", () => {
    const weeks = buildCalendar([], 17, TODAY);
    expect(weeks).toHaveLength(17);
    expect(weeks[0].days[0].date).toBe("2026-08-03");
    const last = weeks[16].days;
    expect(last[0].date).toBe("2026-11-23");
    expect(last[0].future).toBe(false);
    expect(last.slice(1).every((d) => d.future)).toBe(true);
  });

  it("рівень клітинки — за повтореннями дня", () => {
    const weeks = buildCalendar([{ date: "2026-11-20", workouts: 2, reps: 25 }], 17, TODAY);
    const day = weeks.flatMap((w) => w.days).find((d) => d.date === "2026-11-20");
    expect(day).toMatchObject({ workouts: 2, reps: 25, level: 3 });
  });

  it("підпис місяця — на першому тижні місяця, крім останньої колонки", () => {
    const weeks = buildCalendar([], 17, TODAY);
    expect(weeks[0].month).toBe("Сер");
    expect(weeks.filter((w) => w.month).map((w) => w.month)).toEqual(["Сер", "Вер", "Жов", "Лис"]);
    expect(weeks[16].month).toBeNull();
  });

  it("діапазон місяців", () => {
    expect(calendarRange(buildCalendar([], 17, TODAY))).toBe("Серпень – листопад");
  });
});

describe("levelFor", () => {
  it("0 без тренувань, далі 1–4 за повтореннями", () => {
    expect(levelFor(0, 0)).toBe(0);
    expect(levelFor(0, 1)).toBe(1);
    expect(levelFor(9, 1)).toBe(1);
    expect(levelFor(10, 1)).toBe(2);
    expect(levelFor(29, 2)).toBe(3);
    expect(levelFor(30, 2)).toBe(4);
  });
});
