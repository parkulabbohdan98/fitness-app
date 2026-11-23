"""Правила помилок віджимання за кутами з камери збоку.

Пороги — стартові значення з критеріїв техніки (kryterii_tekhniky.xlsx, аркуш «Віджимання»);
їх треба підтвердити або підкрутити на розмічених відео good/bad.
"""
import math
from collections import namedtuple

from core.exercises import common
from core.exercises.common import MAX, MIN, VIDEO_MISTAKE_SHARE, RepResult, Rule, mistake_shares  # noqa: F401 (публічний API)
from core.geometry import body_line_bend, joint_angle, torso_lean
from core.rep_scoring import DURATION, POINT, MistakeWeight
from core.series import percentile

# --- Пороги (градуси) ---
# Чому саме такі числа — docs/research/pushups_rules.md; перевірка на розмітці — `python -m tools.evaluate pushups`.
# Неповна амплітуда внизу: «груди на висоті кулака від підлоги» ≈ лікоть зігнутий до ~90°.
# На розмітці прикладів цієї помилки немає — поріг не перевірений.
ELBOW_BOTTOM_MAX = 100
# Неповна амплітуда вгорі: «вичавлюйте до прямих рук». Камера трохи спереду «з'їдає» кут:
# прямі руки міряються як 142–155°, а справді недорозігнуті — 126–132°; поріг посередині
ELBOW_TOP_MIN = 137
# Провисання таза: найгірший момент повторення (часто миттєвий — внизу або «хвиля» на підйомі)
BEND_SAG_LIMIT = 14
# Таз задертий: стійка поза протягом повторення, тому медіана, а не найгірший кадр —
# короткий провал угорі буває і в правильному віджиманні
BEND_PIKE_LIMIT = 10
# Голова не на лінії з корпусом: кут вухо–плече–стегно (пряма шия ≈ 180°)
NECK_MIN = 145

# --- Придатність відео для аналізу ---
MIN_DETECTED_RATIO = 0.5
# У планці корпус майже горизонтальний; менший нахил — людина стоїть або камера не збоку
MIN_PLANK_TORSO_LEAN = 45

# --- Які кадри вважати «низом», «верхом» і «найгіршим моментом» ---
BOTTOM_PERCENTILE = 5
TOP_PERCENTILE = 95
SAG_PERCENTILE = 95
PIKE_PERCENTILE = 50
NECK_PERCENTILE = 10

MISTAKE_NAMES = {
    "shallow_bottom": "Неповна амплітуда внизу",
    "no_lockout": "Руки не випрямляються вгорі",
    "hip_sag": "Провисання таза",
    "hip_pike": "Таз задертий угору",
    "head_position": "Голова не на лінії з корпусом",
}

PushupMetrics = namedtuple("PushupMetrics", [
    "frames", "detected_ratio", "side", "torso_lean",
    "elbow_bottom", "elbow_top", "bend_sag", "bend_pike", "neck",
])

SERIES_NAMES = ("elbow", "body_line_bend", "neck", "torso_lean")

# Кут, за яким рахуються повторення: вгорі лікоть ≈ 160–180°, внизу ≈ 70–100°
REP_ANGLE = "elbow"

# Правила (docs/team/contract.md §1): метрика повторення, ряд кутів, напрям і межа
RULES = {
    "shallow_bottom": Rule("elbow_bottom", "elbow", MAX, ELBOW_BOTTOM_MAX),
    "no_lockout": Rule("elbow_top", "elbow", MIN, ELBOW_TOP_MIN),
    "hip_sag": Rule("bend_sag", "body_line_bend", MAX, BEND_SAG_LIMIT),
    "hip_pike": Rule("bend_pike", "body_line_bend", MIN, -BEND_PIKE_LIMIT),
    "head_position": Rule("neck", "neck", MIN, NECK_MIN),
}

# Яка метрика відповідає за кожне правило (для звітів і перевірки на розмітці)
RULE_METRIC = {code: rule.metric for code, rule in RULES.items()}
# Одиниці метрик, якщо не градуси
RULE_UNITS = {}

# Наскільки правилу можна вірити (0…1) — множник впевненості помилки в JSON аналізу.
# За docs/research/pushups_evaluation.md: «руки вгорі», таз — збіглись з розміткою; «неповна
# амплітуда внизу» — прикладів немає, одна хибна тривога; голова — одна хибна тривога з п'яти
RULE_RELIABILITY = {
    "shallow_bottom": 0.5,
    "no_lockout": 0.9,
    "hip_sag": 0.8,
    "hip_pike": 0.7,
    "head_position": 0.6,
}

# Точки, без яких віджимання не оцінити (статус «усе тіло в кадрі», впевненість повторення)
KEY_POINTS = ("shoulder", "elbow", "wrist", "hip", "knee", "ankle")

