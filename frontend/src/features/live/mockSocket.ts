// VITE_USE_MOCKS=1: імітація /ws/live у браузері — та сама поведінка, що в заглушці бекенду
// (ready на першому кадрі з людиною, повторення кожні 3 с, підказка на кожне друге).

import type { LiveClientMessage, LiveServerMessage } from "../../api";
import type { SocketLike } from "./liveSession";

export class MockLiveSocket implements SocketLike {
  readyState = 1;
  onopen: ((ev: Event) => void) | null = null;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onclose: ((ev: CloseEvent) => void) | null = null;
  onerror: ((ev: Event) => void) | null = null;

  private ready = false;
  private lastRep = 0;
  private count = 0;
  private cueReps: number[] = [];

  private emit(msg: LiveServerMessage) {
    setTimeout(() => this.onmessage?.({ data: JSON.stringify(msg) } as MessageEvent), 0);
  }

  send(data: string) {
    const msg = JSON.parse(data) as LiveClientMessage;
    if (msg.type === "frame") {
      if (!msg.landmarks) {
        if (this.ready || this.count === 0) {
          this.ready = false;
          this.emit({ type: "status", state: "not_ready", code: "no_person", text: "Не бачу тебе в кадрі" });
        }
        return;
      }
      if (!this.ready) {
        this.ready = true;
        this.lastRep = msg.t_ms;
        this.emit({ type: "status", state: "ready", code: "ready", text: "Можна починати" });
        return;
      }
      if (msg.t_ms - this.lastRep >= 3000) {
        this.lastRep = msg.t_ms;
        this.count += 1;
        const bad = this.count % 2 === 0;
        if (bad) this.cueReps.push(this.count);
        this.emit({
          type: "rep",
          count: this.count,
          rep: { index: this.count, mistakes: bad ? [{ code: "forward_lean", value: 27, limit: 20, excess: 7 }] : [] },
        });
        if (bad) this.emit({ type: "cue", code: "forward_lean", text: "Підніми тулуб", audio: "forward_lean.mp3" });
      }
    } else if (msg.type === "stop") {
      this.emit({
        type: "summary",
        rep_count: this.count,
        mistakes: this.cueReps.length
          ? [{ code: "forward_lean", name: "Нахил тулуба вперед", share: this.cueReps.length / this.count, reps: this.cueReps }]
          : [],
      });
      setTimeout(() => this.close(), 10);
    }
  }

  close() {
    if (this.readyState === 3) return;
    this.readyState = 3;
    this.onclose?.({} as CloseEvent);
  }
}
