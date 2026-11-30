// Графік ряду кута в часі (SVG, без бібліотек): смуги повторень, межа правила із зоною
// за нею, точки помилок і поточний момент відео. Клік по графіку перемотує відео.

import { useId, type MouseEvent } from "react";

import type { Direction, Rep } from "../../api";
import { segments, valueRange } from "./model";

const WIDTH = 400;
const HEIGHT = 180;
const PAD = { top: 18, right: 6, bottom: 20, left: 30 };
const PLOT_W = WIDTH - PAD.left - PAD.right;
const PLOT_H = HEIGHT - PAD.top - PAD.bottom;
const Y_TICKS = 4;

export interface ChartMarker {
  t: number;
  v: number;
  label: string;
}

export interface SeriesChartProps {
  title: string;
  /** Пояснення під заголовком */
  subtitle?: string;
  t: (number | null)[];
  values: (number | null)[];
  duration: number;
  reps: Rep[];
  /** Повторення, які підсвічуємо як помилкові (за індексом). */
  badReps?: Set<number>;
  limit?: number;
  direction?: Direction;
  markers?: ChartMarker[];
  currentTime?: number;
  onSeek?: (t: number) => void;
}

export default function SeriesChart({
  title,
  subtitle,
  t,
  values,
  duration,
  reps,
  badReps,
  limit,
  direction,
  markers = [],
  currentTime,
  onSeek,
}: SeriesChartProps) {
  const hatchId = `hatch${useId().replace(/:/g, "")}`;
  const span = duration > 0 ? duration : Math.max(t[t.length - 1] ?? 1, 1);
  const [lo, hi] = valueRange(values, limit === undefined ? [] : [limit]);
  const x = (time: number) => PAD.left + (Math.min(Math.max(time, 0), span) / span) * PLOT_W;
  const y = (v: number) => PAD.top + (1 - (v - lo) / (hi - lo)) * PLOT_H;

  const paths = segments(t, values).map((seg) =>
    seg.map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`).join(""),
  );
  const ticks = Array.from({ length: Y_TICKS + 1 }, (_, i) => lo + ((hi - lo) * i) / Y_TICKS);

  function handleClick(event: MouseEvent<SVGSVGElement>) {
    if (!onSeek) return;
    const box = event.currentTarget.getBoundingClientRect();
    if (box.width === 0) return;
    const px = ((event.clientX - box.left) / box.width) * WIDTH;
    const time = ((px - PAD.left) / PLOT_W) * span;
    onSeek(Math.min(Math.max(time, 0), span));
  }

  let zone: { y: number; h: number } | null = null;
  if (limit !== undefined && direction) {
    const yl = y(limit);
    zone = direction === "max" ? { y: PAD.top, h: yl - PAD.top } : { y: yl, h: PAD.top + PLOT_H - yl };
  }

  return (
    <figure className="review-chart">
      <figcaption>
        <strong>{title}</strong>
        {subtitle && <span>{subtitle}</span>}
      </figcaption>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={title}
        onClick={handleClick}
        className={onSeek ? "review-chart-svg seekable" : "review-chart-svg"}
      >
        <defs>
          <pattern id={hatchId} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line className="chart-hatch-line" x1="0" y1="0" x2="0" y2="6" />
          </pattern>
        </defs>
        {reps.map((rep) => (
          <g key={rep.index}>
            <rect
              className={badReps?.has(rep.index) ? "chart-rep bad" : "chart-rep"}
              x={x(rep.start_s)}
              y={PAD.top}
              width={Math.max(x(rep.end_s) - x(rep.start_s), 1)}
              height={PLOT_H}
            />
            <text className="chart-rep-label" x={(x(rep.start_s) + x(rep.end_s)) / 2} y={PAD.top - 5}>
              {rep.index}
            </text>
          </g>
        ))}
        {zone && zone.h > 0 && (
          <rect
            className="chart-zone"
            fill={`url(#${hatchId})`}
            x={PAD.left}
            y={zone.y}
            width={PLOT_W}
            height={zone.h}
          />
        )}
        {ticks.map((v) => (
          <g key={v}>
            <line className="chart-grid" x1={PAD.left} x2={PAD.left + PLOT_W} y1={y(v)} y2={y(v)} />
            <text className="chart-tick" x={PAD.left - 4} y={y(v) + 4}>
              {Math.round(v)}
            </text>
          </g>
        ))}
        {paths.map((d, i) => (
          <path key={i} className="chart-line" d={d} />
        ))}
        {limit !== undefined && (
          <line
            className="chart-limit"
            data-testid="chart-limit"
            x1={PAD.left}
            x2={PAD.left + PLOT_W}
            y1={y(limit)}
            y2={y(limit)}
          />
        )}
        {markers.map((m) => (
          <circle key={`${m.t}-${m.label}`} className="chart-marker" cx={x(m.t)} cy={y(m.v)} r={5}>
            <title>{m.label}</title>
          </circle>
        ))}
        {currentTime !== undefined && (
          <line
            className="chart-now"
            x1={x(currentTime)}
            x2={x(currentTime)}
            y1={PAD.top}
            y2={PAD.top + PLOT_H}
          />
        )}
        <text className="chart-tick start" x={PAD.left} y={HEIGHT - 6}>
          0 с
        </text>
        <text className="chart-tick end" x={PAD.left + PLOT_W} y={HEIGHT - 6}>
          {span.toFixed(1)} с
        </text>
      </svg>
    </figure>
  );
}
