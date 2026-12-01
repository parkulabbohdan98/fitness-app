import { describe, expect, it } from "vitest";

import type { AnalysisResult, Rep, Rule } from "../../api";
import squats from "./fixtures/squats_subject_019.json";
import {
  defaultRuleCode,
  formatDegrees,
  formatTime,
  passedRules,
  repAt,
  ruleNorm,
  segments,
  shareText,
  valueRange,
  verdict,
  worstMoment,
} from "./model";

const result = squats as AnalysisResult;

function rep(index: number, start: number, end: number, mistakes: Rep["mistakes"] = []): Rep {
  return { index, start_s: start, bottom_s: (start + end) / 2, end_s: end, metrics: {}, mistakes };
}

const maxRule: Rule = {
  code: "shallow_depth",
  name: "Недостатня глибина",
  metric: "thigh_bottom",
  series: "thigh",
  direction: "max",
  limit: 15,
  unit: "°",
  tip: "",
  cue: "",
};

describe("форматування", () => {
  it("час — хвилини й секунди з десятою", () => {
    expect(formatTime(7.46)).toBe("0:07.5");
    expect(formatTime(65)).toBe("1:05.0");
    expect(formatTime(-1)).toBe("0:00.0");
  });

  it("градуси — ціле, менше за 1° — «<1»", () => {
    expect(formatDegrees(14.93)).toBe("15");
    expect(formatDegrees(0.3)).toBe("<1");
  });

  it("норма правила залежить від напряму", () => {
    expect(ruleNorm(maxRule)).toBe("≤ 15°");
    expect(ruleNorm({ ...maxRule, direction: "min", limit: 130 })).toBe("≥ 130°");
  });

  it("частка повторень з помилкою", () => {
    expect(shareText([1, 3], 3, 0.667)).toBe("у 2 з 3 повторень (67%)");
  });
});

describe("вердикт", () => {
  it("помилки відео → м'яке warn, без помилок → ok, без повторень → warn", () => {
    expect(verdict(result)).toMatchObject({ tone: "warn", text: expect.stringContaining("Є над чим попрацювати") });
    expect(verdict({ ...result, mistakes: [] })).toEqual({ tone: "ok", text: "Техніка в нормі" });
    expect(verdict({ ...result, rep_count: 0, reps: [], mistakes: [] }).tone).toBe("warn");
  });
});

describe("моменти для перемотування", () => {
  it("worstMoment бере повторення з найбільшою амплітудою", () => {
    const reps = [
      rep(1, 0, 1, [{ code: "a", value: 20, limit: 15, excess: 5, worst_s: 0.5 }]),
      rep(2, 1, 2, [{ code: "a", value: 30, limit: 15, excess: 15, worst_s: 1.4 }]),
      rep(3, 2, 3, [{ code: "b", value: 99, limit: 15, excess: 84, worst_s: 2.5 }]),
    ];
    expect(worstMoment(reps, "a")?.mistake.worst_s).toBe(1.4);
    expect(worstMoment(reps, "missing")).toBeNull();
  });

  it("на справжньому відео — повторення з max_excess помилки відео", () => {
    const mistake = result.mistakes[0];
    expect(worstMoment(result.reps, mistake.code)?.mistake.excess).toBe(mistake.max_excess);
  });

  it("repAt знаходить повторення за часом", () => {
    const reps = [rep(1, 0, 1), rep(2, 2, 3)];
    expect(repAt(reps, 2.5)?.index).toBe(2);
    expect(repAt(reps, 1.5)).toBeNull();
  });

  it("repAt на спільній межі повторень бере наступне", () => {
    const reps = [rep(1, 0, 1), rep(2, 1, 2)];
    expect(repAt(reps, 1)?.index).toBe(2);
    expect(repAt(reps, 0.5)?.index).toBe(1);
  });

  it("на графіку спершу — помилка відео, а пройдені правила окремо", () => {
    expect(defaultRuleCode(result)).toBe(result.mistakes[0].code);
    expect(defaultRuleCode({ ...result, mistakes: [] })).toBe(result.rules[0].code);
    expect(passedRules(result).map((r) => r.code)).not.toContain(result.mistakes[0].code);
  });
});

describe("ряди для графіка", () => {
  it("null рве лінію на відрізки", () => {
    const parts = segments([0, 0.1, 0.2, 0.3, 0.4], [1, 2, null, 4, 5]);
    expect(parts.map((p) => p.map((x) => x.v))).toEqual([[1, 2], [4, 5]]);
    expect(segments([0, 0.1], [null, null])).toEqual([]);
  });

  it("вісь Y охоплює межу правила, навіть якщо ряд її не досягає", () => {
    const [lo, hi] = valueRange([100, 120], [145]);
    expect(lo).toBeLessThan(100);
    expect(hi).toBeGreaterThan(145);
    expect(valueRange([null])).toEqual([0, 1]);
  });
});
