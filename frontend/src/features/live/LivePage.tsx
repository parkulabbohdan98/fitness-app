// Живий режим: камера → MediaPipe у браузері → 33 точки у /ws/live → повторення, статус і підказки.
// Паралельно MediaRecorder пише підхід; на «Стоп» відео йде на звичайний аналіз (source=live).

import type { PoseLandmarker } from "@mediapipe/tasks-vision";
import { useCallback, useEffect, useRef, useState, type CSSProperties } from "react";
import { FlipHorizontal2, Upload, Volume2, VolumeX } from "lucide-react";
import { useNavigate, useSearchParams } from "react-router-dom";

import {
  EXERCISE_NAMES,
  USE_MOCKS,
  createAnalysis,
  liveSocketUrl,
  type Exercise,
  type LiveServerMessage,
  type LiveSummaryMessage,
} from "../../api";
import CameraTip from "../../components/CameraTip";
import {
  Alert,
  Button,
  IconButton,
  IconCircle,
  Progress,
  Segmented,
  Spinner,
  StatusPill,
  Tag,
} from "../../components/ui";
import { ScreenHeader } from "../../components/ui/layout";
import { parseExercise } from "../../lib/exercise";
import { plural, splitMessage } from "../../lib/format";
import { frameSizeChanged, openCamera, shouldMirror, stopStream, type Facing } from "./camera";
import { CuePlayer, unlockAudio } from "./cuePlayer";
import { LiveSession } from "./liveSession";
import { MockLiveSocket } from "./mockSocket";
import { configuredModel, createPoseLandmarker, toLandmarks } from "./pose";
import { SetRecorder } from "./recorder";
import { drawSkeleton } from "./skeleton";
import { FrameThrottle } from "./throttle";
import { ScreenWakeLock } from "./wakeLock";

const MAX_SEND_FPS = 15;

type Phase = "setup" | "loading" | "running" | "finishing" | "uploading";

/** Запис підходу, який ще не дійшов до сервера (обірвалась мережа) — щоб відправити ще раз. */
interface PendingUpload {
  blob: Blob;
  ext: string;
}

const ROTATED_ERROR = "Телефон повернули під час підходу — почни заново й не повертай його до «Стоп»";

/** «зараховано з 8 спроб» — наживо рахуються лише чисті повторення, а в розборі всі. */
function attemptsCaption(summary: Pick<LiveSummaryMessage, "rep_count" | "attempts">): string | null {
  if (summary.attempts == null) return null;
  return `зараховано з ${summary.attempts} ${plural(summary.attempts, "спроби", "спроб", "спроб")}`;
}

