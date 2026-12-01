import { describe, expect, it, vi } from "vitest";

import type { Landmark, LiveServerMessage } from "../../api";
import { frameSizeChanged, shouldMirror } from "./camera";
import { CuePlayer, MAX_QUEUE, type CueBackend } from "./cuePlayer";
import { LiveSession, parseServerMessage, type SocketLike } from "./liveSession";
import { MockLiveSocket } from "./mockSocket";
import { toLandmarks } from "./pose";
import { pickRecorderFormat } from "./recorder";
import { visibleSegments } from "./skeleton";
import { FrameThrottle } from "./throttle";

describe("FrameThrottle", () => {
  it("пропускає не більше 15 кадрів за секунду при 30 fps камери", () => {
    const t = new FrameThrottle(15);
    let sent = 0;
    for (let i = 0; i < 30; i++) if (t.shouldSend(i * (1000 / 30))) sent++;
    expect(sent).toBe(15);
  });

  it("при 60 fps — теж ≤ 15", () => {
    const t = new FrameThrottle(15);
    let sent = 0;
    for (let i = 0; i < 60; i++) if (t.shouldSend(i * (1000 / 60))) sent++;
    expect(sent).toBeLessThanOrEqual(15);
    expect(sent).toBeGreaterThanOrEqual(14);
  });
});

function fakeBackend(opts: { file?: boolean; voice?: boolean } = {}) {
  const log: string[] = [];
  let release: () => void = () => {};
  const backend: CueBackend = {
    playFile: vi.fn(async (url: string) => {
      if (!opts.file) throw new Error("404");
      log.push(`file:${url}`);
      await new Promise<void>((r) => (release = r));
    }),
    speak: vi.fn(async (text: string) => {
      log.push(`speak:${text}`);
    }),
    canSpeak: () => !!opts.voice,
  };
  return { backend, log, release: () => release() };
}

describe("CuePlayer", () => {
  it("грає файл, а наступні підказки чекають у черзі без накладань", async () => {
    const { backend, log, release } = fakeBackend({ file: true });
    const p = new CuePlayer(backend);
    p.push({ text: "Опускайся нижче", audio: "shallow_bottom.mp3" });
    p.push({ text: "Випрямляй руки", audio: "no_lockout.mp3" });
    await Promise.resolve();
    expect(log).toEqual(["file:/cues/shallow_bottom.mp3"]);
    expect(p.busy).toBe(true);
    release();
    await vi.waitFor(() => expect(log).toHaveLength(2));
    expect(log[1]).toBe("file:/cues/no_lockout.mp3");
  });

  it("немає файлу → speechSynthesis; немає голосу → тиша", async () => {
    const withVoice = fakeBackend({ voice: true });
    new CuePlayer(withVoice.backend).push({ text: "Підніми тулуб", audio: "forward_lean.mp3" });
    await vi.waitFor(() => expect(withVoice.log).toEqual(["speak:Підніми тулуб"]));

    const silent = fakeBackend();
    const p = new CuePlayer(silent.backend);
    p.push({ text: "Підніми тулуб" });
    await vi.waitFor(() => expect(p.busy).toBe(false));
    expect(silent.log).toEqual([]);
  });

  it("черга обрізається до найсвіжіших підказок", async () => {
    const { backend, log, release } = fakeBackend({ file: true });
    const p = new CuePlayer(backend);
    for (let i = 1; i <= 5; i++) p.push({ text: `${i}`, audio: `${i}.mp3` });
    await Promise.resolve();
    for (let i = 0; i < 5; i++) {
      release();
      await new Promise((r) => setTimeout(r, 0));
    }
    // Перша вже грала; з решти лишились останні MAX_QUEUE
    expect(log).toEqual(["file:/cues/1.mp3", ...["4", "5"].slice(-MAX_QUEUE).map((n) => `file:/cues/${n}.mp3`)]);
  });

  it("вимкнений звук нічого не ставить у чергу", async () => {
    const { backend, log } = fakeBackend({ voice: true });
    const p = new CuePlayer(backend);
    p.enabled = false;
    p.push({ text: "x" });
    await new Promise((r) => setTimeout(r, 0));
    expect(log).toEqual([]);
  });

  it("підказка, що так і не закінчилась, не глушить наступні — таймаут", async () => {
    const { backend, log } = fakeBackend({ file: true }); // release() не викликаємо: звук «завис»
    const stop = vi.fn();
    const p = new CuePlayer({ ...backend, stop }, 20);
    p.push({ text: "1", audio: "1.mp3" });
    p.push({ text: "2", audio: "2.mp3" });
    await vi.waitFor(() => expect(log).toEqual(["file:/cues/1.mp3", "file:/cues/2.mp3"]));
    expect(stop).toHaveBeenCalled();
  });

  it("reset() після зависання — новий підхід знову говорить", async () => {
    const { backend, log } = fakeBackend({ file: true });
    const p = new CuePlayer(backend, 60_000); // таймаут не встигне — рятує лише reset
    p.push({ text: "старий", audio: "old.mp3" });
    await Promise.resolve();
    expect(p.busy).toBe(true);
    p.reset();
    expect(p.busy).toBe(false);
    p.push({ text: "новий", audio: "new.mp3" });
    await vi.waitFor(() => expect(log).toEqual(["file:/cues/old.mp3", "file:/cues/new.mp3"]));
  });
});

