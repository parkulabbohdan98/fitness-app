"""Порівнює правила вправи з ручною розміткою (labels/<вправа>.csv) і пише звіт про точність.

Використання: python evaluate.py pushups|squats
"""
import argparse
import csv
import math
from pathlib import Path

from core.exercises import pushups, squats
from core.exercises.common import mistake_shares
from core.series import percentile
from plot_angles import read_poses, video_side

EXERCISES = {"pushups": pushups, "squats": squats}
# Мітки з низькою впевненістю показуємо, але в оцінку не беремо
SCORED_CONFIDENCE = {"high", "medium"}


def fmt(value):
    return "—" if value is None or (isinstance(value, float) and math.isnan(value)) else f"{value:.0f}"


def load_labels(path):
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    return [{**row, "mistakes": [code for code in row["mistakes"].split(";") if code]} for row in rows]


def analyze_csv(exercise, csv_path):
    """Результати по повтореннях для одного CSV; [] — людину не знайдено."""
    frame_size, _, poses = read_poses(csv_path)
    if all(pose is None for pose in poses):
        return []
    side = video_side(poses)
    return exercise.analyze_reps(exercise.angle_series(poses, frame_size, side), side)


def evaluate(exercise, labels, csv_dir):
    """Для кожного розміченого відео: передбачення, частка повторень і медіанні метрики правил."""
    rows = []
    for label in labels:
        csv_path = csv_dir / f"{label['video']}.csv"
        if not csv_path.exists():
            raise SystemExit(f"Немає CSV для розміченого відео: {csv_path}")
        rep_results = analyze_csv(exercise, csv_path)
        rows.append({
            **label,
            "reps": len(rep_results),
            "predicted": exercise.video_mistakes(rep_results),
            "shares": mistake_shares(rep_results),
            "medians": {
                code: percentile([getattr(r.metrics, metric) for r in rep_results], 50)
                for code, metric in exercise.RULE_METRIC.items()
            },
        })
    return rows


def rule_table(exercise, scored):
    lines = ["| правило | TP | FP | FN | TN | точність | повнота |", "|---|---|---|---|---|---|---|"]
    for code, title in exercise.MISTAKE_NAMES.items():
        tp = sum(code in r["mistakes"] and code in r["predicted"] for r in scored)
        fp = sum(code not in r["mistakes"] and code in r["predicted"] for r in scored)
        fn = sum(code in r["mistakes"] and code not in r["predicted"] for r in scored)
        tn = len(scored) - tp - fp - fn
        precision = f"{tp / (tp + fp):.0%}" if tp + fp else "—"
        recall = f"{tp / (tp + fn):.0%}" if tp + fn else "— (немає прикладів)"
        lines.append(f"| {title} | {tp} | {fp} | {fn} | {tn} | {precision} | {recall} |")
    return lines


def errors_table(exercise, rows):
    lines = ["| відео | розмітка | передбачено | правило | медіана метрики | частка повторень |",
             "|---|---|---|---|---|---|"]
    for r in rows:
        for code, title in exercise.MISTAKE_NAMES.items():
            labelled, predicted = code in r["mistakes"], code in r["predicted"]
            if labelled == predicted:
                continue
            kind = "FN (пропуск)" if labelled else "FP (хибна тривога)"
            lines.append(
                f"| {r['video']} | {'; '.join(r['mistakes']) or 'good'} | {kind} | {title} | "
                f"{fmt(r['medians'][code])}° | {r['shares'].get(code, 0):.0%} |"
            )
    return lines


def all_videos_table(exercise, rows):
    """Медіани метрик усіх відео — щоб бачити, де проходить межа між good і bad."""
    codes = list(exercise.MISTAKE_NAMES)
    header = "| відео | розмітка | впевн. | повторень | " + " | ".join(
        exercise.RULE_METRIC[code] for code in codes) + " | передбачено |"
    lines = [header, "|" + "---|" * (len(codes) + 5)]
    for r in sorted(rows, key=lambda r: (r["verdict"], r["video"])):
        values = " | ".join(fmt(r["medians"][code]) for code in codes)
        lines.append(
            f"| {r['video']} | {'; '.join(r['mistakes']) or 'good'} | {r['confidence']} | {r['reps']} | "
            f"{values} | {'; '.join(r['predicted']) or '—'} |"
        )
    return lines


def build_report(name, exercise, rows, labels_path):
    scored = [r for r in rows if r["confidence"] in SCORED_CONFIDENCE]
    low = [r for r in rows if r["confidence"] not in SCORED_CONFIDENCE]
    verdict_ok = sum((r["verdict"] == "bad") == bool(r["predicted"]) for r in scored)
    return "\n".join([
        f"# {name}: перевірка правил на розмітці",
        "",
        f"Згенеровано `python evaluate.py {name}` з `{labels_path.as_posix()}`. "
        "Розмітка з `labeled_by=claude-draft` — чернетка, її варто підтвердити людині.",
        "",
        f"Оцінено відео: {len(scored)} (впевненість high/medium); ще {len(low)} з low — лише для довідки.",
        f"Вердикт good/bad збігся з розміткою: **{verdict_ok}/{len(scored)}**.",
        "",
        "## По правилах",
        "",
        *rule_table(exercise, scored),
        "",
        "TP — помилку знайдено правильно, FP — хибна тривога, FN — пропущена помилка, TN — правильно «немає».",
        "",
        "## Розбіжності",
        "",
        *errors_table(exercise, scored),
        "",
        "## Відео з низькою впевненістю розмітки",
        "",
        *errors_table(exercise, low),
        "",
        "## Усі відео (медіани метрик по повтореннях, градуси)",
        "",
        *all_videos_table(exercise, rows),
        "",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exercise", choices=sorted(EXERCISES))
    args = parser.parse_args()

    exercise = EXERCISES[args.exercise]
    labels_path = Path("labels") / f"{args.exercise}.csv"
    csv_dir = Path("data/processed") / args.exercise
    out_path = Path("docs") / f"{args.exercise}_evaluation.md"

    rows = evaluate(exercise, load_labels(labels_path), csv_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(build_report(args.exercise, exercise, rows, labels_path), encoding="utf-8")
    print(f"Збережено: {out_path}")


if __name__ == "__main__":
    main()
