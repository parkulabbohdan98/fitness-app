// Чисті функції екрана огляду: форматування, вердикт, пошук моментів для перемотування.
// Без React, щоб покрити тестами окремо від верстки.

import type { AnalysisResult, Rep, RepMistake, Rule } from "../../api";

export const REP_ANGLE_NAMES: Record<string, string> = {
  knee: "Кут у коліні",
  elbow: "Кут у лікті",
};

export type Tone = "ok" | "bad" | "warn";

export interface Verdict {
  tone: Tone;
  text: string;
}

/** 7.46 → «0:07.5»; для перемотування й підписів. */
export function formatTime(seconds: number): string {
  const safe = Math.max(0, seconds);
  const minutes = Math.floor(safe / 60);
  const rest = (safe - minutes * 60).toFixed(1).padStart(4, "0");
  return `${minutes}:${rest}`;
}

/** Градуси для людини: ціле, а все, що менше за 1°, — «<1». */
export function formatDegrees(value: number): string {
  const rounded = Math.round(Math.abs(value));
  return rounded === 0 ? "<1" : String(rounded);
}

/** «≤ 10°» для правила "max", «≥ 145°» для "min". */
export function ruleNorm(rule: Rule): string {
  const sign = rule.direction === "max" ? "≤" : "≥";
  return `${sign} ${rule.limit}${rule.unit}`;
}

export function verdict(result: AnalysisResult): Verdict {
  if (result.rep_count === 0) {
    return { tone: "warn", text: "Повторень не знайдено" };
  }
  if (result.mistakes.length === 0) {
    return { tone: "ok", text: "Техніка в нормі" };
  }
  const n = result.mistakes.length;
  // Без червоного й без «помилок»: людина старалась, а частина відхилень — на кілька градусів
  return { tone: "warn", text: n === 1 ? "Є над чим попрацювати" : `Є над чим попрацювати: ${n}` };
}

/** «у 2 з 3 повторень (67%)». */
export function shareText(reps: number[], repCount: number, share: number): string {
  return `у ${reps.length} з ${repCount} повторень (${Math.round(share * 100)}%)`;
}

export interface Moment {
  rep: Rep;
  mistake: RepMistake;
}

/** Повторення з найбільшою амплітудою помилки `code` — туди перемотує клік по помилці. */
export function worstMoment(reps: Rep[], code: string): Moment | null {
  let best: Moment | null = null;
  for (const rep of reps) {
    for (const mistake of rep.mistakes) {
      if (mistake.code === code && (!best || mistake.excess > best.mistake.excess)) {
        best = { rep, mistake };
      }
    }
  }
  return best;
}

export function repMistake(rep: Rep, code: string): RepMistake | undefined {
  return rep.mistakes.find((m) => m.code === code);
}

/** Повторення, у межах якого лежить момент `t`, або null.
 * Повторення йдуть впритул (кінець одного = початок наступного) — на межі беремо наступне,
 * бо клік по номеру повторення перемотує саме на його початок. */
export function repAt(reps: Rep[], t: number): Rep | null {
  for (let i = reps.length - 1; i >= 0; i--) {
    if (t >= reps[i].start_s && t <= reps[i].end_s) return reps[i];
  }
  return null;
}

/** Яке правило показати на графіку спершу: найчастішу помилку відео, інакше перше правило. */
export function defaultRuleCode(result: AnalysisResult): string | null {
  return result.mistakes[0]?.code ?? result.rules[0]?.code ?? null;
}

export function passedRules(result: AnalysisResult): Rule[] {
  const failed = new Set(result.mistakes.map((m) => m.code));
  return result.rules.filter((rule) => !failed.has(rule.code));
}

export interface Point {
  t: number;
  v: number;
}

/** Ряд кута → неперервні відрізки (null — людини не видно, лінію там рвемо). */
export function segments(t: (number | null)[], values: (number | null)[]): Point[][] {
  const out: Point[][] = [];
  let current: Point[] = [];
  const n = Math.min(t.length, values.length);
  for (let i = 0; i < n; i++) {
    const v = values[i];
    const time = t[i];
    if (v === null || time === null || !Number.isFinite(v)) {
      if (current.length) out.push(current);
      current = [];
    } else {
      current.push({ t: time, v });
    }
  }
  if (current.length) out.push(current);
  return out;
}

/** Межі осі Y з запасом; враховує межу правила, щоб лінія `limit` завжди була видна. */
export function valueRange(values: (number | null)[], extra: number[] = []): [number, number] {
  const finite = [...values, ...extra].filter((v): v is number => v !== null && Number.isFinite(v));
  if (finite.length === 0) return [0, 1];
  let lo = Math.min(...finite);
  let hi = Math.max(...finite);
  if (hi - lo < 1) {
    lo -= 1;
    hi += 1;
  }
  const pad = (hi - lo) * 0.08;
  return [lo - pad, hi + pad];
}
