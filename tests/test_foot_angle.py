import math

import pytest

from core.exercises import squats
from core.geometry import FOOT_LANDMARKS, foot_angle, key_visibility
from core.smoothing import Landmark

FRAME = (1000, 1000)


def pose_with_foot(heel, toe, visibility=1.0):
    pose = [Landmark(0.5, 0.5, 0.0, 1.0) for _ in range(33)]
    for side in ("left", "right"):
        pose[FOOT_LANDMARKS[side]["heel"]] = Landmark(*heel, 0.0, visibility)
        pose[FOOT_LANDMARKS[side]["toe"]] = Landmark(*toe, 0.0, visibility)
    return pose


def test_flat_foot_is_zero_degrees():
    assert foot_angle(pose_with_foot((0.40, 0.90), (0.50, 0.90)), FRAME, "left") == pytest.approx(0)


def test_raised_heel_is_positive_whichever_way_the_person_faces():
    # П'ята вище носка (менший y) — кут > 0 незалежно від того, куди дивиться людина
    right = foot_angle(pose_with_foot((0.40, 0.85), (0.50, 0.90)), FRAME, "left")
    left = foot_angle(pose_with_foot((0.60, 0.85), (0.50, 0.90)), FRAME, "left")
    assert right == pytest.approx(left) == pytest.approx(math.degrees(math.atan2(50, 100)))


def test_invisible_foot_gives_nan():
    assert math.isnan(foot_angle(pose_with_foot((0.4, 0.9), (0.5, 0.9), visibility=0.2), FRAME, "left"))


def test_key_visibility_is_the_weakest_point():
    pose = pose_with_foot((0.4, 0.9), (0.5, 0.9))
    pose[25] = Landmark(0.5, 0.5, 0.0, 0.3)  # ліве коліно
    assert key_visibility(pose, "left", squats.KEY_POINTS) == pytest.approx(0.3)
    assert math.isnan(key_visibility(None, "left", squats.KEY_POINTS))


def test_heel_lift_is_relative_to_standing_pose():
    # Камера нахилена: стоячи стопа вже «під кутом» 10°; у присіді п'ята піднялась ще на ~15°
    tilt = pose_with_foot((0.40, 0.90 - 0.1 * math.tan(math.radians(10))), (0.50, 0.90))
    lifted = pose_with_foot((0.40, 0.90 - 0.1 * math.tan(math.radians(25))), (0.50, 0.90))
    knee = [175.0, 175.0, 90.0, 175.0]
    lift = squats.heel_lift_series([tilt, tilt, lifted, tilt], FRAME, "left", knee)
    assert lift[0] == pytest.approx(0, abs=1e-6)
    assert lift[2] == pytest.approx(15, abs=0.1)


def test_heel_lift_without_standing_frames_is_unknown():
    pose = pose_with_foot((0.4, 0.85), (0.5, 0.9))
    assert all(math.isnan(v) for v in squats.heel_lift_series([pose], FRAME, "left", [90.0]))


def test_heel_lift_rule_fires_above_limit():
    metrics = squats.SquatMetrics(
        frames=30, detected_ratio=1.0, side="left", knee_bottom=80, knee_top=175, thigh_bottom=0,
        lean_excess=0, neck=170, heel_lift=squats.HEEL_LIFT_MAX + 5,
    )
    assert squats.detect_mistakes(metrics) == ["heel_lift"]