describe("frameSizeChanged", () => {
  it("поворот телефона посеред підходу міняє розмір кадру", () => {
    expect(frameSizeChanged({ width: 1280, height: 960 }, { videoWidth: 960, videoHeight: 1280 })).toBe(true);
    expect(frameSizeChanged({ width: 1280, height: 960 }, { videoWidth: 1280, videoHeight: 960 })).toBe(false);
    // Кадр ще не готовий — не поворот
    expect(frameSizeChanged({ width: 1280, height: 960 }, { videoWidth: 0, videoHeight: 0 })).toBe(false);
  });
});

class FakeSocket implements SocketLike {
  readyState = 1;
  sent: unknown[] = [];
  onopen = null;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onclose: ((ev: CloseEvent) => void) | null = null;
  onerror = null;
  send(data: string) {
    this.sent.push(JSON.parse(data));
  }
  close() {
    this.readyState = 3;
    this.onclose?.({} as CloseEvent);
  }
  receive(msg: unknown) {
    this.onmessage?.({ data: JSON.stringify(msg) } as MessageEvent);
  }
}

describe("LiveSession", () => {
  it("parseServerMessage відкидає сміття й невідомі типи", () => {
    expect(parseServerMessage("{bad")).toBeNull();
    expect(parseServerMessage(JSON.stringify({ type: "hello" }))).toBeNull();
    expect(parseServerMessage(JSON.stringify({ type: "rep", count: 1, rep: { index: 1, mistakes: [] } }))).toMatchObject({
      type: "rep",
    });
  });

  it("шле start / frame за контрактом і не пускає t_ms назад", () => {
    const ws = new FakeSocket();
    const s = new LiveSession(ws, () => {});
    s.start("squats", 720, 1280);
    expect(s.sendFrame(100, null)).toBe(true);
    expect(s.sendFrame(100, null)).toBe(false);
    expect(s.sendFrame(50, null)).toBe(false);
    expect(ws.sent).toEqual([
      { type: "start", exercise: "squats", width: 720, height: 1280 },
      { type: "frame", t_ms: 100, landmarks: null },
    ]);
  });

  it("stop чекає summary", async () => {
    const ws = new FakeSocket();
    const got: LiveServerMessage[] = [];
    const s = new LiveSession(ws, (m) => got.push(m));
    const pending = s.stop();
    expect(ws.sent.at(-1)).toEqual({ type: "stop" });
    ws.receive({ type: "summary", rep_count: 4, mistakes: [] });
    await expect(pending).resolves.toEqual({ type: "summary", rep_count: 4, mistakes: [] });
    expect(got.map((m) => m.type)).toEqual(["summary"]);
  });

  it("закриття без summary → null", async () => {
    const ws = new FakeSocket();
    const s = new LiveSession(ws, () => {});
    const pending = s.stop();
    ws.close();
    await expect(pending).resolves.toBeNull();
  });

  it("MockLiveSocket віддає ready, повторення і підказку", async () => {
    const got: LiveServerMessage[] = [];
    const s = new LiveSession(new MockLiveSocket(), (m) => got.push(m));
    const pose = Array.from({ length: 33 }, () => [0.5, 0.5, 0, 1] as Landmark);
    s.start("squats", 720, 1280);
    s.sendFrame(0, pose);
    s.sendFrame(3100, pose);
    s.sendFrame(6200, pose);
    const summary = await s.stop();
    expect(got.map((m) => m.type)).toEqual(["status", "rep", "rep", "cue", "summary"]);
    expect(summary?.rep_count).toBe(2);
  });
});

describe("pose / skeleton / recorder", () => {
  it("toLandmarks: 33 точки → [x, y, z, visibility]", () => {
    const pose = Array.from({ length: 33 }, (_, i) => ({ x: i / 33, y: 0.5, z: 0, visibility: 0.9 }));
    const out = toLandmarks(pose)!;
    expect(out).toHaveLength(33);
    expect(out[0]).toEqual([0, 0.5, 0, 0.9]);
    expect(toLandmarks(undefined)).toBeNull();
    expect(toLandmarks(pose.slice(1))).toBeNull();
  });

  it("лінії з погано видимими точками не малюються", () => {
    const pts = Array.from({ length: 33 }, () => [0.5, 0.5, 0, 0.9] as Landmark);
    expect(visibleSegments(pts, 100, 100)).toHaveLength(14);
    pts[11] = [0.5, 0.5, 0, 0.2]; // ліве плече
    expect(visibleSegments(pts, 100, 100)).toHaveLength(11);
  });

  it("дзеркалимо фронтальну й вебкамеру ноутбука (напрям невідомий), задню — ні", () => {
    const stream = (facingMode?: string) =>
      ({ getVideoTracks: () => [{ getSettings: () => (facingMode ? { facingMode } : {}) }] }) as unknown as MediaStream;
    expect(shouldMirror(stream("user"))).toBe(true);
    expect(shouldMirror(stream())).toBe(true);
    expect(shouldMirror(stream("environment"))).toBe(false);
    expect(shouldMirror(null)).toBe(false);
  });

  it("формат запису: webm, а в Safari — mp4", () => {
    expect(pickRecorderFormat((t) => t.startsWith("video/webm"))).toEqual({
      mimeType: "video/webm;codecs=vp9",
      ext: ".webm",
    });
    expect(pickRecorderFormat((t) => t === "video/mp4")).toEqual({ mimeType: "video/mp4", ext: ".mp4" });
    expect(pickRecorderFormat(() => false)).toBeNull();
  });
});
