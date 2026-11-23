"""Спільне для правил усіх вправ: перевірка по повтореннях і рішення для всього відео."""
import math
from collections import namedtuple

from core.reps import find_reps

# Помилка зараховується всьому відео, якщо вона є щонайменше в такій частці повторень:
# одне «шумне» повторення з десяти (збій трекінгу) не робить відео поганим
VIDEO_MISTAKE_SHARE = 0.5

# Результат для одного повторення: Rep з індексами кадрів, його метрики й коди помилок
RepResult = namedtuple("RepResult", ["rep", "metrics", "mistakes"])

# Правило помилки (docs/team/contract.md §1): metric — поле метрик повторення, series — ряд кутів, з якого
# її рахують, direction — MAX (помилка, якщо metric > limit) або MIN (помилка, якщо metric < limit)
Rule = namedtuple("Rule", ["metric", "series", "direction", "limit"])
MAX, MIN = "max", "min"


def rule_excess(rule, value):
    """На скільки градусів value вийшло за межу правила: > 0 — помилка, ≤ 0 — ні, NaN — невідомо."""
    return value - rule.limit if rule.direction == MAX else rule.limit - value


def detect_mistakes(metrics, rules):
    """Коди помилок у порядку rules; правило пропускається, якщо його метрика невідома (NaN)."""
    # Порівняння з NaN завжди False, тож невідома метрика помилки не дає
    return [code for code, rule in rules.items() if rule_excess(rule, getattr(metrics, rule.metric)) > 0]


def analyze_reps(series, rep_angle, summarize, detect_mistakes):
    """Шукає повторення за рядом series[rep_angle] і перевіряє правила окремо для кожного.

    summarize(rep_series, detected_frames) -> метрики повторення,
    detect_mistakes(metrics) -> список кодів помилок.
    """
    results = []
    for rep in find_reps(series[rep_angle]):
        rep_series = {name: values[rep.start:rep.end + 1] for name, values in series.items()}
        detected = sum(not math.isnan(v) for v in rep_series[rep_angle])
        metrics = summarize(rep_series, detected)
        results.append(RepResult(rep, metrics, detect_mistakes(metrics)))
    return results


def mistake_shares(rep_results):
    """{код помилки: частка повторень, де вона є}."""
    if not rep_results:
        return {}
    shares = {}
    for result in rep_results:
        for code in result.mistakes:
            shares[code] = shares.get(code, 0) + 1 / len(rep_results)
    return shares


def video_mistakes(rep_results, mistake_codes, min_share=VIDEO_MISTAKE_SHARE):
    """Помилки всього відео: ті, що трапились щонайменше в min_share повторень (у порядку mistake_codes)."""
    shares = mistake_shares(rep_results)
    return [code for code in mistake_codes if shares.get(code, 0) >= min_share - 1e-9]
