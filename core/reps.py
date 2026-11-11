"""Пошук повторень і фаз за кутом суглоба (лікоть для віджимань, коліно для присідань).

Повторення — це цикл «кут великий (верх) → малий (низ) → великий». Пороги верху й низу
рахуються для кожного відео окремо з його власного діапазону кута, тож ракурс камери
й індивідуальна амплітуда не ламають підрахунок. Чи достатня амплітуда — вирішують
правила конкретної вправи, а не цей модуль.
"""
import math
from collections import namedtuple

from core.series import fill_gaps, percentile, smooth

# Межі «типового верху» й «типового низу» відео; крайні 10% відкидаємо як викиди
RANGE_LOW_PERCENTILE = 10
RANGE_HIGH_PERCENTILE = 90
# Менший розмах — людина не рухається (стоїть у планці), повторень немає
MIN_RANGE_DEGREES = 30
# Гістерезис: «низ» — нижче 30% діапазону, «верх» — вище 70%.
# Розрив між порогами не дає тремтінню кута біля одного порога рахуватися як повторення
DOWN_LEVEL = 0.3
UP_LEVEL = 0.7

# start — верхня точка перед опусканням, bottom — найнижча, end — верхня точка після підйому
Rep = namedtuple("Rep", ["start", "bottom", "end"])


def find_reps(angles):
    """Повертає список Rep з індексами кадрів; незавершені повторення на краях відео відкидаються."""
    series = smooth(fill_gaps(angles))
    low = percentile(series, RANGE_LOW_PERCENTILE)
    high = percentile(series, RANGE_HIGH_PERCENTILE)
    if math.isnan(low) or high - low < MIN_RANGE_DEGREES:
        return []
    down_threshold = low + DOWN_LEVEL * (high - low)
    up_threshold = low + UP_LEVEL * (high - low)

    reps = []
    state = "unknown"  # поки не побачили верх, повторення не починаємо
    peak = start = bottom = None
    finished = None  # (start, bottom) повторення, у якого ще уточнюється верхня точка кінця
    for i, value in enumerate(series):
        if math.isnan(value):
            continue
        if state == "unknown":
            if value > up_threshold:
                state, peak = "up", i
        elif state == "up":
            if value > series[peak]:
                peak = i
            if value < down_threshold:
                if finished is not None:
                    reps.append(Rep(*finished, peak))
                    finished = None
                state, start, bottom = "down", peak, i
        else:  # down
            if value < series[bottom]:
                bottom = i
            if value > up_threshold:
                finished = (start, bottom)
                state, peak = "up", i

    if finished is not None:
        reps.append(Rep(*finished, peak))
    return reps


def phase_per_frame(reps, frame_count):
    """Фаза кожного кадру: "down" — опускання, "up" — підйом, None — поза повтореннями."""
    phases = [None] * frame_count
    for rep in reps:
        for i in range(rep.start + 1, rep.bottom + 1):
            phases[i] = "down"
        for i in range(rep.bottom + 1, rep.end + 1):
            phases[i] = "up"
    return phases
