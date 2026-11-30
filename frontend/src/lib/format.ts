// Дати, час і множина українською — для головної та історії.

/** Українська множина: plural(1, «тиждень», «тижні», «тижнів»). */
export function plural(n: number, one: string, few: string, many: string): string {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}

function capitalize(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function startOfDay(d: Date): number {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
}

const DAY_MS = 86_400_000;

/** Скільки календарних днів між датами (за місцевим часом). */
function daysBetween(earlier: Date, later: Date): number {
  return Math.round((startOfDay(later) - startOfDay(earlier)) / DAY_MS);
}

const weekday = new Intl.DateTimeFormat("uk-UA", { weekday: "long" });
const dayMonth = new Intl.DateTimeFormat("uk-UA", { day: "numeric", month: "short" });
const dayMonthLong = new Intl.DateTimeFormat("uk-UA", { day: "numeric", month: "long" });
const clockFormat = new Intl.DateTimeFormat("uk-UA", { hour: "2-digit", minute: "2-digit" });

/** «Понеділок, 23 листопада» — шапка головного екрана. */
export function longDate(d: Date): string {
  return `${capitalize(weekday.format(d))}, ${dayMonthLong.format(d)}`;
}

/** «18:42». */
export function clock(iso: string): string {
  return clockFormat.format(new Date(iso));
}

/** Коли був підхід: «щойно», «31 хв тому», «3 год тому», «Вчора», «Субота», «12 лист.». */
export function relativeTime(iso: string, now = new Date()): string {
  const then = new Date(iso);
  const minutes = Math.floor((now.getTime() - then.getTime()) / 60_000);
  const days = daysBetween(then, now);
  if (days === 0) {
    if (minutes < 1) return "щойно";
    if (minutes < 60) return `${minutes} хв тому`;
    return `${Math.floor(minutes / 60)} год тому`;
  }
  if (days === 1) return "Вчора";
  if (days < 7) return capitalize(weekday.format(then));
  return dayMonth.format(then);
}

/** Заголовок групи в історії: «Сьогодні», «Вчора» або «20 лист.». */
export function dayLabel(iso: string, now = new Date()): string {
  const days = daysBetween(new Date(iso), now);
  if (days === 0) return "Сьогодні";
  if (days === 1) return "Вчора";
  return dayMonth.format(new Date(iso));
}

/** Ключ дня за місцевим часом: YYYY-MM-DD. */
export function localDayKey(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** «Непідтримуваний формат. Дозволено: …» → заголовок і пояснення для Alert. */
export function splitMessage(message: string): [string, string | undefined] {
  const i = message.indexOf(". ");
  return i > 0 ? [message.slice(0, i), message.slice(i + 2)] : [message, undefined];
}
