// Світла / темна тема. Вибір користувача — у localStorage і в data-theme на <html>;
// без вибору — як у системі (prefers-color-scheme, див. styles/tokens.css).
// Той самий ключ читає інлайн-скрипт в index.html, щоб тема не блимала при завантаженні.

import { useSyncExternalStore } from "react";

export type Theme = "light" | "dark";

export const THEME_STORAGE_KEY = "theme";
const THEME_COLORS: Record<Theme, string> = { dark: "#0a0b0b", light: "#f3f5f4" };

const listeners = new Set<() => void>();

function storedTheme(): Theme | null {
  try {
    const value = window.localStorage.getItem(THEME_STORAGE_KEY);
    return value === "light" || value === "dark" ? value : null;
  } catch {
    return null;
  }
}

function lightMedia(): MediaQueryList | null {
  return typeof window.matchMedia === "function" ? window.matchMedia("(prefers-color-scheme: light)") : null;
}

/** Поточна тема: вибір користувача, інакше системна (за замовчуванням темна). */
export function getTheme(): Theme {
  return storedTheme() ?? (lightMedia()?.matches ? "light" : "dark");
}

function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", THEME_COLORS[theme]);
}

export function setTheme(theme: Theme) {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    /* приватний режим — тема діє до перезавантаження */
  }
  applyTheme(theme);
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  const media = lightMedia();
  media?.addEventListener?.("change", listener);
  return () => {
    listeners.delete(listener);
    media?.removeEventListener?.("change", listener);
  };
}

/** Тема для React-компонентів; оновлюється при перемиканні та зміні системної теми. */
export function useTheme(): [Theme, (theme: Theme) => void] {
  const theme = useSyncExternalStore(subscribe, getTheme, () => "dark" as Theme);
  return [theme, setTheme];
}
