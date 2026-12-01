# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Fitness app that runs MediaPipe pose detection on exercise videos (push-ups, squats), computes joint angles, counts reps and flags technique mistakes. Both exercises have reps + mistake rules; on top of that there is a web app (`backend/` FastAPI, `frontend/` React) with video upload, live mode and a review screen.

Code comments, docstrings and user-facing error messages are written in Ukrainian — keep that convention.

## Setup and running

```bash
python3 -m venv mp_env && source mp_env/bin/activate
pip install -r requirements.txt -r backend/requirements.txt
python -m tools.pose_detection [video]              # one video in a window; Esc closes, 's' toggles raw/smoothed skeleton
python -m tools.extract_landmarks data/raw/pushups  # whole folder → CSV, no window (--skeleton also saves video)
python -m tools.pushup_report                       # all push-up CSVs → docs/research/pushups_metrics.md
python -m tools.evaluate pushups                    # rules vs data/labels/<exercise>.csv → docs/research/<exercise>_evaluation.md (also: squats)
python -m tools.quality_report --timing 2           # 3.4: 20% test split by person, metrics from 1.4, failures, timing → docs/research/quality_evaluation.md
python -m tools.plot_smoothing [video]              # writes docs/research/smoothing_before_after.png
python -m tools.plot_reps squats                    # rep angle + phases for every CSV → docs/research/<exercise>_reps.png
python -m tools.label_reps squats --by NAME         # manual rep counting → data/labels/<exercise>.csv; guide: docs/research/squats_labeling.md
python -m tools.live_camera squats                  # live mode with the webcam: skeleton, rep count, voice cues (Esc ends)
python -m tools.compare_live                        # live analyzer vs offline analysis on all dataset CSVs
python -m tools.generate_cues                       # cue texts → frontend/public/cues/*.mp3 (needs `pip install edge-tts`, dev only)
python -m pytest                                    # core + backend tests (synthetic data, no model/video needed)
uvicorn backend.app.main:app --reload               # web API on :8000 (see README for DB / env vars)
cd frontend && npm run dev                          # web UI on :5173 (VITE_USE_MOCKS=1 — without backend)
```

## Layout

```
core/              analysis package: pose, smoothing, angles, reps, exercises/ (rules), analysis, live, rendering
backend/           FastAPI web API: app/ (routes, worker, analysis_adapter), migrations/ (Alembic), tests/
frontend/          React + Vite: src/api (contract types/client), pages/, features/live, features/review
tools/             all CLI scripts (dataset extraction, evaluation, plots, labeling, webcam demo): python -m tools.<name>
tests/             core + tools tests
data/              raw/ and processed/ (git-ignored), labels/ (manual labels), exclude.txt (videos to skip)
models/            MediaPipe model (git-ignored)
docs/              team/ (work plan, contract, task briefs); research/ (rules, evaluations, plots);
                   design-system.html + design-system.pen (Pencil mockups of every screen; images/ next to it)
deploy/            Caddyfile, container entrypoint; Dockerfile and docker-compose.yml are in the root
```

Not in git (see `.gitignore`), must be present locally:
- `models/pose_landmarker_full.task` — MediaPipe Pose Landmarker model, downloaded separately.
- `data/raw/<exercise>/*.mp4` — video dataset (delivered as `data.zip`; unpack in the repo root). Outputs go to `data/processed/<exercise>/`.

## Dataset (`data/raw/`)