export default function LivePage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const exercise: Exercise = parseExercise(params.get("exercise"));
  const [facing, setFacing] = useState<Facing>("environment");
  const [phase, setPhase] = useState<Phase>("setup");
  const [error, setError] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [statusText, setStatusText] = useState("Стань у кадр");
  const [cueText, setCueText] = useState<string | null>(null);
  const [count, setCount] = useState(0);
  const [summary, setSummary] = useState<LiveSummaryMessage | null>(null);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [soundOn, setSoundOn] = useState(true);
  // Дзеркало лише для прев'ю (CSS); запис і точки для сервера — як є, без відзеркалення
  const [mirrored, setMirrored] = useState(false);
  const [canRetryUpload, setCanRetryUpload] = useState(false);
  // Пропорції кадру камери (ширина / висота) — рамка відео й скелета на екрані
  const [frameAspect, setFrameAspect] = useState(3 / 4);
  const pendingUploadRef = useRef<PendingUpload | null>(null);

  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const landmarkerRef = useRef<PoseLandmarker | null>(null);
  const sessionRef = useRef<LiveSession | null>(null);
  const recorderRef = useRef<SetRecorder | null>(null);
  const rafRef = useRef<number>(0);
  const playerRef = useRef(new CuePlayer());
  const wakeLockRef = useRef(new ScreenWakeLock());
  const cueTimerRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  const onMessage = useCallback((msg: LiveServerMessage) => {
    switch (msg.type) {
      case "status":
        setReady(msg.state === "ready");
        setStatusText(msg.text);
        playerRef.current.push({ text: msg.text, audio: msg.audio });
        break;
      case "rep":
        setCount(msg.count);
        break;
      case "cue":
        setCueText(msg.text);
        clearTimeout(cueTimerRef.current);
        cueTimerRef.current = setTimeout(() => setCueText(null), 3500);
        playerRef.current.push({ text: msg.text, audio: msg.audio });
        break;
      case "summary":
        setSummary(msg);
        break;
      case "error":
        console.warn("[live]", msg.text);
        break;
    }
  }, []);

  const teardown = useCallback(() => {
    cancelAnimationFrame(rafRef.current);
    sessionRef.current?.close();
    sessionRef.current = null;
    stopStream(streamRef.current);
    streamRef.current = null;
    playerRef.current.reset();
    void wakeLockRef.current.disable();
  }, []);

  useEffect(() => {
    playerRef.current.enabled = soundOn;
    if (!soundOn) playerRef.current.reset();
  }, [soundOn]);

  // Закрили сторінку посеред підходу — звільнити камеру й з'єднання
  useEffect(() => () => {
    teardown();
    landmarkerRef.current?.close();
  }, [teardown]);

  function loop(t0: number, throttle: FrameThrottle) {
    let lastVideoTime = -1;
    const tick = () => {
      const video = videoRef.current;
      const canvas = canvasRef.current;
      const landmarker = landmarkerRef.current;
      if (video && canvas && landmarker && video.readyState >= 2 && video.currentTime !== lastVideoTime) {
        // Сервер рахує кути в пікселях кадру розміру зі start — після повороту вони вже хибні
        if (frameSizeChanged({ width: canvas.width, height: canvas.height }, video)) {
          abortSet(ROTATED_ERROR);
          return;
        }
        lastVideoTime = video.currentTime;
        const now = performance.now();
        const result = landmarker.detectForVideo(video, now);
        const points = toLandmarks(result.landmarks[0]);
        const ctx = canvas.getContext("2d");
        if (ctx) drawSkeleton(ctx, points);
        if (throttle.shouldSend(now)) sessionRef.current?.sendFrame(now - t0, points);
      }
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  }

  /** Перервати підхід без розбору: запис і підрахунок уже не мають сенсу. */
  function abortSet(message: string) {
    cancelAnimationFrame(rafRef.current);
    const session = sessionRef.current;
    sessionRef.current = null; // закриття сокета — очікуване, не «з'єднання розірвано»
    session?.close();
    void recorderRef.current?.stop();
    recorderRef.current = null;
    teardown();
    setError(message);
    setPhase("setup");
  }

  async function start() {
    playerRef.current.reset(); // підказка, що зависла в минулому підході, не глушить цей
    unlockAudio(); // iOS: звук лише після дотику
    pendingUploadRef.current = null;
    setCanRetryUpload(false);
    setError(null);
    setSummary(null);
    setCount(0);
    setReady(false);
    setCueText(null);
    setStatusText("Стань у кадр");
    setPhase("loading");
    try {
      const stream = await openCamera(facing);
      streamRef.current = stream;
      setMirrored(shouldMirror(stream));
      const video = videoRef.current!;
      video.srcObject = stream;
      await video.play();
      if (!video.videoWidth) await new Promise((r) => video.addEventListener("loadedmetadata", r, { once: true }));
      canvasRef.current!.width = video.videoWidth;
      canvasRef.current!.height = video.videoHeight;
      setFrameAspect(video.videoWidth / video.videoHeight);

      landmarkerRef.current ??= await createPoseLandmarker();

      const session = USE_MOCKS
        ? new LiveSession(new MockLiveSocket(), onMessage)
        : await LiveSession.open(liveSocketUrl(), onMessage, () => {
            if (sessionRef.current) setError("З'єднання з сервером розірвано");
          });
      sessionRef.current = session;
      session.start(exercise, video.videoWidth, video.videoHeight);

      if (SetRecorder.supported()) {
        recorderRef.current = new SetRecorder(stream);
        recorderRef.current.start();
      }
      await wakeLockRef.current.enable();
      setPhase("running");
      loop(performance.now(), new FrameThrottle(MAX_SEND_FPS));
    } catch (e) {
      teardown();
      setError((e as Error).message || "Не вдалося запустити живий режим");
      setPhase("setup");
    }
  }

  async function stop() {
    setPhase("finishing");
    cancelAnimationFrame(rafRef.current);
    const session = sessionRef.current;
    sessionRef.current = null; // закриття сокета далі — очікуване, не помилка
    const finalSummary = (await session?.stop()) ?? null;
    if (finalSummary) setSummary(finalSummary);
    const blob = await recorderRef.current?.stop();
    const ext = recorderRef.current?.ext ?? ".webm";
    recorderRef.current = null;
    teardown();

    if (!blob || blob.size === 0) {
      setError("Запис підходу недоступний у цьому браузері — показуємо лише підсумок");
      setPhase("setup");
      return;
    }
    pendingUploadRef.current = { blob, ext };
    await upload();
  }

  /** Відправити запис на розбір. Не вийшло (мережа) — запис лишається, можна відправити ще раз. */
  async function upload() {
    const pending = pendingUploadRef.current;
    if (!pending) return;
    setError(null);
    setCanRetryUpload(false);
    setUploadProgress(0);
    setPhase("uploading");
    try {
      const { id } = await createAnalysis(pending.blob, `live${pending.ext}`, exercise, "live", setUploadProgress);
      pendingUploadRef.current = null;
      navigate(`/analyses/${id}`);
    } catch (e) {
      setError(`Не вдалося відправити запис: ${(e as Error).message}. Запис збережено — перевір інтернет і відправ ще раз`);
      setCanRetryUpload(true);
      setPhase("setup");
    }
  }

  const active = phase === "loading" || phase === "running" || phase === "finishing";
  const name = EXERCISE_NAMES[exercise];
  const [errorTitle, errorText] = error ? splitMessage(error) : ["", undefined];

  return (
    <section className={active ? "live-page active" : "live-page"}>
      {!active && phase !== "uploading" && (
        <div className="stack live-setup">
          <ScreenHeader back={`/exercise/${exercise}`} eyebrow={name} title="Живий підхід" />
          {error && (
            <Alert tone="error" title={errorTitle} role="alert">
              {errorText}
            </Alert>
          )}
          {summary && (
            <div className="card live-summary">
              <div className="live-summary-head">
                <div>
                  <span className="eyebrow muted">Підсумок</span>
                  <div className="big-number">
                    <strong>{summary.rep_count}</strong>
                    <span>повт.</span>
                  </div>
                  {attemptsCaption(summary) && <span className="muted small">{attemptsCaption(summary)}</span>}
                </div>
                {summary.mistakes.length > 0 ? (
                  <Tag tone="error">
                    {summary.mistakes.length} {plural(summary.mistakes.length, "помилка", "помилки", "помилок")}
                  </Tag>
                ) : (
                  <Tag tone="ok">Без помилок</Tag>
                )}
              </div>
              {summary.mistakes.length > 0 && (
                <ul className="live-summary-list">
                  {summary.mistakes.map((m) => (
                    <li key={m.code}>
                      <span className="live-summary-mark" aria-hidden>
                        !
                      </span>
                      <span>
                        <strong>{m.name}</strong>
                        <span className="muted">повторення {m.reps.join(", ")}</span>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
          <div className="stack-sm">
            <span className="field-label">Камера</span>
            <Segmented
              label="Камера"
              value={facing}
              onChange={setFacing}
              options={[
                { value: "environment", label: "Задня" },
                { value: "user", label: "Фронтальна" },
              ]}
            />
          </div>
          {!summary && <CameraTip exercise={exercise} />}
          <div className="page-bottom">
            {canRetryUpload && (
              <Button kind="primary" size="lg" block icon={Upload} onClick={() => void upload()}>
                Відправити запис ще раз
              </Button>
            )}
            <Button kind={canRetryUpload ? "secondary" : "primary"} size="lg" block onClick={start}>
              {summary || error ? "Почати знову" : "Почати"}
            </Button>
            {configuredModel() === "lite" && <p className="muted center">Модель пози: lite (швидша, менш точна).</p>}
          </div>
        </div>
      )}

      <div className={`live-stage${active ? "" : " hidden"}${mirrored ? " mirrored" : ""}`}>
        <div className="live-frame" style={{ "--frame-ar": frameAspect } as CSSProperties}>
          <video ref={videoRef} className="live-video" playsInline muted />
          <canvas ref={canvasRef} className="live-canvas" />
        </div>
        <div className="live-overlay">
          <div aria-live="polite">
            <StatusPill ready={phase !== "loading" && ready}>
              {phase === "loading" ? "Готуємо камеру і модель…" : statusText}
            </StatusPill>
          </div>
          <div className="live-counter">
            <div className="live-count" aria-label="Повторень">
              {count}
            </div>
            <span className="live-count-caption">Зараховано · {name}</span>
          </div>
          <div className="live-middle">
            {phase === "loading" && <Spinner size={80} />}
            {phase === "running" && !ready && (
              <div className="live-guide">
                <span>Усе тіло — від голови до стоп</span>
              </div>
            )}
          </div>
          {cueText && (
            <div className="cue live-cue" role="status">
              {cueText}
            </div>
          )}
          <div className="live-controls">
            <IconButton
              icon={FlipHorizontal2}
              label={mirrored ? "Вимкнути дзеркало" : "Віддзеркалити"}
              aria-pressed={mirrored}
              accent={mirrored}
              onClick={() => setMirrored((m) => !m)}
            />
            <Button kind="secondary" icon={soundOn ? VolumeX : Volume2} onClick={() => setSoundOn((s) => !s)}>
              {soundOn ? "Без звуку" : "Звук"}
            </Button>
            <Button kind="primary" onClick={stop} disabled={phase !== "running"}>
              {phase === "finishing" ? "Завершуємо…" : "Стоп"}
            </Button>
          </div>
        </div>
      </div>

      {phase === "uploading" && (
        <div className="page-center" aria-live="polite">
          <IconCircle icon={Upload} tone="accent" />
          <div className="stack-sm">
            <h1>Відправляємо запис…</h1>
            {summary && (
              <p className="muted">
                Наживо зараховано: {summary.rep_count}
                {summary.attempts != null && ` з ${summary.attempts}`}. У розборі — усі спроби.
              </p>
            )}
          </div>
          <div className="live-upload">
            <Progress value={uploadProgress} label="Відправка запису" />
            <span className="mono muted">{Math.round(uploadProgress * 100)}%</span>
          </div>
          <p className="faint small">Далі — повний розбір: кожне повторення, помилки на відео й графіки.</p>
        </div>
      )}
    </section>
  );
}
