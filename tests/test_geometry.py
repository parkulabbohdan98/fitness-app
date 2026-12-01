import math
from collections import namedtuple

import pytest

from core.geometry import (
    angle_between,
    angle_from_vertical,
    body_line_bend,
    is_side_view,
    joint_angle,
    pick_side,
    shin_lean,
    side_view_share,
    thigh_angle,
    to_pixels,
    torso_lean,
)

Landmark = namedtuple("Landmark", ["x", "y", "visibility"])

FRAME_SIZE = (200, 100)


def make_pose(points, visibility=1.0):
    """Скелет із 33 точок: задані індекси отримують координати з points, решта — (0, 0)."""
    return [
        Landmark(*points.get(i, (0.0, 0.0)), visibility)
        for i in range(33)
    ]


# --- angle_between ---

def test_angle_between_returns_90_for_right_angle():
    assert angle_between((0, 1), (0, 0), (1, 0)) == pytest.approx(90)


def test_angle_between_returns_180_for_straight_line():
    assert angle_between((-1, 0), (0, 0), (1, 0)) == pytest.approx(180)


def test_angle_between_returns_0_when_segments_overlap():
    assert angle_between((1, 0), (0, 0), (2, 0)) == pytest.approx(0)


def test_angle_between_returns_45():
    assert angle_between((1, 0), (0, 0), (1, 1)) == pytest.approx(45)


def test_angle_between_does_not_depend_on_segment_length():
    assert angle_between((0, 5), (0, 0), (100, 0)) == pytest.approx(90)


def test_angle_between_returns_nan_when_points_coincide():
    assert math.isnan(angle_between((0, 0), (0, 0), (1, 0)))


# --- angle_from_vertical ---

def test_angle_from_vertical_returns_0_for_upright_segment():
    # y у кадрі росте вниз: top вище за bottom
    assert angle_from_vertical((0, 10), (0, 0)) == pytest.approx(0)


def test_angle_from_vertical_returns_90_for_horizontal_segment():
    assert angle_from_vertical((0, 0), (10, 0)) == pytest.approx(90)


def test_angle_from_vertical_ignores_lean_direction():
    assert angle_from_vertical((0, 10), (10, 0)) == pytest.approx(45)
    assert angle_from_vertical((10, 10), (0, 0)) == pytest.approx(45)


def test_angle_from_vertical_returns_nan_for_zero_length_segment():
    assert math.isnan(angle_from_vertical((3, 3), (3, 3)))


# --- to_pixels і пропорції кадру ---

def test_to_pixels_scales_by_frame_size():
    assert to_pixels(Landmark(0.5, 0.25, 1.0), FRAME_SIZE) == (100, 25)


def test_joint_angle_is_computed_in_pixels_not_normalized_coords():
    # Плече прямо над ліктем, зап'ястя по діагоналі: у пікселях 200x100 це 45°,
    # а в нормованих координатах вийшло б ~26.6°
    pose = make_pose({11: (0.5, 0.0), 13: (0.5, 0.5), 15: (0.75, 0.0)})
    assert joint_angle(pose, FRAME_SIZE, "elbow", "left") == pytest.approx(45)


# --- joint_angle ---

def test_joint_angle_straight_knee_is_180():
    pose = make_pose({24: (0.5, 0.2), 26: (0.5, 0.5), 28: (0.5, 0.8)})
    assert joint_angle(pose, FRAME_SIZE, "knee", "right") == pytest.approx(180)


def test_joint_angle_returns_nan_when_landmark_not_visible():
    pose = make_pose({23: (0.5, 0.2), 25: (0.5, 0.5), 27: (0.5, 0.8)}, visibility=0.1)
    assert math.isnan(joint_angle(pose, FRAME_SIZE, "knee", "left"))


# --- torso_lean ---

def test_torso_lean_is_0_when_standing():
    pose = make_pose({11: (0.5, 0.2), 23: (0.5, 0.6)})
    assert torso_lean(pose, FRAME_SIZE, "left") == pytest.approx(0)


def test_torso_lean_is_90_when_lying():
    pose = make_pose({12: (0.2, 0.5), 24: (0.6, 0.5)})
    assert torso_lean(pose, FRAME_SIZE, "right") == pytest.approx(90)


# --- body_line_bend ---
# Права сторона: плече 12, стегно 24, щиколотка 28. Кадр 200x100.

def test_body_line_bend_is_0_for_straight_plank():
    pose = make_pose({12: (0.2, 0.5), 24: (0.5, 0.5), 28: (0.8, 0.5)})
    assert body_line_bend(pose, FRAME_SIZE, "right") == pytest.approx(0)


def test_body_line_bend_is_positive_when_hips_sag():
    # Стегно на 10 px нижче лінії, до плеча й щиколотки по 60 px: 2*atan(10/60) ≈ 18.9°
    pose = make_pose({12: (0.2, 0.5), 24: (0.5, 0.6), 28: (0.8, 0.5)})
    expected = 2 * math.degrees(math.atan(10 / 60))
    assert body_line_bend(pose, FRAME_SIZE, "right") == pytest.approx(expected)


