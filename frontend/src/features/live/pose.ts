// MediaPipe Tasks Vision у браузері: PoseLandmarker у режимі VIDEO, одна людина.
// Модель за замовчуванням — full (на ній налаштовані пороги); VITE_POSE_MODEL=lite — швидша на слабких телефонах.

import { FilesetResolver, PoseLandmarker } from "@mediapipe/tasks-vision";

import type { Landmark } from "../../api";

const TASKS_VISION_VERSION = "1.2.3";
export const WASM_URL = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${TASKS_VISION_VERSION}/wasm`;

export type PoseModel = "full" | "lite";

export function modelUrl(model: PoseModel): string {
  return `https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_${model}/float16/latest/pose_landmarker_${model}.task`;
}

export function configuredModel(): PoseModel {
  return import.meta.env.VITE_POSE_MODEL === "lite" ? "lite" : "full";
}

export async function createPoseLandmarker(model: PoseModel = configuredModel()): Promise<PoseLandmarker> {
  const fileset = await FilesetResolver.forVisionTasks(WASM_URL);
  const options = (delegate: "GPU" | "CPU") => ({
    baseOptions: { modelAssetPath: modelUrl(model), delegate },
    runningMode: "VIDEO" as const,
    numPoses: 1,
  });
  try {
    return await PoseLandmarker.createFromOptions(fileset, options("GPU"));
  } catch {
    // Немає WebGL / GPU-делегата — на CPU повільніше, але працює
    return PoseLandmarker.createFromOptions(fileset, options("CPU"));
  }
}

interface NormalizedLandmarkLike {
  x: number;
  y: number;
  z: number;
  visibility?: number;
}

/** Результат MediaPipe → 33 точки [x, y, z, visibility] для WebSocket. */
export function toLandmarks(pose: NormalizedLandmarkLike[] | undefined): Landmark[] | null {
  if (!pose || pose.length !== 33) return null;
  return pose.map((p) => [p.x, p.y, p.z, p.visibility ?? 0]);
}
