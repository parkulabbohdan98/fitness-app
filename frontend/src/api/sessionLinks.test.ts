// createAnalysis прив'язує сесію до поточного користувача й до плану («Записати наступне тренування»).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { pendingPlanFor, setCurrentUser, setPendingPlan } from "../user";
import { createAnalysis } from "./client";

let sent: FormData | null = null;

class FakeXhr {
  status = 202;
  response = { id: "a1", status: "processing" };
  responseType = "";
  upload = { onprogress: null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  open() {}
  send(body: FormData) {
    sent = body;
    this.onload?.();
  }
}

beforeEach(() => {
  localStorage.clear();
  sent = null;
  vi.stubGlobal("XMLHttpRequest", FakeXhr);
});

afterEach(() => vi.unstubAllGlobals());

describe("createAnalysis: зв'язки сесії", () => {
  it("без користувача — без user_id і plan_id", async () => {
    await createAnalysis(new Blob(["v"]), "set.mp4", "squats");
    expect(sent?.get("user_id")).toBeNull();
    expect(sent?.get("plan_id")).toBeNull();
  });

  it("користувач і план тієї ж вправи; після відправки план скидається", async () => {
    setCurrentUser({ id: "u1", name: "Богдан" });
    setPendingPlan({ planId: "p1", exercise: "squats" });
    await createAnalysis(new Blob(["v"]), "set.mp4", "squats");
    // Чия сесія — бекенд знає з cookie; поле user_id більше не шлемо
    expect(sent?.get("user_id")).toBeNull();
    expect(sent?.get("plan_id")).toBe("p1");
    expect(pendingPlanFor("squats")).toBeNull();
  });

  it("план іншої вправи не чіпаємо", async () => {
    setCurrentUser({ id: "u1", name: "Богдан" });
    setPendingPlan({ planId: "p1", exercise: "pushups" });
    await createAnalysis(new Blob(["v"]), "set.mp4", "squats");
    expect(sent?.get("plan_id")).toBeNull();
    expect(pendingPlanFor("pushups")).toBe("p1");
  });
});
