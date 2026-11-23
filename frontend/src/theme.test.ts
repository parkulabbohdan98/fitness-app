import { afterEach, describe, expect, it, vi } from "vitest";

import { getTheme, setTheme, THEME_STORAGE_KEY } from "./theme";

afterEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
  vi.unstubAllGlobals();
});

describe("theme", () => {
  it("без вибору — як у системі", () => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("light"), addEventListener() {}, removeEventListener() {} }));
    expect(getTheme()).toBe("light");
  });

  it("вибір зберігається і ставить data-theme", () => {
    setTheme("light");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(getTheme()).toBe("light");
  });

  it("недоступний localStorage не ламає перемикання", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("private mode");
    });
    setTheme("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    vi.restoreAllMocks();
  });
});
