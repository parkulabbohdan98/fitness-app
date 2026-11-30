import { describe, expect, it } from "vitest";

import { dayLabel, longDate, plural, relativeTime, splitMessage } from "./format";

const NOW = new Date(2026, 10, 23, 18, 42);

describe("format", () => {
  it("українська множина", () => {
    expect(plural(1, "тиждень", "тижні", "тижнів")).toBe("тиждень");
    expect(plural(3, "тиждень", "тижні", "тижнів")).toBe("тижні");
    expect(plural(5, "тиждень", "тижні", "тижнів")).toBe("тижнів");
    expect(plural(11, "тиждень", "тижні", "тижнів")).toBe("тижнів");
    expect(plural(22, "тиждень", "тижні", "тижнів")).toBe("тижні");
  });

  it("відносний час", () => {
    expect(relativeTime(new Date(2026, 10, 23, 18, 11).toISOString(), NOW)).toBe("31 хв тому");
    expect(relativeTime(new Date(2026, 10, 23, 15, 0).toISOString(), NOW)).toBe("3 год тому");
    expect(relativeTime(new Date(2026, 10, 22, 20, 0).toISOString(), NOW)).toBe("Вчора");
    expect(relativeTime(new Date(2026, 10, 21, 9, 0).toISOString(), NOW)).toBe("Субота");
  });

  it("заголовок дня і дата в шапці", () => {
    expect(dayLabel(new Date(2026, 10, 23, 8).toISOString(), NOW)).toBe("Сьогодні");
    expect(dayLabel(new Date(2026, 10, 22, 8).toISOString(), NOW)).toBe("Вчора");
    expect(longDate(NOW)).toBe("Понеділок, 23 листопада");
  });

  it("повідомлення про помилку → заголовок і пояснення", () => {
    expect(splitMessage("Непідтримуваний формат. Дозволено: .mp4")).toEqual(["Непідтримуваний формат", "Дозволено: .mp4"]);
    expect(splitMessage("Файл завеликий: максимум 100 МБ")).toEqual(["Файл завеликий: максимум 100 МБ", undefined]);
  });
});
