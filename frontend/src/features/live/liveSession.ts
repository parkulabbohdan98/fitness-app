// Обгортка WebSocket /ws/live (docs/team/contract.md §4).

import type { Exercise, Landmark, LiveClientMessage, LiveServerMessage, LiveSummaryMessage } from "../../api";

const KNOWN_TYPES = new Set(["status", "rep", "cue", "summary", "error"]);

/** Розбирає повідомлення сервера; невідоме або криве — null. */
export function parseServerMessage(data: unknown): LiveServerMessage | null {
  if (typeof data !== "string") return null;
  try {
    const msg = JSON.parse(data);
    return msg && typeof msg === "object" && KNOWN_TYPES.has(msg.type) ? (msg as LiveServerMessage) : null;
  } catch {
    return null;
  }
}

export interface SocketLike {
  readyState: number;
  send(data: string): void;
  close(): void;
  onopen: ((ev: Event) => void) | null;
  onmessage: ((ev: MessageEvent) => void) | null;
  onclose: ((ev: CloseEvent) => void) | null;
  onerror: ((ev: Event) => void) | null;
}

const OPEN = 1;
const SUMMARY_TIMEOUT_MS = 5000;

export class LiveSession {
  private lastT = -Infinity;
  private summaryWaiters: ((s: LiveSummaryMessage | null) => void)[] = [];
  closed = false;

  constructor(
    private socket: SocketLike,
    private onMessage: (msg: LiveServerMessage) => void,
    private onClose?: () => void,
  ) {
    socket.onmessage = (ev) => {
      const msg = parseServerMessage(ev.data);
      if (!msg) return;
      if (msg.type === "summary") this.resolveSummary(msg);
      this.onMessage(msg);
    };
    socket.onclose = () => {
      this.closed = true;
      this.resolveSummary(null);
      this.onClose?.();
    };
  }

  static open(
    url: string,
    onMessage: (msg: LiveServerMessage) => void,
    onClose?: () => void,
  ): Promise<LiveSession> {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(url);
      ws.onopen = () => resolve(new LiveSession(ws, onMessage, onClose));
      ws.onerror = () => reject(new Error("Не вдалося з'єднатися з сервером живого режиму"));
    });
  }

  private send(msg: LiveClientMessage) {
    if (this.socket.readyState === OPEN) this.socket.send(JSON.stringify(msg));
  }

  start(exercise: Exercise, width: number, height: number) {
    this.send({ type: "start", exercise, width, height });
  }

  /** t_ms має строго зростати — повтори й «назад у часі» відкидаємо тут, а не на сервері. */
  sendFrame(tMs: number, landmarks: Landmark[] | null): boolean {
    if (tMs <= this.lastT) return false;
    this.lastT = tMs;
    this.send({ type: "frame", t_ms: Math.round(tMs * 10) / 10, landmarks });
    return true;
  }

  /** Надсилає stop і чекає summary (або закриття / таймаут → null). */
  stop(): Promise<LiveSummaryMessage | null> {
    if (this.closed) return Promise.resolve(null);
    const p = new Promise<LiveSummaryMessage | null>((resolve) => {
      this.summaryWaiters.push(resolve);
      setTimeout(() => resolve(null), SUMMARY_TIMEOUT_MS);
    });
    this.send({ type: "stop" });
    return p;
  }

  close() {
    this.closed = true;
    this.socket.close();
  }

  private resolveSummary(s: LiveSummaryMessage | null) {
    const waiters = this.summaryWaiters;
    this.summaryWaiters = [];
    waiters.forEach((w) => w(s));
  }
}
