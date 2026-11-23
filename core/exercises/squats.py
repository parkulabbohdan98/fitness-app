"""Присідання з камери збоку: повторення за кутом коліна, фази (опускання, низ, підйом)
і правила помилок техніки (таска 3.1).

Критерії техніки — kryterii_tekhniky.xlsx, аркуш «Присідання». Пороги — стартові значення,
їх перевірка й обґрунтування — docs/research/squats_rules.md і `python -m tools.evaluate squats`.
API той самий, що й у core/exercises/pushups.py.
"""
import math
from collections import namedtuple

from core.exercises import common
from core.exercises.common import MAX, MIN, VIDEO_MISTAKE_SHARE, RepResult, Rule  # noqa: F401 (публічний API)
from core.geometry import foot_angle, joint_angle, shin_lean, thigh_angle, torso_lean
from core.rep_scoring import DURATION, POINT, MistakeWeight
from core.reps import rep_phases
from core.series import percentile

# Кут, за яким рахуються повторення: стоячи коліно ≈ 170–180°, внизу присіду ≈ 70–110°
REP_ANGLE = "knee"

# --- Пороги (градуси) ---
# Чому саме такі числа — docs/research/squats_rules.md; перевірка на розмітці — `python -m tools.evaluate squats`.
# Недостатня глибина: «стегна щонайменше паралельно підлозі» = нахил стегна ≤ 0°. Точка стегна
# в MediaPipe — центр суглоба (на мішкуватому одязі — пояс), вона вища за складку стегна, тож при
# справжній паралелі лінія стегно–коліно показує 10–20°. На розмітці неглибокі — від 16°
THIGH_BOTTOM_MAX = 15
# Надмірний нахил: «кут спини приблизно паралельний гомілкам» — корпус нахилений від вертикалі
# не більше, ніж гомілка. Помилка — коли корпус нахилений набагато сильніше.
# НЕ ПЕРЕВІРЕНО: на розмітці метрика не відділяє нахил (див. docs/research/squats_rules.md)
LEAN_EXCESS_MAX = 20
# Голова не на лінії зі спиною: кут вухо–плече–стегно (пряма шия ≈ 180°). Нижче, ніж у віджиманнях
# (145): у присіді корпус нахилений, і погляд уперед дає 135–145° і в правильній техніці.
# НЕ ПЕРЕВІРЕНО: обличчя в датасеті розмиті, точка вуха ненадійна
NECK_MIN = 130
# Відрив п'ят: наскільки стопа (п'ята→носок) нахилилась відносно стоячої пози тієї ж людини.
# Абсолютний кут стопи стоячи на датасеті — від −9° до +19° (нахил камери), тому лише відносно.
# Стоячи — кадри з коліном ≥ STAND_KNEE_MIN. У «добрих» відео на піку повторення +3…+8°,
# у частині «поганих» +15…+30°. НЕ ПЕРЕВІРЕНО на розмітці (кодів п'ят у ній немає): на 44 відео
# поріг 12° прапорцює 16 відео, 18° — 11 (good і bad порівну), тож беремо обережніші 18°
HEEL_LIFT_MAX = 18
STAND_KNEE_MIN = 160
# Нерівний темп: тривалість повторення відрізняється від медіани підходу більш ніж на стільки %.
# НЕ ПЕРЕВІРЕНО на розмітці
TEMPO_DEV_MAX = 35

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
    "heel_lift": "Відрив п'ят від підлоги",
    "tempo_uneven": "Нерівний темп повторень",
}

# Правила (docs/team/contract.md §1): метрика повторення, ряд кутів, напрям і межа.
# Темп не має ряду по кадрах (він порівнює повторення між собою) — його series у рядах немає
RULES = {
    "shallow_depth": Rule("thigh_bottom", "thigh", MAX, THIGH_BOTTOM_MAX),
    "forward_lean": Rule("lean_excess", "lean_excess", MAX, LEAN_EXCESS_MAX),
    "head_position": Rule("neck", "neck", MIN, NECK_MIN),
    "heel_lift": Rule("heel_lift", "heel_lift", MAX, HEEL_LIFT_MAX),
    "tempo_uneven": Rule("tempo_dev", common.TEMPO_SERIES, MAX, TEMPO_DEV_MAX),
}
# Одиниці метрик, якщо не градуси
RULE_UNITS = {"tempo_uneven": "%"}

# Наскільки правилу можна вірити (0…1) — множник впевненості помилки в JSON аналізу.
# Глибина перевірена на розмітці; решта — ні. Калібруватимемо за вердиктами LLM-судді
RULE_RELIABILITY = {
    "shallow_depth": 0.9,
    "forward_lean": 0.5,
    "head_position": 0.4,
    "heel_lift": 0.4,
    "tempo_uneven": 0.6,
}

# Точки, без яких присідання не оцінити (статус «усе тіло в кадрі», впевненість повторення)
KEY_POINTS = ("shoulder", "hip", "knee", "ankle")

# Яка метрика відповідає за кожне правило (для звітів і перевірки на розмітці)
RULE_METRIC = {code: rule.metric for code, rule in RULES.items()}

