// Живий режим: камера → MediaPipe у браузері → 33 точки у /ws/live → повторення, статус і підказки.
// Паралельно MediaRecorder пише підхід; на «Стоп» відео йде на звичайний аналіз (source=live).

import type { PoseLandmarker } from "@mediapipe/tasks-vision";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import {
  USE_MOCKS,
  createAnalysis,
  liveSocketUrl,
  type Exercise,
  type LiveServerMessage,
  type LiveSummaryMessage,
} from "../../api";
import CameraTip from "../../components/CameraTip";
import ExercisePicker, { parseExercise } from "../../components/ExercisePicker";
import { openCamera, stopStream, type Facing } from "./camera";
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

export default function LivePage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [exercise, setExercise] = useState<Exercise>(parseExercise(params.get("exercise")));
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
    playerRef.current.clear();
    void wakeLockRef.current.disable();
  }, []);

  useEffect(() => {
    playerRef.current.enabled = soundOn;
    if (!soundOn) playerRef.current.clear();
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

  async function start() {
    unlockAudio(); // iOS: звук лише після дотику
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
      const video = videoRef.current!;
      video.srcObject = stream;
      await video.play();
      if (!video.videoWidth) await new Promise((r) => video.addEventListener("loadedmetadata", r, { once: true }));
      canvasRef.current!.width = video.videoWidth;
      canvasRef.current!.height = video.videoHeight;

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
    setPhase("uploading");
    try {
      const { id } = await createAnalysis(blob, `live${ext}`, exercise, "live", setUploadProgress);
      navigate(`/analyses/${id}`);
    } catch (e) {
      setError(`Не вдалося відправити запис: ${(e as Error).message}`);
      setPhase("setup");
    }
  }

  const active = phase === "loading" || phase === "running" || phase === "finishing";
  const mirrored = facing === "user";

  return (
    <section className="stack live-page">
      {!active && phase !== "uploading" && (
        <>
          <h1>Живий підхід</h1>
          <ExercisePicker value={exercise} onChange={setExercise} />
          <CameraTip exercise={exercise} />
          <div className="choice-group" role="group" aria-label="Камера">
            <button type="button" className="choice" aria-pressed={facing === "environment"} onClick={() => setFacing("environment")}>
              Задня камера
            </button>
            <button type="button" className="choice" aria-pressed={facing === "user"} onClick={() => setFacing("user")}>
              Фронтальна
            </button>
          </div>
          {summary && (
            <div className="card">
              <h2>Підсумок: {summary.rep_count} повт.</h2>
              <ul>
                {summary.mistakes.map((m) => (
                  <li key={m.code}>
                    {m.name}: повторення {m.reps.join(", ")}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <button type="button" onClick={start}>
            Почати
          </button>
          {configuredModel() === "lite" && <p className="muted">Модель пози: lite (швидша, менш точна).</p>}
        </>
      )}

      <div className={`live-stage${active ? "" : " hidden"}${mirrored ? " mirrored" : ""}`}>
        <video ref={videoRef} className="live-video" playsInline muted />
        <canvas ref={canvasRef} className="live-canvas" />
        <div className="live-overlay">
          <div className={`live-status ${ready ? "ok" : "wait"}`} aria-live="polite">
            {phase === "loading" ? "Готуємо камеру і модель…" : statusText}
          </div>
          <div className="live-count" aria-label="Повторень">
            {count}
          </div>
          {cueText && (
            <div className="live-cue" role="status">
              {cueText}
            </div>
          )}
        </div>
      </div>

      {active && (
        <div className="live-controls">
          <button type="button" className="secondary" onClick={() => setSoundOn((s) => !s)}>
            {soundOn ? "Без звуку" : "Звук"}
          </button>
          <button type="button" onClick={stop} disabled={phase !== "running"}>
            {phase === "finishing" ? "Завершуємо…" : "Стоп"}
          </button>
        </div>
      )}

      {phase === "uploading" && (
        <div className="stack status-page" aria-live="polite">
          <h1>Відправляємо запис…</h1>
          <div className="progress" role="progressbar" aria-valuenow={Math.round(uploadProgress * 100)}>
            <div style={{ width: `${uploadProgress * 100}%` }} />
          </div>
          {summary && <p className="muted">Повторень за підрахунком наживо: {summary.rep_count}</p>}
        </div>
      )}
    </section>
  );
}
