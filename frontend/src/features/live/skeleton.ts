// Скелет на <canvas> — той самий набір ліній і поріг видимості, що й core/drawing.py.

import type { Landmark } from "../../api";

export const MIN_VISIBILITY = 0.5;

export const POSE_CONNECTIONS: [number, number][] = [
  // Тулуб
  [11, 12], [11, 23], [12, 24], [23, 24],
  // Ліва рука
  [11, 13], [13, 15],
  // Права рука
  [12, 14], [14, 16],
  // Ліва нога
  [23, 25], [25, 27], [27, 31],
  // Права нога
  [24, 26], [26, 28], [28, 32],
];

const BODY_POINTS = [...new Set(POSE_CONNECTIONS.flat())];

/** Відрізки, обидва кінці яких достатньо видно, у пікселях. */
export function visibleSegments(points: Landmark[], width: number, height: number) {
  return POSE_CONNECTIONS.filter(([a, b]) => points[a][3] >= MIN_VISIBILITY && points[b][3] >= MIN_VISIBILITY).map(
    ([a, b]) => [points[a][0] * width, points[a][1] * height, points[b][0] * width, points[b][1] * height] as const,
  );
}

export function drawSkeleton(ctx: CanvasRenderingContext2D, points: Landmark[] | null) {
  const { width, height } = ctx.canvas;
  ctx.clearRect(0, 0, width, height);
  if (!points) return;

  const scale = Math.max(width, height) / 720;
  ctx.lineWidth = 4 * scale;
  ctx.strokeStyle = "#22d3ee";
  ctx.lineCap = "round";
  for (const [x1, y1, x2, y2] of visibleSegments(points, width, height)) {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
  }

  ctx.fillStyle = "#4ade80";
  for (const i of BODY_POINTS) {
    const [x, y, , v] = points[i];
    if (v < MIN_VISIBILITY) continue;
    ctx.beginPath();
    ctx.arc(x * width, y * height, 6 * scale, 0, Math.PI * 2);
    ctx.fill();
  }
}
