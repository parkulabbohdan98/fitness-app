// Запис підходу через MediaRecorder — після «Стоп» відео йде в POST /api/analyses (source=live).

const CANDIDATES: [string, string][] = [
  ["video/webm;codecs=vp9", ".webm"],
  ["video/webm;codecs=vp8", ".webm"],
  ["video/webm", ".webm"],
  ["video/mp4", ".mp4"], // Safari
];

export function pickRecorderFormat(
  isSupported: (type: string) => boolean = (t) =>
    typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported(t),
): { mimeType: string; ext: string } | null {
  for (const [mimeType, ext] of CANDIDATES) {
    if (isSupported(mimeType)) return { mimeType, ext };
  }
  return null;
}

export class SetRecorder {
  private recorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  readonly ext: string;
  private readonly mimeType: string;

  constructor(private stream: MediaStream) {
    const format = pickRecorderFormat();
    this.mimeType = format?.mimeType ?? "";
    this.ext = format?.ext ?? ".webm";
  }

  static supported() {
    return typeof MediaRecorder !== "undefined";
  }

  start() {
    this.chunks = [];
    this.recorder = new MediaRecorder(
      this.stream,
      this.mimeType ? { mimeType: this.mimeType, videoBitsPerSecond: 2_500_000 } : undefined,
    );
    this.recorder.ondataavailable = (e) => {
      if (e.data.size > 0) this.chunks.push(e.data);
    };
    this.recorder.start(1000);
  }

  stop(): Promise<Blob> {
    const rec = this.recorder;
    if (!rec || rec.state === "inactive") return Promise.resolve(new Blob(this.chunks));
    return new Promise((resolve) => {
      rec.onstop = () => resolve(new Blob(this.chunks, { type: rec.mimeType || this.mimeType }));
      rec.stop();
    });
  }
}
