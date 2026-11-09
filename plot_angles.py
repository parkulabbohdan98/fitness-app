import csv
import math
import sys
from collections import Counter, namedtuple
from itertools import groupby
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Лише зберігаємо PNG, вікно не потрібне
import matplotlib.pyplot as plt

from core.geometry import JOINT_ANGLES, joint_angle, pick_side, torso_lean

Landmark = namedtuple("Landmark", ["x", "y", "visibility"])

ANGLE_NAMES = list(JOINT_ANGLES) + ["torso_lean"]


def read_poses(csv_path):
    """Читає CSV з точками; повертає розмір кадру, час кадрів у мс і скелети (None, якщо людини немає)."""
    with open(csv_path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ValueError(f"CSV порожній: {csv_path}")

    frame_size = (int(rows[0]["frame_width"]), int(rows[0]["frame_height"]))
    timestamps = []
    poses = []
    for _, frame_rows in groupby(rows, key=lambda row: row["frame"]):
        frame_rows = list(frame_rows)
        timestamps.append(int(frame_rows[0]["timestamp_ms"]))
        if frame_rows[0]["x"] == "":
            poses.append(None)
        else:
            poses.append([
                Landmark(float(row["x"]), float(row["y"]), float(row["visibility"]))
                for row in frame_rows
            ])
    return frame_size, timestamps, poses


def video_side(poses):
    """Сторона, яку камера бачить краще в більшості кадрів — одна на все відео, щоб графік не стрибав."""
    sides = Counter(pick_side(pose) for pose in poses if pose is not None)
    if not sides:
        raise ValueError("У відео не знайдено жодної пози")
    return sides.most_common(1)[0][0]


def angle_series(poses, frame_size, side):
    """Повертає {назва кута: список значень по кадрах}."""
    def angles_for(pose):
        if pose is None:
            return {name: math.nan for name in ANGLE_NAMES}
        angles = {joint: joint_angle(pose, frame_size, joint, side) for joint in JOINT_ANGLES}
        return {**angles, "torso_lean": torso_lean(pose, frame_size, side)}

    per_frame = [angles_for(pose) for pose in poses]
    return {name: [angles[name] for angles in per_frame] for name in ANGLE_NAMES}


def plot_angles(csv_path):
    """Малює графіки кутів для одного відео й зберігає PNG поруч із CSV."""
    csv_path = Path(csv_path)
    frame_size, timestamps, poses = read_poses(csv_path)
    side = video_side(poses)
    series = angle_series(poses, frame_size, side)
    seconds = [timestamp / 1000 for timestamp in timestamps]

    fig, axes = plt.subplots(len(ANGLE_NAMES), 1, figsize=(12, 2.2 * len(ANGLE_NAMES)), sharex=True)
    for ax, name in zip(axes, ANGLE_NAMES):
        ax.plot(seconds, series[name], linewidth=1.2)
        ax.set_ylabel(f"{name}, °")
        ax.set_ylim(0, 180)
        ax.grid(alpha=0.3)
    axes[-1].set_xlabel("час, с")
    fig.suptitle(f"{csv_path.stem} ({side} side)")
    fig.tight_layout()

    png_path = csv_path.with_name(csv_path.stem + "_angles.png")
    fig.savefig(png_path, dpi=100)
    plt.close(fig)
    return png_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Використання: python plot_angles.py <шлях до CSV> [ще CSV ...]")
    for path in sys.argv[1:]:
        print(f"Збережено: {plot_angles(path)}")
