import math

from core.exercises.squats import (
    MISTAKE_NAMES,
    SERIES_NAMES,
    analyze_reps,
    angle_series,
    phases,
    video_mistakes,
)
from core.reps import ASCENT, BOTTOM, DESCENT

PERIOD = 40  # кадрів на одне присідання


def squat_series(count, knee_high=175.0, knee_low=85.0, lead_in=15):
    """Ряди кутів: людина стоїть, робить count присідань, стоїть."""
    mid, amplitude = (knee_high + knee_low) / 2, (knee_high - knee_low) / 2
    knee = [knee_high] * lead_in
    knee += [mid + amplitude * math.cos(2 * math.pi * i / PERIOD) for i in range(count * PERIOD + 1)]
    knee += [knee_high] * lead_in
    # Кут у кульшовому суглобі й нахил корпусу рухаються разом з коліном
    hip = [k - 10 for k in knee]
    lean = [(180 - k) / 3 for k in knee]
    return {"knee": knee, "hip": hip, "torso_lean": lean}


def test_analyze_reps_counts_squats_by_knee_angle():
    assert len(analyze_reps(squat_series(5), "left")) == 5


def test_analyze_reps_ignores_person_just_standing():
    standing = {name: [175.0 + (1 if i % 2 else -1) for i in range(200)] for name in SERIES_NAMES}
    assert analyze_reps(standing, "left") == []


def test_analyze_reps_counts_shallow_squats():
    # Неповний присід — теж повторення; глибину оцінюватимуть правила техніки
    assert len(analyze_reps(squat_series(4, knee_low=130), "left")) == 4


def test_rep_metrics_capture_depth():
    results = analyze_reps(squat_series(3), "right")
    for result in results:
        assert result.metrics.side == "right"
        assert result.metrics.knee_bottom < 95
        assert result.metrics.knee_top > 165
        assert result.metrics.detected_ratio == 1.0
        assert result.mistakes == []


def test_phases_split_every_rep():
    series = squat_series(3)
    results = analyze_reps(series, "left")
    per_frame = phases(series, results)
    assert len(per_frame) == len(series["knee"])
    for result in results:
        rep = result.rep
        assert per_frame[rep.start + 1] == DESCENT
        assert per_frame[rep.bottom] == BOTTOM
        assert per_frame[rep.end] == ASCENT


def test_video_mistakes_empty_while_no_rules():
    assert MISTAKE_NAMES == {}
    assert video_mistakes(analyze_reps(squat_series(3), "left")) == []


def test_angle_series_gives_nan_when_no_person():
    series = angle_series([None, None], (640, 480), "left")
    assert set(series) == set(SERIES_NAMES)
    assert all(math.isnan(v) for values in series.values() for v in values)
