"""Оцінка якості системи (задача 3.4) за метриками з 1.4 → docs/research/quality_evaluation.md.

Метрики: точність підрахунку повторень (мета ≥ 90% відео), частка знайдених помилок техніки,
точність / повнота кожного правила, час обробки одного відео.

Тестова вибірка — ~20% людей (усі відео однієї людини — в одній вибірці), відібрані за хешем
імені, тож розбиття однакове при кожному запуску. Чесно: пороги налаштовували на всій
розмітці, тому й тестові цифри оптимістичні; розмітка — чернетка (`labeled_by=claude-draft`).

Використання: python -m tools.quality_report [--timing 3]
  --timing N — заміряти повний analyze() (MediaPipe + правила + рендер) на N відео кожної вправи.
"""
import argparse
import re
import statistics
import tempfile
import time
import zlib
from pathlib import Path

from core.dataset import excluded_stems, load_excluded
from tools.evaluate import (
    EXERCISES,
    REP_COUNT_TARGET,
    SCORED_CONFIDENCE,
    errors_table,
    evaluate,
    load_labels,
    rule_table,
)

TEST_SHARE = 0.2
OUT_PATH = Path("docs/research/quality_evaluation.md")
# Відео з телефона на 15–30 с має оброблятися не довше за хвилину (фоновий аналіз у вебі)
TIME_TARGET_S = 60
VIDEO_SUFFIXES = (".mp4", ".avi", ".mov", ".webm")


def person_of(stem):
    """Хто на відео: для присідань — subject_NNN (кілька відео однієї людини), інакше саме відео."""
    match = re.match(r"(subject_\d+)_", stem)
    return match.group(1) if match else stem


def is_test(stem):
    return zlib.crc32(person_of(stem).encode("utf-8")) % 100 < TEST_SHARE * 100


def split_rows(rows):
    """(навчальна, тестова) — за людиною, детерміновано."""
    return [r for r in rows if not is_test(r["video"])], [r for r in rows if is_test(r["video"])]


def scored(rows):
    return [r for r in rows if r["confidence"] in SCORED_CONFIDENCE]


def detection_rate(exercise, rows):
    """(знайдено, усього) розмічених помилок техніки на відео з упевненою розміткою."""
    found = total = 0
    for r in scored(rows):
        for code in r["mistakes"]:
            if code in exercise.MISTAKE_NAMES:
                total += 1
                found += code in r["predicted"]
    return found, total


def ratio(part, whole):
    return f"{part}/{whole} ({part / whole:.0%})" if whole else "— (немає даних)"


def rep_count_line(rows):
    counted = [r for r in rows if r["rep_count"] is not None]
    if not counted:
        return "Немає відео з ручним підрахунком повторень — метрику не виміряно."
    correct = sum(r["reps"] == r["rep_count"] for r in counted)
    status = "виконано" if correct / len(counted) >= REP_COUNT_TARGET else "не виконано"
    return f"Точно пораховано: **{ratio(correct, len(counted))}**, мета ≥ {REP_COUNT_TARGET:.0%} — {status}."


def timing_line(seconds):
    if not seconds:
        return "Не міряли (запусти з `--timing 3`)."
    mean = statistics.mean(seconds)
    status = "виконано" if max(seconds) <= TIME_TARGET_S else "не виконано"
    return (f"{len(seconds)} відео: у середньому **{mean:.0f} с**, найдовше {max(seconds):.0f} с; "
            f"мета ≤ {TIME_TARGET_S} с — {status}.")


def failures_table(exercise, rows):
    """Розбіжності з розміткою + нотатка розмітника — пояснення, що на відео насправді."""
    notes = {r["video"]: r.get("note", "") for r in rows}
    lines = errors_table(exercise, rows)
    if len(lines) == 2:
        return ["Розбіжностей немає."]
    lines[0] += " нотатка розмітки |"
    lines[1] += "---|"
    for i in range(2, len(lines)):
        video = lines[i].split("|")[1].strip()
        lines[i] += f" {notes.get(video, '')} |"
    return lines


