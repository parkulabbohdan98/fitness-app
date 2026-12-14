// Хто увійшов (кеш; справжня сесія — HttpOnly cookie, див. api/auth.ts) і план, за яким
// знімаємо наступне відео. Обидва — у localStorage, щоб пережити перезавантаження сторінки.

import type { Exercise } from "./api/types";

export interface CurrentUser {
  id: string;
  name: string;
}

export interface PendingPlan {
  planId: string;
  exercise: Exercise;
}

const USER_KEY = "wt.user";
const PLAN_KEY = "wt.nextPlan";

function read<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null; // приватний режим або зіпсований запис
  }
}

function write(key: string, value: unknown) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* без сховища — працюємо без історії */
  }
}

export const getCurrentUser = () => read<CurrentUser>(USER_KEY);
export const setCurrentUser = (user: CurrentUser | null) => write(USER_KEY, user);

/** Вхід чи вихід в іншій вкладці (подія storage); повертає функцію відписки. */
export function onCurrentUserChange(listener: (user: CurrentUser | null) => void): () => void {
  const handle = (event: StorageEvent) => {
    // key === null — сховище очистили повністю
    if (event.key === USER_KEY || event.key === null) listener(getCurrentUser());
  };
  window.addEventListener("storage", handle);
  return () => window.removeEventListener("storage", handle);
}

/** План, за яким користувач збирається зняти наступне відео цієї вправи. */
export function pendingPlanFor(exercise: Exercise): string | null {
  const plan = read<PendingPlan>(PLAN_KEY);
  return plan && plan.exercise === exercise ? plan.planId : null;
}
export const setPendingPlan = (plan: PendingPlan | null) => write(PLAN_KEY, plan);
