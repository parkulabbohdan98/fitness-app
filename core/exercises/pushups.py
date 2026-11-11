"""Правила помилок віджимання за кутами з камери збоку.

Пороги — стартові значення з критеріїв техніки (kryterii_tekhniky.xlsx, аркуш «Віджимання»);
їх треба підтвердити або підкрутити на розмічених відео good/bad.
"""
import math
from collections import namedtuple

from core.geometry import body_line_bend, joint_angle, torso_lean
from core.reps import find_reps
from core.series import percentile

# --- Пороги (градуси) ---
# Чому саме такі числа — docs/pushups_rules.md; перевірка на розмітці — evaluate_pushups.py.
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

# Помилка зараховується всьому відео, якщо вона є щонайменше в такій частці повторень:
# одне «шумне» повторення з десяти (збій трекінгу) не робить відео поганим
VIDEO_MISTAKE_SHARE = 0.5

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

# Результат для одного повторення: Rep з індексами кадрів, його метрики й коди помилок
RepResult = namedtuple("RepResult", ["rep", "metrics", "mistakes"])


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
    results = []
    for rep in find_reps(series["elbow"]):
        rep_series = {name: values[rep.start:rep.end + 1] for name, values in series.items()}
        detected = sum(not math.isnan(v) for v in rep_series["elbow"])
        metrics = summarize(rep_series, detected, side)
        results.append(RepResult(rep, metrics, detect_mistakes(metrics)))
    return results


def mistake_shares(rep_results):
    """{код помилки: частка повторень, де вона є}."""
    if not rep_results:
        return {}
    shares = {}
    for result in rep_results:
        for code in result.mistakes:
            shares[code] = shares.get(code, 0) + 1 / len(rep_results)
    return shares


def video_mistakes(rep_results, min_share=VIDEO_MISTAKE_SHARE):
    """Помилки всього відео: ті, що трапились щонайменше в min_share повторень (порядок MISTAKE_NAMES)."""
    shares = mistake_shares(rep_results)
    return [code for code in MISTAKE_NAMES if shares.get(code, 0) >= min_share - 1e-9]


def is_usable(metrics):
    """Чи можна вірити метрикам: людину видно в більшості кадрів і вона в планці збоку."""
    return (
        metrics.detected_ratio >= MIN_DETECTED_RATIO
        and not math.isnan(metrics.torso_lean)
        and metrics.torso_lean >= MIN_PLANK_TORSO_LEAN
    )


def detect_mistakes(metrics):
    """Коди помилок з MISTAKE_NAMES; правило пропускається, якщо його метрика невідома (NaN)."""
    # Порівняння з NaN завжди False, тож невідома метрика помилки не дає
    checks = [
        ("shallow_bottom", metrics.elbow_bottom > ELBOW_BOTTOM_MAX),
        ("no_lockout", metrics.elbow_top < ELBOW_TOP_MIN),
        ("hip_sag", metrics.bend_sag > BEND_SAG_LIMIT),
        ("hip_pike", metrics.bend_pike < -BEND_PIKE_LIMIT),
        ("head_position", metrics.neck < NECK_MIN),
    ]
    return [code for code, failed in checks if failed]
