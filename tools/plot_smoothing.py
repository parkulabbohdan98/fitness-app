"""Будує графік «до/після» згладжування та нормалізації ключових точок.

Запуск з кореня репозиторію:
    python -m tools.plot_smoothing [шлях_до_відео]
"""
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.normalization import normalize_series, torso_length
from core.pose_estimator import PoseEstimator
from core.smoothing import landmarks_to_array, preprocess_series

VIDEO_PATH = "data/raw/pushups/64f7ef6d-5a82-48e1-b75f-cca64f151315.mp4"
OUTPUT_PATH = "docs/research/smoothing_before_after.png"

# Точки для графіка: (назва, лівий індекс, правий індекс)
POINTS = [("Плече", 11, 12), ("Лікоть", 13, 14), ("Стегно", 23, 24)]


def collect_series(video_path):
    """Проганяє відео через PoseEstimator, повертає (T, 33, 4), timestamps_ms, розміри кадру."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Відео не відкрилося: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        fps = 30
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    estimator = PoseEstimator()
    frames, timestamps = [], []
    frame_index = 0
    try:
        while True:
            success, frame = cap.read()
            if not success:
                break
            frame_index += 1
            timestamp_ms = int(frame_index * 1000 / fps)
            pose = estimator.detect(frame, timestamp_ms)
            if pose is None:
                frames.append(np.full((33, 4), np.nan))
            else:
                frames.append(landmarks_to_array(pose))
            timestamps.append(timestamp_ms)
    finally:
        cap.release()
        estimator.close()

    if not frames:
        raise RuntimeError(f"У відео немає кадрів: {video_path}")
    series = np.stack(frames)
    series[np.isnan(series[..., 3]), 3] = 0.0  # кадр без пози = нульова visibility
    return series, np.array(timestamps, dtype=float), width, height


def jitter(values):
    """Тремтіння: стандартне відхилення другої різниці (NaN ігноруються)."""
    return np.nanstd(np.diff(values, n=2))


def main():
    video_path = sys.argv[1] if len(sys.argv) > 1 else VIDEO_PATH
    raw, timestamps_ms, width, height = collect_series(video_path)
    t = timestamps_ms / 1000

    moving_average = preprocess_series(raw, timestamps_ms, width, height, "moving_average")
    one_euro = preprocess_series(raw, timestamps_ms, width, height, "one_euro")
    normalized = normalize_series(one_euro, width, height)

    # беремо бік тіла, який камера бачить краще
    left_vis = np.nanmean(raw[:, [p[1] for p in POINTS], 3])
    right_vis = np.nanmean(raw[:, [p[2] for p in POINTS], 3])
    side = 1 if left_vis >= right_vis else 2
    side_name = "лівий" if side == 1 else "правий"

    fig, axes = plt.subplots(2, 3, figsize=(16, 9), constrained_layout=True)
    fig.suptitle(f"Згладжування та нормалізація ({side_name} бік): {Path(video_path).name}")

    # Ряд 1: тремтіння до/після
    for ax, point in zip(axes[0], POINTS):
        name, idx = point[0], point[side]
        for label, data, style in [
            ("сирі", raw, dict(color="0.6", lw=1)),
            ("ковзне середнє", moving_average, dict(color="tab:orange", lw=1.3)),
            ("One Euro", one_euro, dict(color="tab:blue", lw=1.6)),
        ]:
            y = data[:, idx, 1] * height
            ax.plot(t, y, label=f"{label} (тремтіння {jitter(y):.2f} px)", **style)
        ax.set_title(f"{name}: y(t)")
        ax.set_xlabel("час, с")
        ax.set_ylabel("y, пікселі")
        ax.invert_yaxis()
        ax.legend(fontsize=8)

    # Ряд 2: до/після нормалізації
    ax_px, ax_norm, ax_torso = axes[1]
    for point in POINTS:
        name, idx = point[0], point[side]
        ax_px.plot(t, one_euro[:, idx, 1] * height, label=name)
        ax_norm.plot(t, normalized[:, idx, 1], label=name)
    ax_px.set_title("До нормалізації (пікселі)")
    ax_px.set_ylabel("y, пікселі")
    ax_px.invert_yaxis()
    ax_norm.set_title("Після нормалізації (центр — стегна, одиниця — тулуб)")
    ax_norm.set_ylabel("y / довжина тулуба")
    ax_norm.invert_yaxis()
    for ax in (ax_px, ax_norm):
        ax.set_xlabel("час, с")
        ax.legend(fontsize=8)

    scale = np.array([width, height], dtype=float)
    lengths = torso_length(one_euro[..., :2] * scale)
    ax_torso.plot(t, lengths, color="tab:green", label="довжина тулуба")
    ax_torso.axhline(np.nanmedian(lengths), color="k", ls="--", label="медіана (масштаб)")
    ax_torso.set_title("Довжина тулуба")
    ax_torso.set_xlabel("час, с")
    ax_torso.set_ylabel("пікселі")
    ax_torso.legend(fontsize=8)

    Path(OUTPUT_PATH).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT_PATH, dpi=120)
    print(f"Графік збережено: {OUTPUT_PATH}")

    for point in POINTS:
        name, idx = point[0], point[side]
        before = jitter(raw[:, idx, 1] * height)
        after = jitter(one_euro[:, idx, 1] * height)
        print(f"{name}: тремтіння {before:.2f} px -> {after:.2f} px")


if __name__ == "__main__":
    main()
