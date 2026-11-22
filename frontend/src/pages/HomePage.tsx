import { useState } from "react";
import { Link } from "react-router-dom";

import type { Exercise } from "../api";
import CameraTip from "../components/CameraTip";
import ExercisePicker from "../components/ExercisePicker";

export default function HomePage() {
  const [exercise, setExercise] = useState<Exercise>("pushups");

  return (
    <section className="stack">
      <h1>Перевір техніку вправи</h1>
      <p className="muted">
        Застосунок порахує повторення й покаже помилки — з відео або наживо з камери телефона.
      </p>

      <ExercisePicker value={exercise} onChange={setExercise} />

      <div className="stack">
        <Link className="button" to={`/upload?exercise=${exercise}`}>
          Завантажити відео
        </Link>
        <Link className="button secondary" to={`/live?exercise=${exercise}`}>
          Живий підхід
        </Link>
      </div>

      <CameraTip exercise={exercise} />
    </section>
  );
}
