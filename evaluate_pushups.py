"""Порівнює правила віджимань з ручною розміткою (labels/pushups.csv) і пише звіт про точність."""
import argparse
import csv
from pathlib import Path

from core.exercises.pushups import MISTAKE_NAMES, mistake_shares, video_mistakes
from core.series import percentile
from pushup_report import CSV_DIR, analyze_csv, fmt

LABELS_PATH = Path("labels/pushups.csv")
REPORT_PATH = Path("docs/pushups_evaluation.md")
# Мітки з низькою впевненістю показуємо, але в оцінку не беремо
SCORED_CONFIDENCE = {"high", "medium"}

# Яка метрика відповідає за кожне правило
RULE_METRIC = {
    "shallow_bottom": "elbow_bottom",
    "no_lockout": "elbow_top",
    "hip_sag": "bend_sag",
    "hip_pike": "bend_pike",
    "head_position": "neck",
}


def load_labels(path):
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    return [
        {**row, "mistakes": [code for code in row["mistakes"].split(";") if code]}
        for row in rows
    ]


def rep_median(rep_results, metric):
    """Медіана метрики по повтореннях відео — одне число, щоб порівнювати з порогом."""
    return percentile([getattr(result.metrics, metric) for result in rep_results], 50)


def evaluate(labels, csv_dir):
    """Для кожного відео: розмітка, передбачення, частка повторень і медіанні метрики."""
    rows = []
    for label in labels:
        csv_path = csv_dir / f"{label['video']}.csv"
        if not csv_path.exists():
            raise SystemExit(f"Немає CSV для розміченого відео: {csv_path}")
        _, rep_results = analyze_csv(csv_path)
        rows.append({
            **label,
            "reps": len(rep_results),
            "predicted": video_mistakes(rep_results),
            "shares": mistake_shares(rep_results),
            "medians": {code: rep_median(rep_results, metric) for code, metric in RULE_METRIC.items()},
        })
    return rows


def rule_table(scored):
    lines = ["| правило | TP | FP | FN | TN | точність | повнота |", "|---|---|---|---|---|---|---|"]
    for code, title in MISTAKE_NAMES.items():
        tp = sum(code in r["mistakes"] and code in r["predicted"] for r in scored)
        fp = sum(code not in r["mistakes"] and code in r["predicted"] for r in scored)
        fn = sum(code in r["mistakes"] and code not in r["predicted"] for r in scored)
        tn = len(scored) - tp - fp - fn
        precision = f"{tp / (tp + fp):.0%}" if tp + fp else "—"
        recall = f"{tp / (tp + fn):.0%}" if tp + fn else "— (немає прикладів)"
        lines.append(f"| {title} | {tp} | {fp} | {fn} | {tn} | {precision} | {recall} |")
    return lines


def errors_table(scored):
    lines = ["| відео | розмітка | передбачено | правило | медіана метрики | частка повторень |",
             "|---|---|---|---|---|---|"]
    for r in scored:
        for code in MISTAKE_NAMES:
            labelled, predicted = code in r["mistakes"], code in r["predicted"]
            if labelled == predicted:
                continue
            kind = "FN (пропуск)" if labelled else "FP (хибна тривога)"
            lines.append(
                f"| {r['video']} | {'; '.join(r['mistakes']) or 'good'} | {kind} | {MISTAKE_NAMES[code]} | "
                f"{fmt(r['medians'][code])}° | {r['shares'].get(code, 0):.0%} |"
            )
    return lines


def build_report(rows):
    scored = [r for r in rows if r["confidence"] in SCORED_CONFIDENCE]
    verdict_ok = sum((r["verdict"] == "bad") == bool(r["predicted"]) for r in scored)
    low = [r for r in rows if r["confidence"] not in SCORED_CONFIDENCE]
    return "\n".join([
        "# Віджимання: перевірка правил на розмітці",
        "",
        "Згенеровано `evaluate_pushups.py` з `labels/pushups.csv`. Розмітка — **чернетка** "
        "(`labeled_by=claude-draft`), зроблена за кадрами з відео; її варто підтвердити людині.",
        "",
        f"Оцінено відео: {len(scored)} (впевненість high/medium); ще {len(low)} з low — лише для довідки.",
        f"Вердикт good/bad збігся з розміткою: **{verdict_ok}/{len(scored)}**.",
        "",
        "## По правилах",
        "",
        *rule_table(scored),
        "",
        "TP — помилку знайдено правильно, FP — хибна тривога, FN — пропущена помилка, TN — правильно «немає».",
        "",
        "## Розбіжності",
        "",
        *errors_table(scored),
        "",
        "## Відео з низькою впевненістю розмітки",
        "",
        *errors_table(low),
        "",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", default=LABELS_PATH, type=Path)
    parser.add_argument("--csv-dir", default=CSV_DIR, type=Path)
    parser.add_argument("--out", default=REPORT_PATH, type=Path)
    args = parser.parse_args()

    rows = evaluate(load_labels(args.labels), args.csv_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build_report(rows), encoding="utf-8")
    print(f"Збережено: {args.out}")


if __name__ == "__main__":
    main()
