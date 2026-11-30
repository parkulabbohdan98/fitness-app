"""Спільне для правил усіх вправ: перевірка по повтореннях і рішення для всього відео."""
import math
from collections import namedtuple
from statistics import median

from core.reps import find_reps

# Помилка зараховується всьому відео, якщо вона є щонайменше в такій частці повторень:
# одне «шумне» повторення з десяти (збій трекінгу) не робить відео поганим
VIDEO_MISTAKE_SHARE = 0.5
# Темп оцінюємо, лише коли є з чим порівнювати: з 1–2 повтореннями медіана нічого не каже
MIN_TEMPO_REPS = 3
# «Ряд» правил, що порівнюють повторення між собою: по кадрах його немає (графіка й worst-кадру теж),
# на відео нічого не підсвічується
TEMPO_SERIES = "tempo"
FRAMELESS_SERIES = (TEMPO_SERIES,)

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


def rep_duration_deviation(rep_results):
    """Відхилення тривалості кожного повторення від медіани підходу, у %; NaN, якщо повторень замало."""
    durations = [result.rep.end - result.rep.start for result in rep_results]
    if len(durations) < MIN_TEMPO_REPS:
        return [math.nan] * len(durations)
    typical = median(durations)
    if typical <= 0:
        return [math.nan] * len(durations)
    return [abs(duration - typical) / typical * 100 for duration in durations]


def with_tempo(rep_results, detect_mistakes, field="tempo_dev"):
    """Дописує в метрики кожного повторення відхилення темпу (поле field) і перевіряє правила заново.

    Темп — властивість підходу, а не одного повторення, тому рахується після пошуку всіх повторень.
    """
    deviations = rep_duration_deviation(rep_results)
    updated = []
    for result, deviation in zip(rep_results, deviations):
        metrics = result.metrics._replace(**{field: deviation})
        updated.append(RepResult(result.rep, metrics, detect_mistakes(metrics)))
    return updated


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