# Ваги помилок для зарахування повторення наживо (core/rep_scoring.py): повторення не зараховується,
# коли сума «вага × тяжкість» ≥ 1. Глибина перевірена на розмітці — недобір ≥ 10° сам знімає повторення.
# Нахил і голова не перевірені — навіть усе повторення за межею (тяжкість 1) самі не знімають,
# але накопичуються з іншими помилками
MISTAKE_WEIGHTS = {
    "shallow_depth": MistakeWeight(1.0, POINT),
    "forward_lean": MistakeWeight(0.6, DURATION),
    "head_position": MistakeWeight(0.4, DURATION),
    "heel_lift": MistakeWeight(0.5, DURATION),
    "tempo_uneven": MistakeWeight(0.3, POINT),
}

# Порада для екрана огляду і коротка голосова команда для живого режиму
MISTAKE_TIPS = {
    "shallow_depth": "Опускайся, доки стегна не стануть щонайменше паралельно підлозі.",
    "forward_lean": "Тримай груди піднятими: спина приблизно паралельна гомілкам.",
    "head_position": "Не опускай і не задирай голову — шия продовжує лінію спини.",
    "heel_lift": "Тримай вагу на середині стопи й п'ятах — уся стопа на підлозі. Допоможе розтяжка литок.",
    "tempo_uneven": "Опускайся підконтрольно, приблизно 2–3 секунди, і тримай однаковий темп у всіх повтореннях.",
}
MISTAKE_CUES = {
    "shallow_depth": "Присідай глибше",
    "forward_lean": "Підніми тулуб",
    "head_position": "Тримай голову рівно",
    "heel_lift": "П'яти на підлогу",
    "tempo_uneven": "Тримай рівний темп",
}

# Які точки тіла підсвічувати на відео, коли є помилка (імена з core.geometry.SIDE_LANDMARKS)
MISTAKE_JOINTS = {
    "shallow_depth": ("hip", "knee"),
    "forward_lean": ("shoulder", "hip", "knee", "ankle"),
    "head_position": ("ear", "shoulder"),
    "heel_lift": ("knee", "ankle"),
    "tempo_uneven": (),  # темп — не частина тіла, на відео лише підпис
}

# heel_lift і tempo_dev — за замовчуванням NaN (правило пропускається), щоб старі CSV/ряди без них працювали
SquatMetrics = namedtuple("SquatMetrics", [
    "frames", "detected_ratio", "side", "knee_bottom", "knee_top", "thigh_bottom", "lean_excess", "neck",
    "heel_lift", "tempo_dev",
], defaults=(math.nan, math.nan))

SERIES_NAMES = ("knee", "thigh", "torso_lean", "shin_lean", "lean_excess", "neck", "heel_lift")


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
    # heel_lift потребує стоячої пози з усього відео, тому рахується окремо, а не по одному кадру
    series = {name: [angles[name] for angles in per_frame] for name in SERIES_NAMES if name != "heel_lift"}
    series["heel_lift"] = heel_lift_series(poses, frame_size, side, series["knee"])
    return series


def heel_lift_series(poses, frame_size, side, knee):
    """Нахил стопи відносно стоячої пози (медіана кадрів з коліном ≥ STAND_KNEE_MIN), по кадрах.

    Без жодного стоячого кадру (наживо — кадр не стоячи) — NaN: порівнювати немає з чим.
    """
    feet = [math.nan if pose is None else foot_angle(pose, frame_size, side) for pose in poses]
    standing = [foot for foot, angle in zip(feet, knee) if angle >= STAND_KNEE_MIN]
    baseline = percentile(standing, 50) if standing else math.nan
    return [foot - baseline for foot in feet]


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
        heel_lift=percentile(series.get("heel_lift", []), WORST_PERCENTILE_HIGH),
        # Темп порівнює повторення між собою — дописує analyze_reps (common.with_tempo)
        tempo_dev=math.nan,
    )


def detect_mistakes(metrics):
    """Коди помилок з MISTAKE_NAMES; правило пропускається, якщо його метрика невідома (NaN)."""
    return common.detect_mistakes(metrics, RULES)


def analyze_reps(series, side):
    """Знаходить повторення за кутом коліна й перевіряє правила окремо для кожного (темп — по всьому підходу)."""
    results = common.analyze_reps(
        series, REP_ANGLE, lambda rep_series, detected: summarize(rep_series, detected, side), detect_mistakes
    )
    return common.with_tempo(results, detect_mistakes)


def phases(series, rep_results):
    """Фаза кожного кадру відео (DESCENT / BOTTOM / ASCENT з core.reps або None)."""
    return rep_phases(series[REP_ANGLE], [result.rep for result in rep_results])


def video_mistakes(rep_results, min_share=VIDEO_MISTAKE_SHARE):
    """Помилки всього відео: ті, що трапились щонайменше в min_share повторень."""
    return common.video_mistakes(rep_results, MISTAKE_NAMES, min_share)


def is_usable(metrics):
    """Чи можна вірити метрикам: людину видно в більшості кадрів."""
    return metrics.detected_ratio >= MIN_DETECTED_RATIO
