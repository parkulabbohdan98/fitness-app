# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Fitness app that runs MediaPipe pose detection on exercise videos (push-ups, squats) and draws the skeleton with OpenCV. Early stage: `core/geometry.py` and `core/exercises/{pushups,squats}.py` are empty placeholders for future angle math and per-exercise rep logic.

Code comments, docstrings and user-facing error messages are written in Ukrainian — keep that convention.

## Setup and running

```bash
python3 -m venv mp_env && source mp_env/bin/activate
pip install -r requirements.txt
python pose_detection.py   # Esc closes the window, 's' toggles raw/smoothed skeleton
python -m pytest           # unit tests (synthetic data, no model/video needed)
python scripts/plot_smoothing.py [video]   # writes docs/smoothing_before_after.png
```

Not in git (see `.gitignore`), must be present locally:
- `models/pose_landmarker_full.task` — MediaPipe Pose Landmarker model, downloaded separately.
- `data/raw/<exercise>/*.mp4` — video dataset. The video to play is hardcoded in `VIDEO_PATH` in `pose_detection.py`.

Paths are relative, so run scripts from the repo root.

Tests live in `tests/` (pytest). There is no linter or build step yet.

## Architecture

- `pose_detection.py` — entry script: reads video frame by frame, computes a per-frame timestamp from FPS, calls the estimator, draws, shows in an OpenCV window.
- `core/pose_estimator.py` — `PoseEstimator` wraps MediaPipe Tasks `PoseLandmarker` in `RunningMode.VIDEO` with `num_poses=1`. `detect(frame_bgr, timestamp_ms)` converts BGR→RGB and returns the 33 normalized landmarks of one person, or `None`. VIDEO mode requires monotonically increasing timestamps; call `close()` when done.
- `core/drawing.py` — `draw_skeleton` draws a subset of BlazePose connections (torso, arms, legs; no face/hands), skipping segments where either landmark's `visibility` < `MIN_VISIBILITY`. Landmark coordinates are normalized [0,1] and scaled by frame size here.
- `core/smoothing.py` — landmark cleanup on series shaped `(T, 33, 4)` = x, y, z, visibility (only x, y are touched). Pipeline `preprocess_series`: `drop_low_visibility` (x, y → NaN below `MIN_VISIBILITY` from `core/drawing.py`) → `fill_gaps` (linear interpolation of gaps ≤ `MAX_GAP` frames, no edge extrapolation) → `smooth_series` (`OneEuroFilter` or `MovingAverage`, computed in pixels). `LandmarkSmoother` is the per-frame streaming version used by `pose_detection.py`; it holds the last value for low-visibility points.
- `core/normalization.py` — `normalize_series` moves the origin to the hip midpoint (23/24) and divides by the median torso length (shoulder midpoint → hip midpoint, in pixels) over the series. `TorsoNormalizer` is the streaming version with a running median.
- `scripts/plot_smoothing.py` — before/after plot for one video (raw vs moving average vs One Euro, plus before/after normalization).

Landmark indices follow the MediaPipe BlazePose 33-point model (e.g. 11/12 shoulders, 23/24 hips, 25/26 knees).
