/** Пропускає не більше maxFps подій на секунду (кадри у WebSocket ≤ 15/с за контрактом). */
export class FrameThrottle {
  private last = -Infinity;
  private readonly minGapMs: number;

  constructor(maxFps: number) {
    // Невеликий допуск, щоб 30-кадрове відео стабільно давало 15, а не 10 кадрів/с
    this.minGapMs = 1000 / maxFps - 2;
  }

  shouldSend(tMs: number): boolean {
    if (tMs - this.last < this.minGapMs) return false;
    this.last = tMs;
    return true;
  }

  reset() {
    this.last = -Infinity;
  }
}
