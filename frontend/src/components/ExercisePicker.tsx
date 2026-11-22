import { EXERCISES, EXERCISE_NAMES, type Exercise } from "../api";

interface Props {
  value: Exercise;
  onChange: (e: Exercise) => void;
}

export default function ExercisePicker({ value, onChange }: Props) {
  return (
    <div className="choice-group" role="group" aria-label="Вправа">
      {EXERCISES.map((e) => (
        <button
          key={e}
          type="button"
          className="choice"
          aria-pressed={value === e}
          onClick={() => onChange(e)}
        >
          {EXERCISE_NAMES[e]}
        </button>
      ))}
    </div>
  );
}

/** Вправа з query-параметра ?exercise=…, за замовчуванням — віджимання. */
export function parseExercise(value: string | null): Exercise {
  return EXERCISES.includes(value as Exercise) ? (value as Exercise) : "pushups";
}
