// Календар тренувань «як на GitHub» (головний екран, варіант A в docs/design-system.pen).

import { useMemo } from "react";

import type { Stats } from "../api";
import { buildCalendar, calendarRange, type Level } from "../lib/calendar";
import { plural } from "../lib/format";
import { Tag } from "./ui";

const LEVELS: Level[] = [0, 1, 2, 3, 4];

export default function ActivityHeatmap({ stats, weeks, today }: { stats: Stats; weeks: number; today: Date }) {
  const calendar = useMemo(() => buildCalendar(stats.days, weeks, today), [stats.days, weeks, today]);
  const total = stats.total_workouts;
  const streak = stats.streak_weeks;

  return (
    <section className="card heatmap" aria-label="Календар тренувань">
      <div className="heatmap-head">
        <div>
          <h2>
            {total} {plural(total, "тренування", "тренування", "тренувань")}
          </h2>
          <p className="muted">{calendarRange(calendar)}</p>
        </div>
        {streak > 0 && (
          <Tag tone="ok">
            Серія {streak} {plural(streak, "тиждень", "тижні", "тижнів")}
          </Tag>
        )}
      </div>
      <div className="heatmap-grid">
        {calendar.map((week) => (
          <div className="heatmap-week" key={week.days[0].date}>
            <span className="heatmap-month">{week.month}</span>
            {week.days.map((day) => (
              <span
                key={day.date}
                className={day.future ? "heatmap-day future" : `heatmap-day l${day.level}`}
                title={day.future ? undefined : `${day.date}: ${day.workouts} трен., ${day.reps} повт.`}
                data-level={day.future ? undefined : day.level}
              />
            ))}
          </div>
        ))}
      </div>
      <div className="heatmap-legend">
        <span className="muted">1 клітинка = 1 день</span>
        <span className="heatmap-scale" aria-hidden>
          Менше
          {LEVELS.map((l) => (
            <span key={l} className={`heatmap-day l${l}`} />
          ))}
          Більше
        </span>
      </div>
    </section>
  );
}
