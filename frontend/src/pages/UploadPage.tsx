// Завантаження відео підходу: вибір файлу → перевірка → відправка з прогресом → сторінка статусу.

import { FileX, Play, Upload, X } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import {
  ALLOWED_EXTENSIONS,
  EXERCISE_NAMES,
  MAX_UPLOAD_MB,
  createAnalysis,
  validateVideoDuration,
  validateVideoFile,
} from "../api";
import CameraTip from "../components/CameraTip";
import { Alert, Button, IconButton, Progress } from "../components/ui";
import { ScreenHeader } from "../components/ui/layout";
import { parseExercise } from "../lib/exercise";
import { splitMessage } from "../lib/format";

function formatSize(bytes: number): string {
  return `${(bytes / 1024 / 1024).toFixed(1)} МБ`;
}

function formatDuration(seconds: number): string {
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** Адреса файлу для превʼю; звільняється, коли файл змінюється. */
function useObjectUrl(file: File | null): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!file || typeof URL.createObjectURL !== "function") {
      setUrl(null);
      return;
    }
    const u = URL.createObjectURL(file);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  return url;
}

export default function UploadPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const exercise = parseExercise(params.get("exercise"));
  const [file, setFile] = useState<File | null>(null);
  const [duration, setDuration] = useState<number | null>(null);
  // Файл не підходить (формат, розмір, тривалість) — відправляти нічого
  const [fileError, setFileError] = useState<string | null>(null);
  // Відправка не вдалася (мережа, сервер) — той самий файл можна відправити ще раз
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const preview = useObjectUrl(fileError ? null : file);
  const error = fileError ?? submitError;

  function pick(f: File | null) {
    setFile(f);
    setDuration(null);
    setSubmitError(null);
    setFileError(f ? validateVideoFile(f) : null);
  }

  function onDuration(seconds: number) {
    setDuration(seconds);
    setFileError(validateVideoDuration(seconds));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file || fileError) return;
    setSubmitError(null);
    setProgress(0);
    try {
      const { id } = await createAnalysis(file, file.name, exercise, "upload", setProgress);
      navigate(`/analyses/${id}`);
    } catch (err) {
      setSubmitError((err as Error).message);
      setProgress(null);
    }
  }

  const uploading = progress !== null;
  const formats = ALLOWED_EXTENSIONS.map((x) => x.slice(1).toUpperCase());
  const [errorTitle, errorText] = error ? splitMessage(error) : ["", undefined];

  return (
    <form className="stack upload" onSubmit={submit}>
      <ScreenHeader back={`/exercise/${exercise}`} eyebrow={EXERCISE_NAMES[exercise]} title="Завантажити відео" />

      {!file && (
        <label className="dropzone">
          <Upload aria-hidden />
          <strong>Обери відео з галереї</strong>
          <span className="muted">
            {formats.slice(0, -1).join(", ")} або {formats.at(-1)} · до {MAX_UPLOAD_MB} МБ і 2 хв
          </span>
          <input
            className="visually-hidden"
            type="file"
            accept={`video/*,${ALLOWED_EXTENSIONS.join(",")}`}
            disabled={uploading}
            onChange={(e) => pick(e.target.files?.[0] ?? null)}
          />
        </label>
      )}

      {file && (
        <div className={fileError ? "file-card invalid" : "file-card"}>
          <div className="file-thumb" aria-hidden>
            {preview && (
              <video
                src={preview}
                muted
                playsInline
                preload="metadata"
                onLoadedMetadata={(e) => onDuration(e.currentTarget.duration)}
              />
            )}
            {fileError ? <FileX /> : <Play />}
          </div>
          <div className="file-copy">
            <strong>{file.name}</strong>
            <span className="mono">
              {formatSize(file.size)}
              {duration && Number.isFinite(duration) ? ` · ${formatDuration(duration)}` : ""}
            </span>
          </div>
          {!uploading && <IconButton icon={X} label="Прибрати файл" small onClick={() => pick(null)} />}
        </div>
      )}

      {error && (
        <Alert tone="error" title={errorTitle} role="alert">
          {errorText}
        </Alert>
      )}

      {uploading && (
        <div className="upload-progress" aria-live="polite">
          <Progress value={progress} label="Відправка відео" />
          <div className="upload-progress-meta">
            {progress < 1 ? (
              <span className="muted">Відправка… {Math.round(progress * 100)}%</span>
            ) : (
              <span className="accent-text">Відео на сервері, запускаємо аналіз…</span>
            )}
            {file && (
              <span className="mono muted">
                {progress < 1 ? `${((file.size * progress) / 1024 / 1024).toFixed(1)} / ` : ""}
                {formatSize(file.size)}
              </span>
            )}
          </div>
        </div>
      )}

      <CameraTip exercise={exercise} />

      <div className="page-bottom">
        <Button type="submit" kind="primary" size="lg" block disabled={!file || !!fileError || uploading}>
          Аналізувати
        </Button>
      </div>
    </form>
  );
}