Mixed sources; `raw/` is kept as delivered (don't rename or delete files there).
- `pushups/` (67): 50 × `Copy of push up N.mp4`, 11 × `<uuid>.mp4`, 6 × UCF101 `v_PushUps_gXX_cYY.avi` (low-res).
- `squats/` (50): `subject_NNN_squat_{good,bad}_side.mp4` — side view, form label in the name; subjects 001–024, 026 (no 025), plus extra `subject_001_squat_good_side1.mp4`.
- Byte-identical duplicates (md5) in `squats/`, some with conflicting labels: 005≡006 (both good and bad), `015_good`≡`026_bad`, `023_bad`≡`023_good`. Files to skip are listed in `data/exclude.txt` (tracked in git; paths relative to `data/raw/`, `#` comments) — any code iterating the dataset must honor it.

Paths are relative, so run everything from the repo root (`python -m tools.<name>`, not `python tools/<name>.py`).

Tests live in `tests/` and `backend/tests/` (pytest config in `pyproject.toml`), frontend tests — `cd frontend && npm test`. There is no linter yet.

## Parallel work (two people, two Claude sessions)

Remaining work is split between Bohdan (analysis, live analysis in Python, review screen) and Lesha (backend, frontend, live mode in the browser, deployment). Before starting a task:
- Read `docs/team/work_plan.md` (who owns which files, sync points) and `docs/team/contract.md` (`analyze()` output, REST API, `/ws/live` messages, `LiveAnalyzer` API).
- Ask which person you are working with if it is not clear, then follow their brief: `docs/team/tasks_bohdan.md` or `docs/team/tasks_lesha.md`.
- Edit only files owned by that person. Changes to `docs/team/contract.md` go in a separate PR agreed by both; until a dependency lands in `main`, work against the stubs/examples from the contract.

## Architecture

- `core/video_processing.py` — `process_video(path, show, save_skeleton)`: reads a video frame by frame, computes per-frame timestamps from FPS, runs the estimator, writes landmarks CSV (via a `.part` file renamed at the end, so an interrupted run leaves no truncated CSV). When it draws a skeleton it uses `LandmarkSmoother` ('s' toggles raw/smoothed in the window); the CSV always gets raw landmarks. Used by `tools/pose_detection.py` (single video) and `tools/extract_landmarks.py` (folder batch, skips existing CSVs).
- `core/landmarks_csv.py` — CSV writer, 33 rows per frame; `plot_angles.read_poses` reads it back.
- `core/geometry.py` — joint angles in pixels (not normalized coords), `torso_lean`, `shin_lean`, signed `thigh_angle` (0 = thigh parallel to the floor, < 0 = below parallel), signed `body_line_bend` (+ hips sag, − hips pike), `pick_side`, `video_side` (majority side over a video; re-exported from `tools/plot_angles.py`).
- `core/series.py` — per-frame series helpers (NaN = no person): `percentile`, `fill_gaps`, `smooth`.
- `core/reps.py` — exercise-agnostic `find_reps(angles)` → `Rep(start, bottom, end)` with per-video adaptive hysteresis thresholds; `rep_phases` labels frames `descent`/`bottom`/`ascent` (bottom = within `BOTTOM_LEVEL` of the rep's amplitude above its minimum); older `phase_per_frame` gives down/up only. Reps cut at the video start/end are not counted. Range-of-motion judgement is left to exercise rules.
- `core/exercises/pushups.py` — push-up thresholds (constants at the top; rationale in `docs/research/pushups_rules.md`), `analyze_reps` checks rules per rep, `video_mistakes` keeps mistakes seen in ≥50% of reps.
- `core/exercises/common.py` — shared per-rep rule checking (`analyze_reps`), the video-level decision (`video_mistakes`, mistake in ≥50% of reps) and `Rule(metric, series, direction, limit)` with `rule_excess` (mistake amplitude in degrees) and `detect_mistakes(metrics, rules)`. Each exercise module has `RULES`, `MISTAKE_NAMES`, `MISTAKE_TIPS`, `MISTAKE_CUES` (voice), `MISTAKE_JOINTS` (highlight on video), `REP_ANGLE`, `RULE_METRIC` (derived from `RULES`); thresholds stay as constants at the top and `RULES` references them. `squats.py` also has `phases`; reps are counted by knee angle. Squat rules and thresholds: `docs/research/squats_rules.md` — depth is validated on draft labels, forward lean and head are not.
- `core/analysis.py` — `analyze(video_path, exercise, out_dir, source)` for the web app: video → raw poses (same path as `tools/evaluate.py`, so thresholds carry over) → reps → JSON per `docs/team/contract.md` §2 (per-rep metrics, mistake `value/limit/excess/worst_s`, video mistakes with share and amplitude, series thinned to 10 Hz, `usable` + `warnings`, NaN → null) and `rendered.mp4`. `build_result` is the pure part (tested without model or video).
- `core/rendering.py` — `render_video`: skeleton, rep counter and, ±0.5 s around each mistake's `worst_s`, the body part in red with the mistake name (Pillow text — `cv2.putText` has no Cyrillic; font from `RENDER_FONT` or system paths). H.264 via ffmpeg (fallback OpenCV `avc1`, then `mp4v` with a warning), long side ≤ 1280 px.
- `core/live.py` — live mode per `docs/team/contract.md` §4: `landmarks_from_json`, `StreamingRepCounter` (online `find_reps`: percentile thresholds over a ~10 s window, median-of-3, rep closed at the top), `LiveAnalyzer.update(pose, t_ms)` → status / rep / cue messages, `finish()` → summary. Frame counts assume `LIVE_FPS` (15). Same `summarize` + `detect_mistakes` as offline.
- `data/labels/<exercise>.csv` — manual labels: video (file stem) → `rep_count` + `rep_count_by` (manual rep count, target ≥90% exact match), good/bad + mistake codes + confidence. When changing thresholds, re-run `python -m tools.evaluate <exercise>`; thresholds were tuned on these same labels.
- `core/dataset.py` — `load_excluded` / `is_excluded` / `excluded_stems` for `data/exclude.txt`; used by `tools/extract_landmarks.py`, `tools/evaluate.py` and the scripts.
- `core/pose_estimator.py` — `PoseEstimator` wraps MediaPipe Tasks `PoseLandmarker` in `RunningMode.VIDEO` with `num_poses=1`. `detect(frame_bgr, timestamp_ms)` converts BGR→RGB and returns the 33 normalized landmarks of one person, or `None`. VIDEO mode requires monotonically increasing timestamps; call `close()` when done.
- `core/drawing.py` — `draw_skeleton` draws a subset of BlazePose connections (torso, arms, legs; no face/hands), skipping segments where either landmark's `visibility` < `MIN_VISIBILITY`. Landmark coordinates are normalized [0,1] and scaled by frame size here.
- `core/smoothing.py` — landmark cleanup on series shaped `(T, 33, 4)` = x, y, z, visibility (only x, y are touched). Pipeline `preprocess_series`: `drop_low_visibility` (x, y → NaN below `MIN_VISIBILITY` from `core/drawing.py`) → `fill_gaps` (linear interpolation of gaps ≤ `MAX_GAP` frames, no edge extrapolation) → `smooth_series` (`OneEuroFilter` or `MovingAverage`, computed in pixels). `LandmarkSmoother` is the per-frame streaming version used by `core/video_processing.py`; it holds the last value for low-visibility points.
- `core/normalization.py` — `normalize_series` moves the origin to the hip midpoint (23/24) and divides by the median torso length (shoulder midpoint → hip midpoint, in pixels) over the series. `TorsoNormalizer` is the streaming version with a running median.
- `tools/plot_smoothing.py` — before/after plot for one video (raw vs moving average vs One Euro, plus before/after normalization).
- `core/rep_scoring.py` — whether a live rep counts (`judge_rep`): not counted if the key points are seen with visibility ≥ `MIN_CONFIDENCE` (0.7) in < `MIN_CONFIDENT_SHARE` (80%) of the rep's frames, or if the weighted mistake penalty ≥ 1. Penalty = Σ weight × severity; severity is `excess / POINT_FULL_EXCESS` (capped at 1) for point mistakes (depth, lockout) and the share of rep frames beyond the limit for posture mistakes. Weights are `MISTAKE_WEIGHTS` next to the thresholds in each exercise module. The `rep` message carries `counted`, `rep.penalty`, `rep.reason`; `count` and summary `rep_count` are counted reps only, summary `attempts` is all of them. Offline `analyze()` still counts every rep.
- `tools/live_camera.py` — webcam → `PoseEstimator` → `LiveAnalyzer`, overlay with status / reps / cue, cue mp3 via Windows MCI. Fallback demo for the live mode.
- `frontend/src/styles/tokens.css` — design tokens from `docs/design-system.html` (flat, mint accent, dark + light theme via `data-theme` / `prefers-color-scheme`, switch in `src/theme.ts`); UI kit in `frontend/src/components/ui/` mirrors the Components board in `docs/design-system.pen`.
- `frontend/public/presentation/` — project deck (index.html + img/), served by the app at `/presentation/index.html`.
- `frontend/public/cues/` — `<code>.mp3` and `status_<code>.mp3` generated by `tools/generate_cues.py`; `tests/test_cues.py` fails if a cue text has no file.

Landmark indices follow the MediaPipe BlazePose 33-point model (e.g. 11/12 shoulders, 23/24 hips, 25/26 knees).
