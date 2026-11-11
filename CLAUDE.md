# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Fitness app that runs MediaPipe pose detection on exercise videos (push-ups, squats), computes joint angles, counts reps and flags technique mistakes. Push-ups have reps + mistake rules; `core/exercises/squats.py` is still an empty placeholder.

Code comments, docstrings and user-facing error messages are written in Ukrainian — keep that convention.

## Setup and running

```bash
python3 -m venv mp_env && source mp_env/bin/activate
pip install -r requirements.txt
python pose_detection.py [video]            # one video in a window; Esc closes, 's' toggles raw/smoothed skeleton
python extract_landmarks.py data/raw/pushups  # whole folder → CSV, no window (--skeleton also saves video)
python pushup_report.py                       # all push-up CSVs → docs/pushups_metrics.md
python evaluate.py pushups                    # rules vs labels/<exercise>.csv → docs/<exercise>_evaluation.md (also: squats)
python scripts/plot_smoothing.py [video]      # writes docs/smoothing_before_after.png
python -m pytest                              # unit tests (synthetic data, no model/video needed)
```

Not in git (see `.gitignore`), must be present locally:
- `models/pose_landmarker_full.task` — MediaPipe Pose Landmarker model, downloaded separately.
- `data/raw/<exercise>/*.mp4` — video dataset. Outputs go to `data/processed/<exercise>/`.

Paths are relative, so run scripts from the repo root.

Tests live in `tests/` (pytest). There is no linter or build step yet.

## Architecture

- `core/video_processing.py` — `process_video(path, show, save_skeleton)`: reads a video frame by frame, computes per-frame timestamps from FPS, runs the estimator, writes landmarks CSV (via a `.part` file renamed at the end, so an interrupted run leaves no truncated CSV). When it draws a skeleton it uses `LandmarkSmoother` ('s' toggles raw/smoothed in the window); the CSV always gets raw landmarks. Used by `pose_detection.py` (single video) and `extract_landmarks.py` (folder batch, skips existing CSVs).
- `core/landmarks_csv.py` — CSV writer, 33 rows per frame; `plot_angles.read_poses` reads it back.
- `core/geometry.py` — joint angles in pixels (not normalized coords), `torso_lean`, signed `body_line_bend` (+ hips sag, − hips pike), `pick_side`.
- `core/series.py` — per-frame series helpers (NaN = no person): `percentile`, `fill_gaps`, `smooth`.
- `core/reps.py` — exercise-agnostic `find_reps(angles)` → `Rep(start, bottom, end)` with per-video adaptive hysteresis thresholds; `phase_per_frame`. Range-of-motion judgement is left to exercise rules.
- `core/exercises/pushups.py` — push-up thresholds (constants at the top; rationale in `docs/pushups_rules.md`), `analyze_reps` checks rules per rep, `video_mistakes` keeps mistakes seen in ≥50% of reps.
- `core/exercises/common.py` — shared per-rep rule checking (`analyze_reps`) and the video-level decision (`video_mistakes`, mistake in ≥50% of reps). `squats.py` mirrors the push-up API (`angle_series`, `analyze_reps`, `MISTAKE_NAMES`, `RULE_METRIC`); reps are counted by knee angle.
- `labels/<exercise>.csv` — draft manual labels (video → good/bad + mistake codes + confidence). When changing thresholds, re-run `python evaluate.py <exercise>`; thresholds were tuned on these same labels.
- `core/pose_estimator.py` — `PoseEstimator` wraps MediaPipe Tasks `PoseLandmarker` in `RunningMode.VIDEO` with `num_poses=1`. `detect(frame_bgr, timestamp_ms)` converts BGR→RGB and returns the 33 normalized landmarks of one person, or `None`. VIDEO mode requires monotonically increasing timestamps; call `close()` when done.
- `core/drawing.py` — `draw_skeleton` draws a subset of BlazePose connections (torso, arms, legs; no face/hands), skipping segments where either landmark's `visibility` < `MIN_VISIBILITY`. Landmark coordinates are normalized [0,1] and scaled by frame size here.
- `core/smoothing.py` — landmark cleanup on series shaped `(T, 33, 4)` = x, y, z, visibility (only x, y are touched). Pipeline `preprocess_series`: `drop_low_visibility` (x, y → NaN below `MIN_VISIBILITY` from `core/drawing.py`) → `fill_gaps` (linear interpolation of gaps ≤ `MAX_GAP` frames, no edge extrapolation) → `smooth_series` (`OneEuroFilter` or `MovingAverage`, computed in pixels). `LandmarkSmoother` is the per-frame streaming version used by `core/video_processing.py`; it holds the last value for low-visibility points.
- `core/normalization.py` — `normalize_series` moves the origin to the hip midpoint (23/24) and divides by the median torso length (shoulder midpoint → hip midpoint, in pixels) over the series. `TorsoNormalizer` is the streaming version with a running median.
- `scripts/plot_smoothing.py` — before/after plot for one video (raw vs moving average vs One Euro, plus before/after normalization).

Landmark indices follow the MediaPipe BlazePose 33-point model (e.g. 11/12 shoulders, 23/24 hips, 25/26 knees).
