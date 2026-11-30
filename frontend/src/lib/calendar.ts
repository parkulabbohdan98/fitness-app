// Календар тренувань «як на GitHub»: колонки — тижні (пн–нд), клітинки — дні, колір — скільки повторень за день.

import type { DayStat } from "../api";
import { localDayKey } from "./format";

export type Level = 0 | 1 | 2 | 3 | 4;

export interface CalendarDay {
  date: string;
  level: Level;
  workouts: number;
  reps: number;
  /** День ще не настав — клітинка порожня */
  future: boolean;
}

export interface CalendarWeek {
  /** Підпис місяця над тижнем, коли з нього починається новий місяць */
  month: string | null;
  days: CalendarDay[];
}

const MONTHS = ["Січ", "Лют", "Бер", "Кві", "Тра", "Чер", "Лип", "Сер", "Вер", "Жов", "Лис", "Гру"];

/** Рівень клітинки за повтореннями за день: 0, 1–9, 10–19, 20–29, 30+. */
export function levelFor(reps: number, workouts: number): Level {
  if (workouts === 0) return 0;
  if (reps < 10) return 1;
  if (reps < 20) return 2;
  if (reps < 30) return 3;
  return 4;
}

/** Сітка останніх `weeks` тижнів до тижня з `today` включно. */
export function buildCalendar(days: DayStat[], weeks: number, today: Date): CalendarWeek[] {
  const byDate = new Map(days.map((d) => [d.date, d]));
  const todayKey = localDayKey(today);
  const monday = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7) - (weeks - 1) * 7);

  const result: CalendarWeek[] = [];
  let prevMonth = -1;
  for (let w = 0; w < weeks; w++) {
    const start = new Date(monday);
    start.setDate(monday.getDate() + w * 7);
    const month = start.getMonth();
    const week: CalendarWeek = { month: month !== prevMonth ? MONTHS[month] : null, days: [] };
    prevMonth = month;
    for (let d = 0; d < 7; d++) {
      const day = new Date(start);
      day.setDate(start.getDate() + d);
      const key = localDayKey(day);
      const stat = byDate.get(key);
      week.days.push({
        date: key,
        workouts: stat?.workouts ?? 0,
        reps: stat?.reps ?? 0,
        level: levelFor(stat?.reps ?? 0, stat?.workouts ?? 0),
        future: key > todayKey,
      });
    }
    result.push(week);
  }
  // Підпис у самій останній колонці не влазить у ширину календаря
  if (result.length > 1) result[result.length - 1].month = null;
  return result;
}

/** «Серпень – листопад»: перший і останній місяць календаря. */
export function calendarRange(weeks: CalendarWeek[]): string {
  const first = weeks[0]?.days[0]?.date;
  const last = weeks[weeks.length - 1]?.days[0]?.date;
  if (!first || !last) return "";
  const name = (key: string) =>
    new Intl.DateTimeFormat("uk-UA", { month: "long" }).format(new Date(`${key}T12:00:00`));
  const a = name(first);
  const b = name(last);
  const cap = a.charAt(0).toUpperCase() + a.slice(1);
  return a === b ? cap : `${cap} – ${b}`;
}
