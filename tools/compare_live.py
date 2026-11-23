"""Порівнює живий аналіз (core/live.py) з офлайн-аналізом на CSV датасету.

Кадри подаються з частотою ~15/с, як їх шле браузер. Запускати після змін у core/live.py
або порогах вправ: кількість повторень і помилки відео мають здебільшого збігатися.
Відео, де статус ні разу не став «готово» (тіло не все в кадрі), наживо дають 0 повторень — так і треба.

Використання: python -m tools.compare_live [скільки розбіжностей показати]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.analysis import EXERCISES  # noqa: E402
from core.dataset import excluded_stems, load_excluded  # noqa: E402
from core.geometry import video_side  # noqa: E402
from core.live import LIVE_FPS, LiveAnalyzer  # noqa: E402
from tools.plot_angles import read_poses  # noqa: E402


def compare_video(exercise_name, exercise, csv_path):
    """(повторень офлайн, наживо, помилки офлайн, наживо, статуси) або None, якщо людини немає."""
    frame_size, timestamps, poses = read_poses(csv_path)
    if all(pose is None for pose in poses):
        return None
    side = video_side(poses)
    offline = exercise.analyze_reps(exercise.angle_series(poses, frame_size, side), side)
    span = timestamps[-1] - timestamps[0]
    fps = (len(timestamps) - 1) * 1000 / span if span > 0 else LIVE_FPS
    step = max(1, round(fps / LIVE_FPS))
    live = LiveAnalyzer(exercise_name, frame_size)
    statuses = []
    for pose, t_ms in list(zip(poses, timestamps))[::step]:
        statuses += [m["code"] for m in live.update(pose, t_ms) if m["type"] == "status"]
    summary = live.finish()
    # Лічильник звіряємо за спробами: офлайн рахує всі повторення, а живий rep_count — лише зараховані
    return (len(offline), summary["attempts"], exercise.video_mistakes(offline),
            [m["code"] for m in summary["mistakes"]], statuses, summary["rep_count"])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("show", nargs="?", type=int, default=15, help="скільки розбіжностей показати")
    args = parser.parse_args()
    excluded = load_excluded()
    for name, exercise in EXERCISES.items():
        skip = excluded_stems(name, excluded)
        rows = []
        for csv_path in sorted(Path("data/processed", name).glob("*.csv")):
            if csv_path.stem in skip:
                continue
            row = compare_video(name, exercise, csv_path)
            if row is not None:
                rows.append((csv_path.stem, *row))
        exact = sum(off == live for _, off, live, *_ in rows)
        close = sum(abs(off - live) <= 1 for _, off, live, *_ in rows)
        same_mistakes = sum(off_m == live_m for _, _, _, off_m, live_m, *_ in rows)
        never_ready = sum("ready" not in statuses for *_, statuses, _ in rows)
        attempts = sum(live for _, _, live, *_ in rows)
        counted = sum(row[-1] for row in rows)
        print(f"== {name}: спроб точно {exact}/{len(rows)}, ±1 {close}/{len(rows)}, "
              f"помилки відео ті самі {same_mistakes}/{len(rows)}, ні разу не «готово» {never_ready}; "
              f"зараховано наживо {counted} із {attempts} спроб")
        shown = [r for r in rows if abs(r[1] - r[2]) > 1 or r[3] != r[4]][:args.show]
        for stem, off, live, off_m, live_m, statuses, live_counted in shown:
            print(f"  {stem[:30]:30} офлайн={off} спроб={live} зараховано={live_counted} "
                  f"{off_m} → {live_m} статуси={statuses[:3]}")


if __name__ == "__main__":
    main()
