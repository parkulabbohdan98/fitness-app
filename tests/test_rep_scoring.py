import math

import pytest

from core.exercises import pushups, squats
from core.rep_scoring import (
    LOW_CONFIDENCE,
    MIN_CONFIDENCE,
    NO_REP_PENALTY,
    POINT_FULL_EXCESS,
    TOO_MANY_MISTAKES,
    beyond_share,
    confident_share,
    judge_rep,
    mistake_penalty,
)

FRAMES = 20


def squat_series(thigh_bottom=0.0, lean_beyond=0, neck_beyond=0):
    """Ряди одного присідання: lean_beyond / neck_beyond кадрів з 20 — за межею правила."""
    lean = [squats.LEAN_EXCESS_MAX + 10.0] * lean_beyond + [0.0] * (FRAMES - lean_beyond)
    neck = [squats.NECK_MIN - 10.0] * neck_beyond + [170.0] * (FRAMES - neck_beyond)
    return {
        "knee": [170.0 - 4 * i for i in range(FRAMES)],
        "thigh": [thigh_bottom] * FRAMES,
        "torso_lean": [0.0] * FRAMES,
        "shin_lean": [0.0] * FRAMES,
        "lean_excess": lean,
        "neck": neck,
    }


def judge_squat(series, visibilities=None):
    metrics = squats.summarize(series, FRAMES, "left")
    codes = squats.detect_mistakes(metrics)
    return judge_rep(squats, metrics, codes, series, visibilities or [1.0] * FRAMES), codes


@pytest.mark.parametrize("exercise", [squats, pushups])
def test_every_rule_has_a_weight(exercise):
    assert exercise.MISTAKE_WEIGHTS.keys() == exercise.RULES.keys()
    assert all(w.weight > 0 for w in exercise.MISTAKE_WEIGHTS.values())


def test_beyond_share_counts_known_frames_beyond_the_limit():
    rule = squats.RULES["forward_lean"]
    assert beyond_share([0.0, 30.0, 30.0, math.nan], rule) == pytest.approx(2 / 3)
    assert beyond_share([math.nan], rule) == 0.0
    assert beyond_share([100.0, 140.0], squats.RULES["head_position"]) == pytest.approx(0.5)


def test_clean_rep_is_counted():
    judgement, codes = judge_squat(squat_series())
    assert codes == []
    assert judgement.counted and judgement.reason is None and judgement.penalty == 0


def test_deep_miss_of_depth_alone_drops_the_rep():
    judgement, codes = judge_squat(squat_series(thigh_bottom=squats.THIGH_BOTTOM_MAX + POINT_FULL_EXCESS))
    assert codes == ["shallow_depth"]
    assert not judgement.counted and judgement.reason == TOO_MANY_MISTAKES


def test_small_miss_of_depth_is_counted_with_proportional_penalty():
    judgement, _ = judge_squat(squat_series(thigh_bottom=squats.THIGH_BOTTOM_MAX + 3))
    assert judgement.counted
    assert judgement.penalty == pytest.approx(3 / POINT_FULL_EXCESS)


def test_unvalidated_mistake_alone_never_drops_the_rep():
    # Нахил за межею всі 20 кадрів: вага 0.6 × 1 < 1
    judgement, codes = judge_squat(squat_series(lean_beyond=FRAMES))
    assert codes == ["forward_lean"]
    assert judgement.counted
    assert judgement.penalty == pytest.approx(squats.MISTAKE_WEIGHTS["forward_lean"].weight)


def test_mistakes_accumulate():
    # Недобір 5° (0.5) + нахил усе повторення (0.6) = 1.1 ≥ 1
    judgement, codes = judge_squat(squat_series(thigh_bottom=squats.THIGH_BOTTOM_MAX + 5, lean_beyond=FRAMES))
    assert codes == ["shallow_depth", "forward_lean"]
    assert not judgement.counted and judgement.penalty >= NO_REP_PENALTY


def test_duration_penalty_grows_with_the_share_of_the_rep():
    short, _ = judge_squat(squat_series(thigh_bottom=squats.THIGH_BOTTOM_MAX + 5, lean_beyond=2))
    long, _ = judge_squat(squat_series(thigh_bottom=squats.THIGH_BOTTOM_MAX + 5, lean_beyond=FRAMES))
    assert short.penalty < long.penalty
    assert short.counted and not long.counted


def test_pushup_hip_sag_drops_the_rep_when_it_lasts_most_of_it():
    limit = pushups.BEND_SAG_LIMIT
    for beyond, counted in ((14, False), (8, True)):  # 70% і 40% повторення
        series = {
            "elbow": [170.0 - 4 * i for i in range(FRAMES)],
            "body_line_bend": [limit + 5.0] * beyond + [0.0] * (FRAMES - beyond),
            "neck": [170.0] * FRAMES,
            "torso_lean": [80.0] * FRAMES,
        }
        metrics = pushups.summarize(series, FRAMES, "left")
        codes = pushups.detect_mistakes(metrics)
        assert "hip_sag" in codes
        judgement = judge_rep(pushups, metrics, codes, series, [1.0] * FRAMES)
        assert judgement.counted is counted
        assert mistake_penalty(pushups, metrics, ["hip_sag"], series) == pytest.approx(1.5 * beyond / FRAMES)


def test_confident_share_needs_known_angle_and_visible_points():
    angles = [100.0, 100.0, math.nan, 100.0]
    visibilities = [1.0, MIN_CONFIDENCE - 0.1, 1.0, math.nan]
    assert confident_share(angles, visibilities) == pytest.approx(0.25)
    assert confident_share([], []) == 0.0


def test_poorly_tracked_rep_is_not_counted_even_without_mistakes():
    visibilities = [1.0] * 15 + [0.6] * 5  # 75% надійних кадрів < 80%
    judgement, _ = judge_squat(squat_series(), visibilities)
    assert not judgement.counted and judgement.reason == LOW_CONFIDENCE
