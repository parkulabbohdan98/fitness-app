// Типи даних за docs/team/contract.md. Змінюються лише разом із контрактом.

export type Exercise = "pushups" | "squats";
export const EXERCISES: Exercise[] = ["pushups", "squats"];
export const EXERCISE_NAMES: Record<Exercise, string> = {
  pushups: "Віджимання",
  squats: "Присідання",
};

export type Source = "upload" | "live";
export type Status = "processing" | "done" | "failed";
export type Direction = "max" | "min";

// §2 AnalysisResult
export interface Rule {
  code: string;
  name: string;
  metric: string;
  series: string;
  direction: Direction;
  limit: number;
  unit: string;
  tip: string;
  cue: string;
}

export interface RepMistake {
  code: string;
  value: number;
  limit: number;
  excess: number;
  worst_s: number;
}

export interface Rep {
  index: number;
  start_s: number;
  bottom_s: number;
  end_s: number;
  metrics: Record<string, number | null>;
  mistakes: RepMistake[];
}

export interface VideoMistake {
  code: string;
  name: string;
  tip: string;
  share: number;
  reps: number[];
  max_excess: number;
  mean_excess: number;
}

export interface AnalysisResult {
  exercise: Exercise;
  source: Source;
  side: "left" | "right" | string;
  fps: number;
  duration_s: number;
  usable: boolean;
  warnings: string[];
  rep_angle: "elbow" | "knee";
  rep_count: number;
  rules: Rule[];
  reps: Rep[];
  mistakes: VideoMistake[];
  /** `t` — спільна вісь часу, решта — ряди кутів; null там, де людини не видно */
  series: Record<string, (number | null)[]>;
  /** null — відео з лініями тіла зробити не вдалося (причина — у warnings); тоді показуємо оригінал */
  rendered_video: string | null;
}

// §3 REST
export interface CreatedAnalysis {
  id: string;
  status: "processing";
}

export interface AnalysisRecord {
  id: string;
  status: Status;
  exercise: Exercise;
  source: Source;
  created_at: string;
  error: string | null;
  result: AnalysisResult | null;
}

export interface HistoryItem {
  id: string;
  exercise: Exercise;
  source: Source;
  created_at: string;
  status: Status;
  rep_count: number | null;
  mistakes: string[];
}

export type VideoKind = "rendered" | "original";

// §3 GET /api/stats
export interface DayStat {
  /** YYYY-MM-DD у часовому поясі користувача */
  date: string;
  workouts: number;
  reps: number;
}

export interface LastSet {
  id: string;
  created_at: string;
  rep_count: number | null;
  mistakes: string[];
}

export interface Stats {
  days: DayStat[];
  total_workouts: number;
  streak_weeks: number;
  this_week: { week: number; workouts: number };
  last: Record<Exercise, LastSet | null>;
}

// §4 WebSocket /ws/live
export type Landmark = [number, number, number, number];

export type LiveClientMessage =
  | { type: "start"; exercise: Exercise; width: number; height: number }
  | { type: "frame"; t_ms: number; landmarks: Landmark[] | null }
  | { type: "stop" };

export type StatusCode =
  | "ready"
  | "no_person"
  | "not_full_body"
  | "not_side_view"
  | "not_in_plank"
  | string;

export interface LiveStatusMessage {
  type: "status";
  state: "ready" | "not_ready";
  code: StatusCode;
  text: string;
  audio?: string;
}

export interface LiveRepMessage {
  type: "rep";
  count: number;
  rep: { index: number; mistakes: Omit<RepMistake, "worst_s">[] };
}

export interface LiveCueMessage {
  type: "cue";
  code: string;
  text: string;
  audio?: string;
}

export interface LiveSummaryMessage {
  type: "summary";
  /** Зараховані повторення (чисті); `attempts` — усі спроби, включно з незарахованими. */
  rep_count: number;
  attempts?: number;
  mistakes: { code: string; name: string; share: number; reps: number[] }[];
}

export interface LiveErrorMessage {
  type: "error";
  text: string;
}

export type LiveServerMessage =
  | LiveStatusMessage
  | LiveRepMessage
  | LiveCueMessage
  | LiveSummaryMessage
  | LiveErrorMessage;
