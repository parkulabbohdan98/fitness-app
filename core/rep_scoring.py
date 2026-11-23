"""Чи зарахувати повторення в живому режимі: ваги помилок, їхня тривалість і впевненість трекінгу.

Повторення не зараховується, якщо:
- людину погано видно: ключові точки впевнено видно (visibility ≥ MIN_CONFIDENCE) і кут відомий
  менш ніж у MIN_CONFIDENT_SHARE кадрів повторення — тоді й метрикам довіряти не можна;
- сума штрафів за помилки ≥ NO_REP_PENALTY. Штраф помилки = вага × тяжкість (0…1):
  - помилка моменту (POINT: глибина внизу, випрямлення вгорі) — тяжкість росте з амплітудою:
    недобір на POINT_FULL_EXCESS градусів і більше — 1;
  - помилка пози (DURATION: таз, нахил, голова) — тяжкість = частка кадрів повторення за межею.
  Тож одна важка помилка «знімає» повторення, а кілька легших накопичуються.

Ваги — MISTAKE_WEIGHTS у модулі вправи, поруч із порогами. Помилки, що не пройшли перевірку на
розмітці, мають малу вагу: вони озвучуються, але самі повторення не знімають.
"""
import math
from collections import namedtuple

from core.exercises.common import MAX, rule_excess

POINT, DURATION = "point", "duration"
MistakeWeight = namedtuple("MistakeWeight", ["weight", "kind"])

# Сума штрафів, з якої повторення не зараховується
NO_REP_PENALTY = 1.0
# Помилка моменту з таким недобором (градуси) — повна тяжкість 1; менший недобір — пропорційно
POINT_FULL_EXCESS = 10.0
# Впевненість MediaPipe (visibility) ключових точок, з якої кадр вважаємо надійним
MIN_CONFIDENCE = 0.7
# Частка надійних кадрів, без якої повторення не зараховується
MIN_CONFIDENT_SHARE = 0.8

LOW_CONFIDENCE, TOO_MANY_MISTAKES = "low_confidence", "mistakes"

# Впевненість помилки в JSON аналізу: помилка з таким перевищенням межі (градуси або %) і більшим —
# «точно за межею»; ледь за межею — сумнівна (шум точок дає кілька градусів)
MARGIN_FULL_EXCESS = 5.0

RepJudgement = namedtuple("RepJudgement", ["counted", "reason", "penalty", "confident_share"])


def beyond_share(values, rule):
    """Частка кадрів з відомим значенням, де ряд за межею правила; без значень — 0."""
    known = [v for v in values if not math.isnan(v)]
    if not known:
        return 0.0
    if rule.direction == MAX:
        return sum(v > rule.limit for v in known) / len(known)
    return sum(v < rule.limit for v in known) / len(known)


def mistake_severity(rule, weight, value, rep_series):
    """Тяжкість помилки в повторенні, 0…1 (див. докстрінг модуля)."""
    if weight.kind == POINT:
        excess = rule_excess(rule, value)
        return min(max(excess, 0.0) / POINT_FULL_EXCESS, 1.0)
    return beyond_share(rep_series[rule.series], rule)


def mistake_penalty(exercise, metrics, codes, rep_series):
    """Сума штрафів за помилки повторення (codes — з detect_mistakes)."""
    total = 0.0
    for code in codes:
        rule = exercise.RULES[code]
        weight = exercise.MISTAKE_WEIGHTS[code]
        total += weight.weight * mistake_severity(rule, weight, getattr(metrics, rule.metric), rep_series)
    return total


def confident_share(angles, visibilities):
    """Частка кадрів, де кут відомий і ключові точки видно з visibility ≥ MIN_CONFIDENCE."""
    if not angles:
        return 0.0
    good = sum(
        not math.isnan(angle) and not math.isnan(vis) and vis >= MIN_CONFIDENCE
        for angle, vis in zip(angles, visibilities)
    )
    return good / len(angles)


def mistake_confidence(exercise, code, excess, angles, visibilities):
    """Наскільки вірити помилці, 0…1: надійність трекінгу × запас за межею × надійність правила.

    angles, visibilities — ряд кута повторення й найменша visibility ключових точок по його кадрах.
    """
    tracking = confident_share(angles, visibilities)
    margin = min(max(excess, 0.0) / MARGIN_FULL_EXCESS, 1.0)
    return tracking * margin * exercise.RULE_RELIABILITY[code]


def judge_rep(exercise, metrics, codes, rep_series, visibilities):
    """Вердикт для одного повторення: зараховано чи ні, чому, штраф і частка надійних кадрів."""
    share = confident_share(rep_series[exercise.REP_ANGLE], visibilities)
    if share < MIN_CONFIDENT_SHARE:
        return RepJudgement(False, LOW_CONFIDENCE, 0.0, share)
    penalty = mistake_penalty(exercise, metrics, codes, rep_series)
    if penalty >= NO_REP_PENALTY - 1e-9:
        return RepJudgement(False, TOO_MANY_MISTAKES, penalty, share)
    return RepJudgement(True, None, penalty, share)