# Ваги помилок для зарахування повторення наживо (core/rep_scoring.py): повторення не зараховується,
# коли сума «вага × тяжкість» ≥ 1. Неповна амплітуда: недобір ≥ 10° сам знімає повторення.
# Таз: вага 1.5 — знімає, якщо таз за межею щонайменше 2/3 повторення. Голова — лише накопичується
MISTAKE_WEIGHTS = {
    "shallow_bottom": MistakeWeight(1.0, POINT),
    "no_lockout": MistakeWeight(1.0, POINT),
    "hip_sag": MistakeWeight(1.5, DURATION),
    "hip_pike": MistakeWeight(1.5, DURATION),
    "head_position": MistakeWeight(0.4, DURATION),
}

# Порада для екрана огляду і коротка голосова команда для живого режиму
MISTAKE_TIPS = {
    "shallow_bottom": "Опускайся, доки лікті не зігнуться приблизно до 90°: груди — на висоті кулака від підлоги.",
    "no_lockout": "Вгорі повністю випрямляй руки, перш ніж починати наступне повторення.",
    "hip_sag": "Напруж прес і сідниці: плечі, таз і п'яти — на одній лінії.",
    "hip_pike": "Не задирай таз — тіло пряме від плечей до п'ят.",
    "head_position": "Не опускай і не задирай голову — шия продовжує лінію спини.",
}
MISTAKE_CUES = {
    "shallow_bottom": "Опускайся нижче",
    "no_lockout": "Випрямляй руки",
    "hip_sag": "Підтягни таз",
    "hip_pike": "Опусти таз",
    "head_position": "Тримай голову рівно",
}

# Які точки тіла підсвічувати на відео, коли є помилка (імена з core.geometry.SIDE_LANDMARKS)
MISTAKE_JOINTS = {
    "shallow_bottom": ("shoulder", "elbow", "wrist"),
    "no_lockout": ("shoulder", "elbow", "wrist"),
    "hip_sag": ("shoulder", "hip", "ankle"),
    "hip_pike": ("shoulder", "hip", "ankle"),
    "head_position": ("ear", "shoulder"),
}


def angle_series(poses, frame_size, side):
    """Ряди кутів, потрібні для віджимань: {назва: значення по кадрах}, NaN там, де людини немає."""
    def angles_for(pose):
        if pose is None:
            return dict.fromkeys(SERIES_NAMES, math.nan)
        return {
            "elbow": joint_angle(pose, frame_size, "elbow", side),
            "body_line_bend": body_line_bend(pose, frame_size, side),
            "neck": joint_angle(pose, frame_size, "neck", side),
            "torso_lean": torso_lean(pose, frame_size, side),
        }

    per_frame = [angles_for(pose) for pose in poses]
    return {name: [angles[name] for angles in per_frame] for name in SERIES_NAMES}


def summarize(series, detected_frames, side):
    """Зводить ряди кутів одного відео до кількох чисел, з якими працюють правила."""
    frames = len(series["elbow"])
    return PushupMetrics(
        frames=frames,
        detected_ratio=detected_frames / frames if frames else 0.0,
        side=side,
        torso_lean=percentile(series["torso_lean"], 50),
        elbow_bottom=percentile(series["elbow"], BOTTOM_PERCENTILE),
        elbow_top=percentile(series["elbow"], TOP_PERCENTILE),
        bend_sag=percentile(series["body_line_bend"], SAG_PERCENTILE),
        bend_pike=percentile(series["body_line_bend"], PIKE_PERCENTILE),
        neck=percentile(series["neck"], NECK_PERCENTILE),
    )


def analyze_reps(series, side):
    """Знаходить повторення за кутом ліктя й перевіряє правила окремо для кожного."""
    return common.analyze_reps(
        series, REP_ANGLE, lambda rep_series, detected: summarize(rep_series, detected, side), detect_mistakes
    )


def video_mistakes(rep_results, min_share=VIDEO_MISTAKE_SHARE):
    """Помилки всього відео: ті, що трапились щонайменше в min_share повторень."""
    return common.video_mistakes(rep_results, MISTAKE_NAMES, min_share)


def is_usable(metrics):
    """Чи можна вірити метрикам: людину видно в більшості кадрів і вона в планці збоку."""
    return (
        metrics.detected_ratio >= MIN_DETECTED_RATIO
        and not math.isnan(metrics.torso_lean)
        and metrics.torso_lean >= MIN_PLANK_TORSO_LEAN
    )


def detect_mistakes(metrics):
    """Коди помилок з MISTAKE_NAMES; правило пропускається, якщо його метрика невідома (NaN)."""
    return common.detect_mistakes(metrics, RULES)
