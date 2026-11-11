import math

import pytest

from core.exercises.pushups import (
    BEND_PIKE_LIMIT,
    BEND_SAG_LIMIT,
    ELBOW_BOTTOM_MAX,
    ELBOW_TOP_MIN,
    NECK_MIN,
    MIN_PLANK_TORSO_LEAN,
    PushupMetrics,
    analyze_reps,
    detect_mistakes,
    is_usable,
    video_mistakes,
    percentile,
    summarize,
)


def good_metrics(**overrides):
    """Метрики правильного віджимання; overrides псують окремі показники."""
    values = dict(
        frames=100,
        detected_ratio=1.0,
        side="left",
        torso_lean=80.0,
        elbow_bottom=80.0,
        elbow_top=170.0,
        bend_sag=5.0,
        bend_pike=-5.0,
        neck=165.0,
    )
    return PushupMetrics(**{**values, **overrides})


# --- percentile ---

def test_percentile_ignores_nan():
    assert percentile([1, math.nan, 3], 50) == pytest.approx(2)


def test_percentile_returns_nan_for_empty_or_all_nan():
    assert math.isnan(percentile([], 50))
    assert math.isnan(percentile([math.nan, math.nan], 50))


# --- detect_mistakes ---

def test_detect_mistakes_returns_empty_for_good_pushup():
    assert detect_mistakes(good_metrics()) == []


def test_detect_mistakes_finds_shallow_bottom():
    assert "shallow_bottom" in detect_mistakes(good_metrics(elbow_bottom=ELBOW_BOTTOM_MAX + 1))


def test_detect_mistakes_finds_arms_not_locked_out():
    assert "no_lockout" in detect_mistakes(good_metrics(elbow_top=ELBOW_TOP_MIN - 1))


def test_detect_mistakes_finds_hip_sag():
    assert "hip_sag" in detect_mistakes(good_metrics(bend_sag=BEND_SAG_LIMIT + 1))


def test_detect_mistakes_finds_hip_pike():
    assert "hip_pike" in detect_mistakes(good_metrics(bend_pike=-BEND_PIKE_LIMIT - 1))


def test_detect_mistakes_finds_head_out_of_line():
    assert "head_position" in detect_mistakes(good_metrics(neck=NECK_MIN - 1))


def test_detect_mistakes_skips_rule_when_metric_unknown():
    assert detect_mistakes(good_metrics(elbow_bottom=math.nan, neck=math.nan)) == []


# --- is_usable ---

def test_is_usable_accepts_side_view_plank():
    assert is_usable(good_metrics())


def test_is_usable_rejects_standing_person_or_front_view():
    assert not is_usable(good_metrics(torso_lean=MIN_PLANK_TORSO_LEAN - 1))


def test_is_usable_rejects_video_where_person_mostly_not_detected():
    assert not is_usable(good_metrics(detected_ratio=0.2))


# --- analyze_reps ---

def pushup_series(reps_bend):
    """Віджимання з len(reps_bend) повторень; reps_bend[k] — згин тіла в k-му повторенні."""
    period = 30
    elbow, bend = [], []
    for rep_bend in reps_bend:
        for i in range(period):
            elbow.append(120 + 50 * math.cos(2 * math.pi * i / period))  # 170° вгорі, 70° внизу
            bend.append(rep_bend)
    elbow.append(170.0)
    bend.append(reps_bend[-1])
    frames = len(elbow)
    return {"elbow": elbow, "body_line_bend": bend, "neck": [165.0] * frames, "torso_lean": [80.0] * frames}


def test_analyze_reps_finds_each_rep():
    results = analyze_reps(pushup_series([0, 0, 0]), side="left")
    assert len(results) == 3


def test_analyze_reps_reports_mistake_only_in_the_rep_where_it_happened():
    results = analyze_reps(pushup_series([0, BEND_SAG_LIMIT + 10, 0]), side="left")
    assert [result.mistakes for result in results] == [[], ["hip_sag"], []]


# --- video_mistakes ---

def test_video_mistakes_keeps_mistake_seen_in_most_reps():
    results = analyze_reps(pushup_series([BEND_SAG_LIMIT + 10] * 3 + [0]), side="left")
    assert video_mistakes(results) == ["hip_sag"]


def test_video_mistakes_ignores_mistake_seen_in_single_noisy_rep():
    results = analyze_reps(pushup_series([0, BEND_SAG_LIMIT + 10, 0, 0]), side="left")
    assert video_mistakes(results) == []


def test_video_mistakes_is_empty_without_reps():
    assert video_mistakes([]) == []


# --- summarize ---

def test_summarize_counts_detected_frames_and_handles_missing_pose():
    series = {
        "elbow": [90.0, math.nan, 170.0, 80.0],
        "body_line_bend": [0.0, math.nan, 2.0, -2.0],
        "neck": [160.0, math.nan, 160.0, 160.0],
        "torso_lean": [80.0, math.nan, 80.0, 80.0],
    }
    metrics = summarize(series, detected_frames=3, side="right")
    assert metrics.frames == 4
    assert metrics.detected_ratio == pytest.approx(0.75)
    assert metrics.side == "right"
    assert metrics.neck == pytest.approx(160)
    assert metrics.elbow_bottom < 90 < metrics.elbow_top