def exercise_section(name, exercise, test, train):
    everything = test + train
    found, total = detection_rate(exercise, test)
    found_all, total_all = detection_rate(exercise, everything)
    verdict_ok = sum((r["verdict"] == "bad") == bool(r["predicted"]) for r in scored(test))
    return [
        f"## {name}",
        "",
        f"Тестова вибірка: {len(test)} відео ({len(scored(test))} з упевненою розміткою), "
        f"решта: {len(train)}.",
        "",
        f"- **Повторення** (тест): {rep_count_line(test)}",
        f"- **Повторення** (усі): {rep_count_line(everything)}",
        f"- **Знайдено помилок** (тест): {ratio(found, total)}; на всіх відео: {ratio(found_all, total_all)}",
        f"- **Вердикт good/bad** (тест): {ratio(verdict_ok, len(scored(test)))}",
        "",
        "### Правила на тестовій вибірці",
        "",
        *rule_table(exercise, scored(test)),
        "",
        "### Провали на тестовій вибірці",
        "",
        *failures_table(exercise, scored(test)),
        "",
        f"Усі розбіжності на всій розмітці — у [{name}_evaluation.md]({name}_evaluation.md).",
        "",
    ]


def build_report(results, timings):
    """results: вправа → (модуль вправи, тестові рядки, навчальні рядки); timings: вправа → [с]."""
    lines = [
        "# Оцінка якості (3.4)",
        "",
        "Згенеровано `python -m tools.quality_report`. Метрики — з задачі 1.4: точність підрахунку "
        "повторень, частка знайдених помилок, час обробки.",
        "",
        "**Обмеження оцінки.** Розмітка — чернетка (`claude-draft`), її ще має підтвердити людина. "
        "Пороги налаштовано на всій розмітці, включно з тестовою частиною, тож цифри оптимістичні. "
        f"Тестова вибірка — ~{TEST_SHARE:.0%} людей, відібраних за хешем імені (одна людина — в одній вибірці).",
        "",
        "## Час обробки (analyze: MediaPipe + правила + рендер відео)",
        "",
    ]
    for name in results:
        lines.append(f"- {name}: {timing_line(timings.get(name, []))}")
    lines.append("")
    for name, (exercise, test, train) in results.items():
        lines += exercise_section(name, exercise, test, train)
    return "\n".join(lines)


def raw_videos(name, stems):
    folder = Path("data/raw") / name
    return [path for path in sorted(folder.iterdir())
            if path.suffix.lower() in VIDEO_SUFFIXES and path.stem in stems]


def time_analysis(name, videos):
    """Секунди повного analyze() на кожне відео (результат пишеться в тимчасову теку)."""
    from core.analysis import analyze

    seconds = []
    for video in videos:
        with tempfile.TemporaryDirectory() as out_dir:
            start = time.perf_counter()
            analyze(str(video), name, Path(out_dir))
            seconds.append(time.perf_counter() - start)
        print(f"  {video.name}: {seconds[-1]:.1f} с")
    return seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--timing", type=int, default=0, help="скільки відео кожної вправи заміряти")
    args = parser.parse_args()

    excluded = load_excluded()
    results, timings = {}, {}
    for name, exercise in EXERCISES.items():
        labels = load_labels(Path("data/labels") / f"{name}.csv", excluded_stems(name, excluded))
        train, test = split_rows(evaluate(exercise, labels, Path("data/processed") / name))
        results[name] = (exercise, test, train)
        if args.timing:
            print(f"Заміряю {name}…")
            timings[name] = time_analysis(name, raw_videos(name, {r["video"] for r in test})[:args.timing])

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(build_report(results, timings), encoding="utf-8")
    print(f"Збережено: {OUT_PATH}")


if __name__ == "__main__":
    main()
