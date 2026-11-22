import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { ALLOWED_EXTENSIONS, createAnalysis, validateVideoFile, type Exercise } from "../api";
import CameraTip from "../components/CameraTip";
import ExercisePicker, { parseExercise } from "../components/ExercisePicker";

export default function UploadPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [exercise, setExercise] = useState<Exercise>(parseExercise(params.get("exercise")));
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);

  function pick(f: File | null) {
    setFile(f);
    setError(f ? validateVideoFile(f) : null);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    const invalid = validateVideoFile(file);
    if (invalid) {
      setError(invalid);
      return;
    }
    setError(null);
    setProgress(0);
    try {
      const { id } = await createAnalysis(file, file.name, exercise, "upload", setProgress);
      navigate(`/analyses/${id}`);
    } catch (err) {
      setError((err as Error).message);
      setProgress(null);
    }
  }

  const uploading = progress !== null;

  return (
    <form className="stack" onSubmit={submit}>
      <h1>Завантажити відео</h1>
      <ExercisePicker value={exercise} onChange={setExercise} />
      <CameraTip exercise={exercise} />

      <label className="card stack">
        <span>Відео підходу ({ALLOWED_EXTENSIONS.join(", ")}, до 100 МБ і 2 хв)</span>
        <input
          type="file"
          accept={`video/*,${ALLOWED_EXTENSIONS.join(",")}`}
          disabled={uploading}
          onChange={(e) => pick(e.target.files?.[0] ?? null)}
        />
      </label>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {uploading && (
        <div className="stack" aria-live="polite">
          <div
            className="progress"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(progress * 100)}
          >
            <div style={{ width: `${progress * 100}%` }} />
          </div>
          <span className="muted">
            {progress < 1 ? `Відправка… ${Math.round(progress * 100)}%` : "Відео на сервері, запускаємо аналіз…"}
          </span>
        </div>
      )}

      <button type="submit" disabled={!file || !!error || uploading}>
        Аналізувати
      </button>
    </form>
  );
}
