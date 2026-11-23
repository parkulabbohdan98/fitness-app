// Головна: мотиваційна картка, вибір вправи (останній підхід), календар тренувань (GET /api/stats).

import { ArrowUpRight } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { EXERCISES, EXERCISE_NAMES, STATS_WEEKS, getStats, type Exercise, type Stats } from "../api";
import ActivityHeatmap from "../components/ActivityHeatmap";
import UserCard from "../components/UserCard";
import "../features/coach/coach.css";
import { Alert } from "../components/ui";
import { TopHeader } from "../components/ui/layout";
import { longDate, plural, relativeTime } from "../lib/format";

function ExerciseCard({ exercise, stats }: { exercise: Exercise; stats: Stats | null }) {
  const last = stats?.last[exercise] ?? null;
  return (
    <Link className="card exercise-card" to={`/exercise/${exercise}`}>
      <div className="exercise-card-top">
        <div className="big-number">
          <strong>{last?.rep_count ?? "—"}</strong>
          {last?.rep_count != null && <span>повт.</span>}
        </div>
        <ArrowUpRight aria-hidden />
      </div>
      <div>
        <h3>{EXERCISE_NAMES[exercise]}</h3>
        <p className="muted">{last ? relativeTime(last.created_at) : stats ? "Ще не було" : " "}</p>
      </div>
    </Link>
  );
}

export default function HomePage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const today = useMemo(() => new Date(), []);

  useEffect(() => {
    let cancelled = false;
    getStats()
      .then((s) => !cancelled && setStats(s))
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, []);

  const week = stats?.this_week;

  return (
    <div className="stack home">
      <TopHeader sub={longDate(today)} title="Тренування" />

      <UserCard />

      <section className="motivation" aria-label="Мотивація">
        {week && (
          <span className="motivation-pill">
            Тиждень {week.week} · {week.workouts} {plural(week.workouts, "тренування", "тренування", "тренувань")}
          </span>
        )}
        <span className="motivation-word" aria-hidden>
          СИЛА
        </span>
      </section>

      <section className="stack-sm" aria-labelledby="pick-exercise">
        <h2 id="pick-exercise" className="home-subtitle">
          Обери вправу
        </h2>
        <div className="exercise-cards">
          {EXERCISES.map((e) => (
            <ExerciseCard key={e} exercise={e} stats={stats} />
          ))}
        </div>
      </section>

      {error && (
        <Alert tone="warn" title="Статистика недоступна" role="alert">
          {error}
        </Alert>
      )}
      {stats && <ActivityHeatmap stats={stats} weeks={STATS_WEEKS} today={today} />}
    </div>
  );
}
