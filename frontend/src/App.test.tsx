import { act, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { setCurrentUser } from "./user";

beforeEach(() => {
  localStorage.clear();
  setCurrentUser(null);
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("App", () => {
  it.each(["/history", "/history/"])("таб-бар є на %s (зі слешем у кінці теж)", async (path) => {
    render(
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>,
    );
    await act(async () => {});
    expect(screen.getByRole("navigation", { name: "Розділи" })).toBeInTheDocument();
  });
});
