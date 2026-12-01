// Вхід за логіном і паролем (POST /api/auth/*). Сесія — HttpOnly cookie, її ставить бекенд;
// тут лише запити й кеш «хто увійшов» у localStorage (user.ts), щоб показувати ім'я без запиту.
// З VITE_USE_MOCKS=1 — без бекенду: будь-який логін і пароль «входять».

import { getCurrentUser, setCurrentUser, setPendingPlan, type CurrentUser } from "../user";
import { USE_MOCKS } from "./client";
import { ApiError } from "./errors";

export interface AuthUser {
  id: string;
  name: string;
}

async function send<T>(url: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, {
      method: "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Немає зв'язку з сервером", 0);
  }
  if (!res.ok) {
    let text = `Помилка сервера (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") text = data.detail;
    } catch {
      /* тіло не JSON */
    }
    throw new ApiError(text, res.status);
  }
  return (res.status === 204 ? null : await res.json()) as T;
}

function remember(user: AuthUser): CurrentUser {
  const current = { id: user.id, name: user.name };
  setCurrentUser(current);
  return current;
}

const mockUser = (login: string): AuthUser => ({ id: `mock-${login}`, name: login });

export async function registerUser(login: string, password: string): Promise<CurrentUser> {
  if (USE_MOCKS) return remember(mockUser(login));
  return remember(await send<AuthUser>("/api/auth/register", { login, password }));
}

export async function loginUser(login: string, password: string): Promise<CurrentUser> {
  if (USE_MOCKS) return remember(mockUser(login));
  return remember(await send<AuthUser>("/api/auth/login", { login, password }));
}

/** Вийти: сесію на сервері закриваємо, кеш і відкладений план — чистимо навіть без мережі. */
export async function logoutUser(): Promise<void> {
  setCurrentUser(null);
  setPendingPlan(null);
  if (USE_MOCKS) return;
  try {
    await send("/api/auth/logout");
  } catch {
    /* немає мережі — cookie сама протухне */
  }
}

/** Хто увійшов насправді (cookie могла протухнути). Немає мережі — лишаємо кеш як є. */
export async function syncCurrentUser(): Promise<CurrentUser | null> {
  if (USE_MOCKS) return getCurrentUser();
  let res: Response;
  try {
    res = await fetch("/api/auth/me");
  } catch {
    return getCurrentUser();
  }
  if (res.status === 401) {
    setCurrentUser(null);
    return null;
  }
  if (!res.ok) return getCurrentUser();
  return remember((await res.json()) as AuthUser);
}
