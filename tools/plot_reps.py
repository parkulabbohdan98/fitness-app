"""Графік кута, за яким рахуються повторення, з фазами (опускання / низ / підйом) кольором.

Запуск з кореня репозиторію (CSV спершу: python -m tools.extract_landmarks data/raw/<вправа>):
    python -m tools.plot_reps squats                 # усі CSV вправи → один PNG-аркуш
    python -m tools.plot_reps squats subject_002_squat_bad_side subject_003_squat_good_side

Зберігає docs/research/<вправа>_reps.png. Відео з data/exclude.txt пропускаються.
"""
import argparse
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.dataset import excluded_stems, load_excluded  # noqa: E402
from core.exercises import pushups, squats  # noqa: E402
from core.reps import ASCENT, BOTTOM, DESCENT, rep_phases  # noqa: E402
from tools.plot_angles import read_poses, video_side  # noqa: E402

EXERCISES = {"pushups": (pushups, "elbow"), "squats": (squats, "knee")}
PHASE_COLORS = {DESCENT: "tab:blue", BOTTOM: "tab:red", ASCENT: "tab:green"}
PHASE_TITLES = {DESCENT: "опускання", BOTTOM: "низ", ASCENT: "підйом"}
COLUMNS = 3


def phase_spans(phases):
    """Суцільні відрізки однакової фази: [(фаза, перший кадр, останній кадр)]."""
    spans = []
    for i, phase in enumerate(phases):
        if phase is None:
            continue
        if spans and spans[-1][0] == phase and spans[-1][2] == i - 1:
            spans[-1] = (phase, spans[-1][1], i)
        else:
            spans.append((phase, i, i))
    return spans


def plot_one(ax, exercise, rep_angle, csv_path):
    frame_size, timestamps, poses = read_poses(csv_path)
    if all(pose is None for pose in poses):
        ax.set_title(f"{csv_path.stem}: людину не знайдено", fontsize=8)
        return
    side = video_side(poses)
    series = exercise.angle_series(poses, frame_size, side)
    results = exercise.analyze_reps(series, side)
    phases = rep_phases(series[rep_angle], [result.rep for result in results])
    seconds = [t / 1000 for t in timestamps]

    ax.plot(seconds, series[rep_angle], color="black", linewidth=0.8)
    for phase, first, last in phase_spans(phases):
        ax.axvspan(seconds[first], seconds[last], color=PHASE_COLORS[phase], alpha=0.25, linewidth=0)
    for result in results:
        value = series[rep_angle][result.rep.bottom]
        if not math.isnan(value):
            ax.plot(seconds[result.rep.bottom], value, "v", color="tab:red", markersize=4)
    ax.set_title(f"{csv_path.stem} — {len(results)} повт.", fontsize=8)
    ax.set_ylim(0, 190)
    ax.tick_params(labelsize=6)
    ax.grid(alpha=0.3)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exercise", choices=sorted(EXERCISES))
    parser.add_argument("videos", nargs="*", help="назви відео без розширення (за замовчуванням — усі CSV)")
    args = parser.parse_args()

    exercise, rep_angle = EXERCISES[args.exercise]
    csv_dir = Path("data/processed") / args.exercise
    skip = excluded_stems(args.exercise, load_excluded())
    if args.videos:
        csv_paths = [csv_dir / f"{name}.csv" for name in args.videos]
    else:
        csv_paths = sorted(path for path in csv_dir.glob("*.csv") if path.stem not in skip)
    if not csv_paths:
        raise SystemExit(f"Немає CSV у {csv_dir} — спершу python -m tools.extract_landmarks data/raw/{args.exercise}")

    rows = math.ceil(len(csv_paths) / COLUMNS)
    fig, axes = plt.subplots(rows, COLUMNS, figsize=(5 * COLUMNS, 2.2 * rows), squeeze=False)
    for ax, csv_path in zip(axes.flat, csv_paths):
        plot_one(ax, exercise, rep_angle, csv_path)
    for ax in list(axes.flat)[len(csv_paths):]:
        ax.axis("off")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c, alpha=0.4) for c in PHASE_COLORS.values()]
    fig.legend(handles, PHASE_TITLES.values(), loc="upper right")
    fig.suptitle(f"{args.exercise}: кут {rep_angle} (°) за часом (с), фази повторень")
    fig.tight_layout(rect=(0, 0, 1, 0.98))

    out_path = Path("docs/research") / f"{args.exercise}_reps.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=90)
    print(f"Збережено: {out_path}")


if __name__ == "__main__":
    main()
