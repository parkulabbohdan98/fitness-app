"""Присідання з камери збоку: повторення за кутом коліна, фази (опускання, низ, підйом)
і правила помилок техніки (таска 3.1).

Критерії техніки — kryterii_tekhniky.xlsx, аркуш «Присідання». Пороги — стартові значення,
їх перевірка й обґрунтування — docs/squats_rules.md і `python evaluate.py squats`.
API той самий, що й у core/exercises/pushups.py.
"""
import math
from collections import namedtuple

from core.exercises import common
from core.exercises.common import VIDEO_MISTAKE_SHARE, RepResult  # noqa: F401 (публічний API)
from core.geometry import joint_angle, shin_lean, thigh_angle, torso_lean
from core.reps import rep_phases
from core.series import percentile

# Кут, за яким рахуються повторення: стоячи коліно ≈ 170–180°, внизу присіду ≈ 70–110°
REP_ANGLE = "knee"

# --- Пороги (градуси) ---
# Недостатня глибина: «стегна щонайменше паралельно підлозі» = нахил стегна ≤ 0°.
# Точка стегна в MediaPipe — центр суглоба, вона вища за складку стегна, тому невеликий запас
THIGH_BOTTOM_MAX = 10
# Надмірний нахил: «кут спини приблизно паралельний гомілкам» — корпус нахилений від вертикалі
# не більше, ніж гомілка. Помилка — коли корпус нахилений набагато сильніше
LEAN_EXCESS_MAX = 20
# Голова не на лінії зі спиною: кут вухо–плече–стегно (пряма шия ≈ 180°)
NECK_MIN = 145

# --- Які кадри вважати «низом», «верхом» і «найгіршим моментом» ---
# (крайні кадри — можливі викиди трекінгу, тому перцентилі замість min/max)
BOTTOM_PERCENTILE = 5
TOP_PERCENTILE = 95
WORST_PERCENTILE_HIGH = 95
NECK_PERCENTILE = 10

MIN_DETECTED_RATIO = 0.5

MISTAKE_NAMES = {
    "shallow_depth": "Недостатня глибина",
    "forward_lean": "Надмірний нахил корпусу вперед",
    "head_position": "Голова не на лінії зі спиною",
}

# Яка метрика відповідає за кожне правило (для звітів і перевірки на розмітці)
RULE_METRIC = {
    "shallow_depth": "thigh_bottom",
    "forward_lean": "lean_excess",
    "head_position": "neck",
}

SquatMetrics = namedtuple("SquatMetrics", [
    "frames", "detected_ratio", "side", "knee_bottom", "knee_top", "thigh_bottom", "lean_excess", "neck",
])

SERIES_NAMES = ("knee", "thigh", "torso_lean", "shin_lean", "lean_excess", "neck")


def angle_series(poses, frame_size, side):
    """Ряди кутів для присідань: {назва: значення по кадрах}, NaN там, де людини немає."""
    def angles_for(pose):
        if pose is None:
            return dict.fromkeys(SERIES_NAMES, math.nan)
        torso = torso_lean(pose, frame_size, side)
        shin = shin_lean(pose, frame_size, side)
        return {
            "knee": joint_angle(pose, frame_size, "knee", side),
            "thigh": thigh_angle(pose, frame_size, side),
            "torso_lean": torso,
            "shin_lean": shin,
            # NaN у будь-якому з двох дає NaN — правило просто пропуститься
            "lean_excess": torso - shin,
            "neck": joint_angle(pose, frame_size, "neck", side),
        }

    per_frame = [angles_for(pose) for pose in poses]
    return {name: [angles[name] for angles in per_frame] for name in SERIES_NAMES}


def summarize(series, detected_frames, side):
    """Зводить ряди кутів (відео чи одного повторення) до чисел, з якими працюють правила."""
    frames = len(series[REP_ANGLE])
    return SquatMetrics(
        frames=frames,
        detected_ratio=detected_frames / frames if frames else 0.0,
        side=side,
        knee_bottom=percentile(series["knee"], BOTTOM_PERCENTILE),
        knee_top=percentile(series["knee"], TOP_PERCENTILE),
        thigh_bottom=percentile(series["thigh"], BOTTOM_PERCENTILE),
        lean_excess=percentile(series["lean_excess"], WORST_PERCENTILE_HIGH),
        neck=percentile(series["neck"], NECK_PERCENTILE),
    )


def detect_mistakes(metrics):
    """Коди помилок з MISTAKE_NAMES; правило пропускається, якщо його метрика невідома (NaN)."""
    checks = [
        ("shallow_depth", metrics.thigh_bottom > THIGH_BOTTOM_MAX),
        ("forward_lean", metrics.lean_excess > LEAN_EXCESS_MAX),
        ("head_position", metrics.neck < NECK_MIN),
    ]
    return [code for code, failed in checks if failed]


def analyze_reps(series, side):
    """Знаходить повторення за кутом коліна й перевіряє правила окремо для кожного."""
    return common.analyze_reps(
        series, REP_ANGLE, lambda rep_series, detected: summarize(rep_series, detected, side), detect_mistakes
    )


def phases(series, rep_results):
    """Фаза кожного кадру відео (DESCENT / BOTTOM / ASCENT з core.reps або None)."""
    return rep_phases(series[REP_ANGLE], [result.rep for result in rep_results])


def video_mistakes(rep_results, min_share=VIDEO_MISTAKE_SHARE):
    """Помилки всього відео: ті, що трапились щонайменше в min_share повторень."""
    return common.video_mistakes(rep_results, MISTAKE_NAMES, min_share)


def is_usable(metrics):
    """Чи можна вірити метрикам: людину видно в більшості кадрів."""
    return metrics.detected_ratio >= MIN_DETECTED_RATIO
