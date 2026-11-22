import math
from collections import namedtuple

import pytest

from core.exercises.squats import (
    LEAN_EXCESS_MAX,
    NECK_MIN,
    SERIES_NAMES,
    THIGH_BOTTOM_MAX,
    SquatMetrics,
    analyze_reps,
    angle_series,
    detect_mistakes,
    phases,
    video_mistakes,
)
from core.reps import ASCENT, BOTTOM, DESCENT

Landmark = namedtuple("Landmark", ["x", "y", "visibility"])
FRAME_SIZE = (200, 100)
PERIOD = 40  # кадрів на одне присідання в cosine_squat_series


def good_metrics(**overrides):
    """Метрики правильного присідання; overrides псують окремі показники."""
    values = dict(
        frames=100, detected_ratio=1.0, side="left",
        knee_bottom=70.0, knee_top=175.0, thigh_bottom=-5.0, lean_excess=5.0, neck=165.0,
    )
    return SquatMetrics(**{**values, **overrides})


def squat_series(reps_thigh_bottom):
    """Присідання: кут коліна 175° вгорі → 75° внизу; reps_thigh_bottom[k] — стегно внизу k-го повторення."""
    period = 30
    series = {"knee": [], "thigh": []}
    for thigh_bottom in reps_thigh_bottom:
        for i in range(period):
            depth = (1 - math.cos(2 * math.pi * i / period)) / 2  # 0 вгорі, 1 внизу
            series["knee"].append(175 - 100 * depth)
            series["thigh"].append(90 - (90 - thigh_bottom) * depth)
    series["knee"].append(175.0)
    series["thigh"].append(90.0)
    frames = len(series["knee"])
    series["lean_excess"] = [5.0] * frames
    series["neck"] = [165.0] * frames
    series["torso_lean"] = [20.0] * frames
    series["shin_lean"] = [15.0] * frames
    return series


def cosine_squat_series(count, knee_high=175.0, knee_low=85.0, lead_in=15):
    """Людина стоїть, робить count правильних присідань, стоїть (для підрахунку повторень і фаз)."""
    mid, amplitude = (knee_high + knee_low) / 2, (knee_high - knee_low) / 2
    knee = [knee_high] * lead_in
    knee += [mid + amplitude * math.cos(2 * math.pi * i / PERIOD) for i in range(count * PERIOD + 1)]
    knee += [knee_high] * lead_in
    frames = len(knee)
    # Стегно рухається разом з коліном: 90° стоячи, трохи нижче паралелі внизу
    thigh = [90 - 95 * (knee_high - k) / (knee_high - knee_low) for k in knee]
    return {
        "knee": knee,
        "thigh": thigh,
        "torso_lean": [(180 - k) / 3 for k in knee],
        "shin_lean": [(180 - k) / 3 for k in knee],
        "lean_excess": [5.0] * frames,
        "neck": [165.0] * frames,
    }


# --- detect_mistakes ---

def test_detect_mistakes_returns_empty_for_good_squat():
    assert detect_mistakes(good_metrics()) == []


def test_detect_mistakes_finds_shallow_depth():
    assert "shallow_depth" in detect_mistakes(good_metrics(thigh_bottom=THIGH_BOTTOM_MAX + 1))


def test_detect_mistakes_finds_forward_lean():
    assert "forward_lean" in detect_mistakes(good_metrics(lean_excess=LEAN_EXCESS_MAX + 1))


def test_detect_mistakes_finds_head_out_of_line():
    assert "head_position" in detect_mistakes(good_metrics(neck=NECK_MIN - 1))


def test_detect_mistakes_skips_rule_when_metric_unknown():
    assert detect_mistakes(good_metrics(thigh_bottom=math.nan, lean_excess=math.nan, neck=math.nan)) == []


# --- angle_series ---

def test_angle_series_lean_excess_is_torso_minus_shin():
    # Корпус нахилений на 45° (стегно 23 → плече 11), гомілка вертикальна (щиколотка 27 → коліно 25)
    points = {11: (0.6, 0.2), 23: (0.5, 0.4), 25: (0.5, 0.6), 27: (0.5, 0.9), 7: (0.65, 0.15)}
    pose = [Landmark(*points.get(i, (0.0, 0.0)), 1.0) for i in range(33)]
    series = angle_series([pose, None], FRAME_SIZE, "left")
    assert series["lean_excess"][0] == pytest.approx(45)
    assert math.isnan(series["lean_excess"][1])


def test_angle_series_gives_nan_when_no_person():
    series = angle_series([None, None], (640, 480), "left")
    assert set(series) == set(SERIES_NAMES)
    assert all(math.isnan(v) for values in series.values() for v in values)


# --- analyze_reps: підрахунок повторень ---

def test_analyze_reps_counts_reps_by_knee_angle():
    assert len(analyze_reps(squat_series([-5, -5, -5]), side="left")) == 3


def test_analyze_reps_counts_squats_with_standing_lead_in():
    assert len(analyze_reps(cosine_squat_series(5), "left")) == 5


def test_analyze_reps_ignores_person_just_standing():
    standing = {name: [175.0 + (1 if i % 2 else -1) for i in range(200)] for name in SERIES_NAMES}
    assert analyze_reps(standing, "left") == []


def test_analyze_reps_counts_shallow_squats():
    # Неповний присід — теж повторення; глибину оцінюють правила техніки
    assert len(analyze_reps(cosine_squat_series(4, knee_low=130), "left")) == 4


def test_rep_metrics_capture_depth():
    results = analyze_reps(cosine_squat_series(3), "right")
    for result in results:
        assert result.metrics.side == "right"
        assert result.metrics.knee_bottom < 95
        assert result.metrics.knee_top > 165
        assert result.metrics.detected_ratio == 1.0
        assert result.mistakes == []


# --- phases ---

def test_phases_split_every_rep():
    series = cosine_squat_series(3)
    results = analyze_reps(series, "left")
    per_frame = phases(series, results)
    assert len(per_frame) == len(series["knee"])
    for result in results:
        rep = result.rep
        assert per_frame[rep.start + 1] == DESCENT
        assert per_frame[rep.bottom] == BOTTOM
        assert per_frame[rep.end] == ASCENT


# --- analyze_reps / video_mistakes: правила ---

def test_analyze_reps_reports_shallow_rep_only():
    results = analyze_reps(squat_series([-5, THIGH_BOTTOM_MAX + 20, -5]), side="left")
    assert [result.mistakes for result in results] == [[], ["shallow_depth"], []]


def test_video_mistakes_needs_mistake_in_most_reps():
    shallow = THIGH_BOTTOM_MAX + 20
    assert video_mistakes(analyze_reps(squat_series([shallow, shallow, -5]), side="left")) == ["shallow_depth"]
    assert video_mistakes(analyze_reps(squat_series([shallow, -5, -5]), side="left")) == []
