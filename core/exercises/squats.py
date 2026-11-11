"""Присідання з камери збоку: повторення за кутом коліна і фази (опускання, низ, підйом).

Правил помилок техніки тут ще немає — MISTAKE_NAMES порожній, тож `python evaluate.py squats`
перевіряє лише кількість повторень (стовпець rep_count у labels/squats.csv).
API той самий, що й у core/exercises/pushups.py.
"""
import math
from collections import namedtuple

from core.exercises import common
from core.exercises.common import VIDEO_MISTAKE_SHARE, RepResult  # noqa: F401 (публічний API)
from core.geometry import joint_angle, torso_lean
from core.reps import rep_phases
from core.series import percentile

# Кут, за яким рахуються повторення: стоячи коліно ≈ 170–180°, внизу присіду ≈ 70–110°
REP_ANGLE = "knee"

# Які кадри вважати «низом» і «верхом» повторення (крайні кадри — можливі викиди трекінгу)
BOTTOM_PERCENTILE = 5
TOP_PERCENTILE = 95

MISTAKE_NAMES = {}
RULE_METRIC = {}

SquatMetrics = namedtuple("SquatMetrics", [
    "frames", "detected_ratio", "side", "knee_bottom", "knee_top", "hip_bottom", "torso_lean_max",
])

SERIES_NAMES = ("knee", "hip", "torso_lean")


def angle_series(poses, frame_size, side):
    """Ряди кутів для присідань: {назва: значення по кадрах}, NaN там, де людини немає."""
    def angles_for(pose):
        if pose is None:
            return dict.fromkeys(SERIES_NAMES, math.nan)
        return {
            "knee": joint_angle(pose, frame_size, "knee", side),
            "hip": joint_angle(pose, frame_size, "hip", side),
            "torso_lean": torso_lean(pose, frame_size, side),
        }

    per_frame = [angles_for(pose) for pose in poses]
    return {name: [angles[name] for angles in per_frame] for name in SERIES_NAMES}


def summarize(series, detected_frames, side):
    """Зводить ряди кутів одного повторення до кількох чисел."""
    frames = len(series[REP_ANGLE])
    return SquatMetrics(
        frames=frames,
        detected_ratio=detected_frames / frames if frames else 0.0,
        side=side,
        knee_bottom=percentile(series["knee"], BOTTOM_PERCENTILE),
        knee_top=percentile(series["knee"], TOP_PERCENTILE),
        hip_bottom=percentile(series["hip"], BOTTOM_PERCENTILE),
        torso_lean_max=percentile(series["torso_lean"], TOP_PERCENTILE),
    )


def detect_mistakes(metrics):
    """Правил ще немає — помилок не буває."""
    return []


def analyze_reps(series, side):
    """Знаходить повторення за кутом коліна; для кожного — метрики (помилок поки немає)."""
    return common.analyze_reps(
        series, REP_ANGLE, lambda rep_series, detected: summarize(rep_series, detected, side), detect_mistakes
    )


def phases(series, rep_results):
    """Фаза кожного кадру відео (DESCENT / BOTTOM / ASCENT з core.reps або None)."""
    return rep_phases(series[REP_ANGLE], [result.rep for result in rep_results])


def video_mistakes(rep_results, min_share=VIDEO_MISTAKE_SHARE):
    """Помилки всього відео: ті, що трапились щонайменше в min_share повторень."""
    return common.video_mistakes(rep_results, MISTAKE_NAMES, min_share)
