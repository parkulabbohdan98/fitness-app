import math

import pytest

from core.exercises import pushups, squats
from core.exercises.common import FRAMELESS_SERIES, MAX, MIN, Rule, detect_mistakes, rule_excess
from core.geometry import SIDE_LANDMARKS

EXERCISES = [pushups, squats]
METRICS = {pushups: pushups.PushupMetrics, squats: squats.SquatMetrics}


# --- rule_excess / detect_mistakes ---

def test_rule_excess_for_max_rule_is_value_above_limit():
    assert rule_excess(Rule("m", "s", MAX, 10), 19.0) == pytest.approx(9.0)
    assert rule_excess(Rule("m", "s", MAX, 10), 4.0) < 0


def test_rule_excess_for_min_rule_is_value_below_limit():
    assert rule_excess(Rule("m", "s", MIN, 145), 139.0) == pytest.approx(6.0)
    assert rule_excess(Rule("m", "s", MIN, -10), -14.0) == pytest.approx(4.0)


def test_rule_excess_is_nan_when_metric_unknown():
    assert math.isnan(rule_excess(Rule("m", "s", MAX, 10), math.nan))


def test_value_exactly_at_limit_is_not_a_mistake():
    metrics = squats.SquatMetrics(
        frames=10, detected_ratio=1.0, side="left", knee_bottom=70.0, knee_top=175.0,
        thigh_bottom=squats.THIGH_BOTTOM_MAX, lean_excess=squats.LEAN_EXCESS_MAX, neck=squats.NECK_MIN,
    )
    assert detect_mistakes(metrics, squats.RULES) == []


# --- метадані кожної вправи (docs/team/contract.md §1) ---

@pytest.mark.parametrize("exercise", EXERCISES, ids=lambda e: e.__name__)
def test_rules_tips_cues_and_joints_cover_every_mistake_in_the_same_order(exercise):
    codes = list(exercise.MISTAKE_NAMES)
    assert list(exercise.RULES) == codes
    assert list(exercise.MISTAKE_TIPS) == codes
    assert list(exercise.MISTAKE_CUES) == codes
    assert list(exercise.MISTAKE_JOINTS) == codes


@pytest.mark.parametrize("exercise", EXERCISES, ids=lambda e: e.__name__)
def test_rules_point_to_existing_metrics_and_series(exercise):
    fields = METRICS[exercise]._fields
    for code, rule in exercise.RULES.items():
        assert rule.metric in fields, code
        # Темп порівнює повторення між собою — ряду по кадрах у нього немає
        assert rule.series in exercise.SERIES_NAMES or rule.series in FRAMELESS_SERIES, code
        assert rule.direction in (MAX, MIN), code
        assert exercise.RULE_METRIC[code] == rule.metric


@pytest.mark.parametrize("exercise", EXERCISES, ids=lambda e: e.__name__)
def test_mistake_joints_are_known_body_points(exercise):
    known = set(SIDE_LANDMARKS["left"])
    for code, joints in exercise.MISTAKE_JOINTS.items():
        # Правило без ряду по кадрах (темп) нічого не підсвічує; решта — щонайменше відрізок
        expected_min = 0 if exercise.RULES[code].series in FRAMELESS_SERIES else 2
        assert len(joints) >= expected_min, code
        assert set(joints) <= known, code


@pytest.mark.parametrize("exercise", EXERCISES, ids=lambda e: e.__name__)
def test_rule_metadata_covers_every_rule(exercise):
    assert exercise.RULE_RELIABILITY.keys() == exercise.RULES.keys()
    assert all(0 < value <= 1 for value in exercise.RULE_RELIABILITY.values())
    assert set(exercise.RULE_UNITS) <= set(exercise.RULES)
    assert set(exercise.KEY_POINTS) <= set(SIDE_LANDMARKS["left"])


@pytest.mark.parametrize("exercise", EXERCISES, ids=lambda e: e.__name__)
def test_rep_angle_is_a_series(exercise):
    assert exercise.REP_ANGLE in exercise.SERIES_NAMES


@pytest.mark.parametrize("exercise", EXERCISES, ids=lambda e: e.__name__)
def test_cues_are_short_and_tips_are_sentences(exercise):
    for code in exercise.MISTAKE_NAMES:
        assert len(exercise.MISTAKE_CUES[code].split()) <= 4, code
        assert exercise.MISTAKE_TIPS[code].endswith("."), code


def test_pushup_limits_match_threshold_constants():
    rules = pushups.RULES
    assert rules["shallow_bottom"] == Rule("elbow_bottom", "elbow", MAX, pushups.ELBOW_BOTTOM_MAX)
    assert rules["no_lockout"] == Rule("elbow_top", "elbow", MIN, pushups.ELBOW_TOP_MIN)
    assert rules["hip_sag"] == Rule("bend_sag", "body_line_bend", MAX, pushups.BEND_SAG_LIMIT)
    assert rules["hip_pike"] == Rule("bend_pike", "body_line_bend", MIN, -pushups.BEND_PIKE_LIMIT)
    assert rules["head_position"] == Rule("neck", "neck", MIN, pushups.NECK_MIN)


def test_squat_limits_match_threshold_constants():
    rules = squats.RULES
    assert rules["shallow_depth"] == Rule("thigh_bottom", "thigh", MAX, squats.THIGH_BOTTOM_MAX)
    assert rules["forward_lean"] == Rule("lean_excess", "lean_excess", MAX, squats.LEAN_EXCESS_MAX)
    assert rules["head_position"] == Rule("neck", "neck", MIN, squats.NECK_MIN)
