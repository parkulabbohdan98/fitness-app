import { EXERCISES, type Exercise } from "../api";

export function isExercise(value: string | null | undefined): value is Exercise {
  return EXERCISES.includes(value as Exercise);
}

/** Вправа з query-параметра ?exercise=…, за замовчуванням — віджимання. */
export function parseExercise(value: string | null): Exercise {
  return isExercise(value) ? value : "pushups";
}
