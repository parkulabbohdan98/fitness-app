// Голосові підказки: черга без накладань.
// 1) записаний файл frontend/public/cues/<audio>; 2) якщо його немає — speechSynthesis uk-UA;
// 3) якщо й голосу немає — нічого не звучить (текст і так показано великим шрифтом).

export interface Cue {
  text: string;
  audio?: string;
}

export interface CueBackend {
  playFile(url: string): Promise<void>;
  speak(text: string): Promise<void>;
  canSpeak(): boolean;
}

/** Найбільше підказок у черзі — старі викидаємо, щоб голос не відставав від підходу. */
export const MAX_QUEUE = 2;

export class CuePlayer {
  private queue: Cue[] = [];
  private playing = false;
  enabled = true;

  constructor(private backend: CueBackend = browserBackend()) {}

  push(cue: Cue) {
    if (!this.enabled) return;
    this.queue.push(cue);
    if (this.queue.length > MAX_QUEUE) this.queue.splice(0, this.queue.length - MAX_QUEUE);
    void this.drain();
  }

  clear() {
    this.queue = [];
  }

  get busy() {
    return this.playing;
  }

  private async drain() {
    if (this.playing) return;
    this.playing = true;
    try {
      let cue: Cue | undefined;
      while ((cue = this.queue.shift())) {
        await this.playOne(cue);
      }
    } finally {
      this.playing = false;
    }
  }

  private async playOne(cue: Cue) {
    if (cue.audio) {
      try {
        await this.backend.playFile(`/cues/${cue.audio}`);
        return;
      } catch {
        /* файлу немає — пробуємо голос */
      }
    }
    if (this.backend.canSpeak()) {
      try {
        await this.backend.speak(cue.text);
      } catch {
        /* голос недоступний — лишається текст на екрані */
      }
    }
  }
}

function ukrainianVoice(): SpeechSynthesisVoice | undefined {
  return window.speechSynthesis?.getVoices().find((v) => v.lang.toLowerCase().startsWith("uk"));
}

const SILENT_WAV = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA=";

// Один елемент на всі підказки: Safari на iOS дозволяє звук лише елементу, який уже грав після дотику
// (unlockAudio у «Почати»); новий new Audio() на кожну підказку там мовчить.
let sharedAudio: HTMLAudioElement | null = null;

function cueAudio(): HTMLAudioElement | null {
  if (!sharedAudio && typeof Audio !== "undefined") sharedAudio = new Audio();
  return sharedAudio;
}

export function browserBackend(): CueBackend {
  return {
    playFile(url) {
      return new Promise((resolve, reject) => {
        const audio = cueAudio();
        if (!audio) return reject(new Error("audio"));
        audio.onended = () => resolve();
        audio.onerror = () => reject(new Error("audio"));
        audio.src = url;
        audio.play().catch(reject);
      });
    },
    canSpeak() {
      return typeof window !== "undefined" && "speechSynthesis" in window && !!ukrainianVoice();
    },
    speak(text) {
      return new Promise((resolve, reject) => {
        const u = new SpeechSynthesisUtterance(text);
        u.lang = "uk-UA";
        const voice = ukrainianVoice();
        if (voice) u.voice = voice;
        u.onend = () => resolve();
        u.onerror = () => reject(new Error("speech"));
        window.speechSynthesis.speak(u);
      });
    },
  };
}

/** iOS дозволяє звук лише після дотику: викликати в обробнику кнопки «Почати». */
export function unlockAudio() {
  try {
    const audio = cueAudio();
    if (audio) {
      audio.src = SILENT_WAV;
      void audio.play().catch(() => {});
    }
  } catch {
    /* немає Audio */
  }
  try {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.getVoices();
      window.speechSynthesis.speak(new SpeechSynthesisUtterance(""));
    }
  } catch {
    /* немає голосу */
  }
}