def test_body_line_bend_is_negative_when_hips_pike_up():
    pose = make_pose({12: (0.2, 0.5), 24: (0.5, 0.4), 28: (0.8, 0.5)})
    assert body_line_bend(pose, FRAME_SIZE, "right") < 0


def test_body_line_bend_sign_does_not_depend_on_facing_direction():
    # Голова справа, ноги зліва — провисання все одно додатне
    pose = make_pose({12: (0.8, 0.5), 24: (0.5, 0.6), 28: (0.2, 0.5)})
    assert body_line_bend(pose, FRAME_SIZE, "right") > 0


def test_body_line_bend_returns_nan_when_landmark_not_visible():
    pose = make_pose({12: (0.2, 0.5), 24: (0.5, 0.6), 28: (0.8, 0.5)}, visibility=0.1)
    assert math.isnan(body_line_bend(pose, FRAME_SIZE, "right"))


def test_body_line_bend_falls_back_to_knee_when_ankle_out_of_frame():
    # Щиколотка (28) поза кадром, коліно (26) видно: стегно провисає відносно лінії плече–коліно
    points = {12: (0.2, 0.5), 24: (0.5, 0.6), 26: (0.8, 0.5), 28: (1.1, 0.5)}
    pose = [
        Landmark(*points.get(i, (0.0, 0.0)), 0.1 if i == 28 else 1.0)
        for i in range(33)
    ]
    assert body_line_bend(pose, FRAME_SIZE, "right") > 0


# --- thigh_angle ---
# Ліва сторона: стегно 23, коліно 25. Кадр 200x100.

def test_thigh_angle_is_90_when_standing():
    pose = make_pose({23: (0.5, 0.4), 25: (0.5, 0.6)})
    assert thigh_angle(pose, FRAME_SIZE, "left") == pytest.approx(90)


def test_thigh_angle_is_0_when_thigh_parallel_to_floor():
    pose = make_pose({23: (0.4, 0.6), 25: (0.6, 0.6)})
    assert thigh_angle(pose, FRAME_SIZE, "left") == pytest.approx(0)


def test_thigh_angle_is_negative_below_parallel():
    # Стегно на 5 px нижче коліна, по горизонталі 40 px: atan(5/40) ≈ 7.1°
    pose = make_pose({23: (0.4, 0.65), 25: (0.6, 0.6)})
    assert thigh_angle(pose, FRAME_SIZE, "left") == pytest.approx(-math.degrees(math.atan(5 / 40)))


def test_thigh_angle_does_not_depend_on_facing_direction():
    facing_right = make_pose({23: (0.4, 0.55), 25: (0.6, 0.6)})
    facing_left = make_pose({23: (0.6, 0.55), 25: (0.4, 0.6)})
    assert thigh_angle(facing_right, FRAME_SIZE, "left") == pytest.approx(
        thigh_angle(facing_left, FRAME_SIZE, "left")
    )


def test_thigh_angle_returns_nan_when_not_visible():
    pose = make_pose({23: (0.4, 0.6), 25: (0.6, 0.6)}, visibility=0.1)
    assert math.isnan(thigh_angle(pose, FRAME_SIZE, "left"))


# --- shin_lean ---

def test_shin_lean_is_0_for_vertical_shin():
    pose = make_pose({25: (0.5, 0.5), 27: (0.5, 0.9)})
    assert shin_lean(pose, FRAME_SIZE, "left") == pytest.approx(0)


def test_shin_lean_measures_knee_travel_forward():
    # Коліно на 20 px попереду щиколотки й на 20 px вище: 45°
    pose = make_pose({25: (0.6, 0.7), 27: (0.5, 0.9)})
    assert shin_lean(pose, FRAME_SIZE, "left") == pytest.approx(45)


# --- pick_side ---

def test_pick_side_chooses_better_visible_side():
    right_side = {8, 12, 14, 16, 24, 26, 28}
    pose = [Landmark(0, 0, 0.9 if i in right_side else 0.2) for i in range(33)]
    assert pick_side(pose) == "right"


# --- is_side_view / side_view_share: ракурс камери ---

def side_pose():
    """Збоку: плечі (11, 12) і стегна (23, 24) майже в одній точці, торс вертикальний."""
    return make_pose({11: (0.50, 0.20), 12: (0.51, 0.20), 23: (0.50, 0.60), 24: (0.51, 0.60)})


def front_pose():
    """Анфас: між плечима ~ ширина плечей, порівнянна з довжиною торсу."""
    return make_pose({11: (0.40, 0.20), 12: (0.60, 0.20), 23: (0.43, 0.60), 24: (0.57, 0.60)})


def test_is_side_view_true_when_shoulders_overlap():
    assert is_side_view(side_pose(), FRAME_SIZE)


def test_is_side_view_false_for_front_camera():
    assert not is_side_view(front_pose(), FRAME_SIZE)


def test_side_view_share_ignores_frames_without_person():
    poses = [side_pose(), None, front_pose(), side_pose(), None]
    assert side_view_share(poses, FRAME_SIZE) == pytest.approx(2 / 3)
    assert math.isnan(side_view_share([None, None], FRAME_SIZE))
