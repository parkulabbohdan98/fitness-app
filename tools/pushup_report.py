"""Рахує повторення й помилки віджимань для всіх CSV і пише таблицю good/bad у Markdown."""
import argparse
import math
from collections import Counter
from pathlib import Path

from core.exercises.pushups import (
    BEND_PIKE_LIMIT,
    BEND_SAG_LIMIT,
    ELBOW_BOTTOM_MAX,
    ELBOW_TOP_MIN,
    MIN_DETECTED_RATIO,
    MIN_PLANK_TORSO_LEAN,
    MISTAKE_NAMES,
    NECK_MIN,
    VIDEO_MISTAKE_SHARE,
    analyze_reps,
    angle_series,
    is_usable,
    percentile,
    summarize,
    video_mistakes,
)
from tools.plot_angles import read_poses, video_side

CSV_DIR = Path("data/processed/pushups")
REPORT_PATH = Path("docs/research/pushups_metrics.md")

METRIC_COLUMNS = [
    ("elbow_bottom", "лікоть внизу"),
    ("elbow_top", "лікоть вгорі"),
    ("bend_sag", "провисання"),
    ("bend_pike", "таз угору"),
    ("neck", "шия"),
]


def analyze_csv(csv_path):
    """Повертає (метрики всього відео, результати по повтореннях); (None, []) — людину не знайдено."""
    frame_size, _, poses = read_poses(csv_path)
    detected = sum(pose is not None for pose in poses)
    if detected == 0:
        return None, []
    side = video_side(poses)
    series = angle_series(poses, frame_size, side)
    return summarize(series, detected, side), analyze_reps(series, side)


def fmt(value):
    return "—" if value is None or (isinstance(value, float) and math.isnan(value)) else f"{value:.0f}"


def mistakes_summary(rep_results):
    """«Провисання таза (3/10)» — у скількох повтореннях з усіх знайдено кожну помилку."""
    counts = Counter(code for result in rep_results for code in result.mistakes)
    total = len(rep_results)
    return ", ".join(f"{MISTAKE_NAMES[code]} ({count}/{total})" for code, count in counts.most_common())


def results_table(rows):
    header = "| відео | кадри з людиною | сторона | нахил корпусу | повторень | " + \
        " | ".join(title for _, title in METRIC_COLUMNS) + " | помилки |"
    lines = [header, "|" + "---|" * (header.count("|") - 1)]
    for name, metrics, rep_results in rows:
        values = " | ".join(fmt(getattr(metrics, key)) for key, _ in METRIC_COLUMNS)
        lines.append(
            f"| {name} | {metrics.detected_ratio:.0%} | {metrics.side} | {fmt(metrics.torso_lean)} | "
            f"{len(rep_results)} | {values} | {mistakes_summary(rep_results) or '—'} |"
        )
    return lines


def distribution_table(metrics_list):
    """Як розподілені метрики серед придатних відео — звідси видно, де ставити пороги."""
    lines = ["| метрика | мін | 25% | медіана | 75% | макс |", "|---|---|---|---|---|---|"]
    for key, title in METRIC_COLUMNS:
        values = [getattr(m, key) for m in metrics_list]
        stats = [percentile(values, q) for q in (0, 25, 50, 75, 100)]
        lines.append(f"| {title} | " + " | ".join(fmt(v) for v in stats) + " |")
    return lines


def thresholds_section():
    return [
        "## Пороги",
        "",
        "Правила перевіряються **для кожного повторення окремо**. Повторення шукаються за кутом ліктя "
        "(`core/reps.py`): верх → низ → верх, пороги верху й низу — з діапазону кута самого відео.",
        "",
        "| правило | метрика в межах повторення | помилка, якщо |",
        "|---|---|---|",
        f"| {MISTAKE_NAMES['shallow_bottom']} | лікоть у нижній точці (5-й перцентиль) | > {ELBOW_BOTTOM_MAX}° |",
        f"| {MISTAKE_NAMES['no_lockout']} | лікоть у верхній точці (95-й перцентиль) | < {ELBOW_TOP_MIN}° |",
        f"| {MISTAKE_NAMES['hip_sag']} | згин плече–стегно–щиколотка донизу, найгірший момент (95-й перцентиль) | > {BEND_SAG_LIMIT}° |",
        f"| {MISTAKE_NAMES['hip_pike']} | згин плече–стегно–щиколотка, типовий за повторення (медіана) | < −{BEND_PIKE_LIMIT}° |",
        f"| {MISTAKE_NAMES['head_position']} | кут вухо–плече–стегно (10-й перцентиль) | < {NECK_MIN}° |",
        "",
        f"Відео вважається bad, якщо помилка є щонайменше в {VIDEO_MISTAKE_SHARE:.0%} повторень. "
        "Пояснення порогів — `docs/research/pushups_rules.md`, перевірка на розмітці — `docs/research/pushups_evaluation.md`.",
        "",
        f"Відео непридатне, якщо людину видно менш ніж у {MIN_DETECTED_RATIO:.0%} кадрів "
        f"або медіанний нахил корпусу < {MIN_PLANK_TORSO_LEAN}° (не планка / камера не збоку).",
        "",
        "Кути в таблицях — градуси, пораховані **по всьому відео**; помилки — по повтореннях.",
    ]


def build_report(results, skipped):
    usable = [row for row in results if is_usable(row[1])]
    unusable = [row for row in results if not is_usable(row[1])]
    no_reps = [row for row in usable if not row[2]]
    with_reps = [row for row in usable if row[2]]
    bad = [row for row in with_reps if video_mistakes(row[2])]
    good = [row for row in with_reps if row not in bad]
    total_reps = sum(len(row[2]) for row in usable)

    lines = [
        "# Віджимання: повторення, помилки й попередня розбивка good/bad",
        "",
        "Згенеровано `tools/pushup_report.py`. Розбивка **автоматична** за стартовими порогами з "
        "`core/exercises/pushups.py`. Це кандидати, які треба перевірити очима.",
        "",
        f"Усього CSV: {len(results) + len(skipped)} · повторень знайдено: {total_reps} · "
        f"good {len(good)} · bad {len(bad)} · без повторень {len(no_reps)} · "
        f"непридатні {len(unusable) + len(skipped)}",
        "",
        *thresholds_section(),
        "",
        "## Розподіл метрик (придатні відео)",
        "",
        *distribution_table([row[1] for row in usable]),
        "",
        f"## Good ({len(good)})",
        "",
        *results_table(good),
        "",
        f"## Bad ({len(bad)})",
        "",
        *results_table(bad),
        "",
        f"## Повторень не знайдено ({len(no_reps)})",
        "",
        *results_table(no_reps),
        "",
        f"## Непридатні ({len(unusable) + len(skipped)})",
        "",
        *results_table(unusable),
    ]
    lines += [f"- {name}: людину не знайдено в жодному кадрі" for name in skipped]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv-dir", default=CSV_DIR, type=Path)
    parser.add_argument("--out", default=REPORT_PATH, type=Path)
    args = parser.parse_args()

    csv_paths = sorted(args.csv_dir.glob("*.csv"))
    if not csv_paths:
        raise SystemExit(f"Немає CSV у {args.csv_dir}")

    results, skipped = [], []
    for csv_path in csv_paths:
        metrics, rep_results = analyze_csv(csv_path)
        if metrics is None:
            skipped.append(csv_path.stem)
        else:
            results.append((csv_path.stem, metrics, rep_results))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build_report(results, skipped), encoding="utf-8")
    print(f"Збережено: {args.out} ({len(csv_paths)} відео)")


if __name__ == "__main__":
    main()
