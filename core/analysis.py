"""Повний аналіз одного відео для вебзастосунку: формат відповіді — docs/team/contract.md §2.

Шлях даних той самий, що в tools/evaluate.py (сирі пози без згладжування → кути → повторення → правила),
тому пороги, налаштовані через `python -m tools.evaluate <вправа>`, діють і тут.
"""
import logging
import math
from pathlib import Path
from statistics import mean, pstdev

import cv2

from core.exercises import pushups, squats
from core.exercises.common import rule_excess
from core.geometry import key_visibility, side_view_share, video_side
from core.keyframes import render_keyframes, select_keyframes
from core.rep_scoring import confident_share, mistake_confidence
from core.rendering import render_video
from core.video_processing import DEFAULT_FPS

EXERCISES = {"pushups": pushups, "squats": squats}
SOURCES = ("upload", "live")
# Відео з лініями тіла всередині out_dir
RENDERED_VIDEO = "rendered.mp4"

# Графікам на екрані огляду вистачає 10 точок на секунду, а JSON стає в рази менший
SERIES_MAX_HZ = 10
# Менше половини кадрів боком — правила пози (розраховані на вигляд збоку) уже не варті довіри.
# На датасеті (усе знято збоку) нижче лише subject_001_squat_good_side1 (0.47) — там і правила хибили
MIN_SIDE_VIEW_SHARE = 0.5
# FPS з метаданих поза цим діапазоном — сміття (у .webm з MediaRecorder буває 1000)
MAX_PLAUSIBLE_FPS = 240
# Захист від багатогодинних відео (бекенд пускає до 2 хв, docs/team/contract.md §3; тут — із запасом)
MAX_VIDEO_SECONDS = 600

logger = logging.getLogger(__name__)
DECIMALS = 2
# Поля метрик, які не є кутами і в reps[].metrics не потрібні
BOOKKEEPING_FIELDS = ("frames", "detected_ratio", "side")


def get_exercise(name):
    """Модуль вправи за назвою; ValueError — невідома вправа."""
    if name not in EXERCISES:
        raise ValueError(f"Невідома вправа «{name}». Можливі: {', '.join(EXERCISES)}.")
    return EXERCISES[name]


def analyze(video_path, exercise, out_dir, source="upload"):
    """Повний аналіз одного відео → dict за docs/team/contract.md §2.

    ValueError з українським повідомленням: невідома вправа, відео не читається, людину не знайдено.
    """
    module = get_exercise(exercise)
    if source not in SOURCES:
        raise ValueError(f"Невідоме джерело source «{source}». Можливі: {', '.join(SOURCES)}.")
    video_path = Path(video_path)
    if not video_path.is_file():
        raise ValueError(f"Файл відео не знайдено: {video_path.name}")
    Path(out_dir).mkdir(parents=True, exist_ok=True)

    frame_size, timestamps_ms, poses = extract_poses(video_path)
    if all(pose is None for pose in poses):
        raise ValueError("Людину на відео не знайдено — стань боком до камери, щоб усе тіло було в кадрі.")
    side = video_side(poses)
    series = module.angle_series(poses, frame_size, side)
    rep_results = module.analyze_reps(series, side)
    visibility = [key_visibility(pose, side, module.KEY_POINTS) for pose in poses]
    result = build_result(exercise, series, rep_results, side, timestamps_ms, source, visibility,
                          side_view=side_view_share(poses, frame_size))

    try:
        warning = render_video(video_path, Path(out_dir) / RENDERED_VIDEO, poses, timestamps_ms,
                               estimate_fps(timestamps_ms), result, module, side)
        result["rendered_video"] = RENDERED_VIDEO
    except (OSError, ValueError, cv2.error):
        # Аналіз уже готовий — без відео з лініями тіла він усе одно корисний
        logger.exception("Не вдалося зробити відео з лініями тіла: %s", video_path)
        warning = "Не вдалося зробити відео з лініями тіла — результат аналізу без нього."
    if warning:
        result["warnings"].append(warning)

    try:
        selection = select_keyframes(result)
        result["keyframes"] = render_keyframes(video_path, out_dir, selection, poses, series, result, module, side)
    except (OSError, ValueError, cv2.error):
        # Без ключових кадрів LLM-критик працює лише з числами — аналіз від цього не страждає
        logger.exception("Не вдалося зберегти ключові кадри: %s", video_path)
        result["keyframes"] = []
    return result


def extract_poses(video_path):
    """Проганяє відео через MediaPipe → (розмір кадру, час кадрів у мс, пози або None по кадрах).

    Розмір кадру — з першого декодованого кадру: у відео з телефона з поворотом у метаданих
    CAP_PROP_FRAME_WIDTH/HEIGHT можуть не збігатися з кадрами, які віддає OpenCV.
    ValueError — відео не відкривається, порожнє або довше за MAX_VIDEO_SECONDS.
    """
    from core.pose_estimator import PoseEstimator  # MediaPipe вантажимо лише тоді, коли справді треба

    name = Path(video_path).name
    cap = cv2.VideoCapture(str(video_path))
    estimator = None
    try:
        if not cap.isOpened():
            raise ValueError(f"Не вдалося відкрити відео: {name}")
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not 0 < fps <= MAX_PLAUSIBLE_FPS:
            fps = DEFAULT_FPS
        estimator = PoseEstimator()
        frame_size, timestamps_ms, poses = None, [], []
        while True:
            success, frame = cap.read()
            if not success:
                break
            frame_size = frame_size or (frame.shape[1], frame.shape[0])
            timestamp = _frame_timestamp(cap.get(cv2.CAP_PROP_POS_MSEC), timestamps_ms, fps)
            if timestamp > MAX_VIDEO_SECONDS * 1000:
                raise ValueError(f"Відео задовге — до {MAX_VIDEO_SECONDS // 60} хв: {name}")
            timestamps_ms.append(timestamp)
            poses.append(estimator.detect(frame, timestamp))
    finally:
        cap.release()
        if estimator is not None:
            estimator.close()
    if not poses:
        raise ValueError(f"Відео порожнє або не читається: {name}")
    return frame_size, timestamps_ms, poses


def _frame_timestamp(position_ms, previous, fps):
    """Час кадру в цілих мс, строго більший за попередній (цього вимагає режим VIDEO у MediaPipe).

    Беремо позицію з декодера: у відео зі змінним FPS (запис із телефона, MediaRecorder) вона
    точніша за номер кадру / FPS. Якщо декодер дав нуль чи крок назад — рахуємо від FPS.
    """
    if not previous:
        return max(0, round(position_ms))
    step = 1000 / fps
    candidate = round(position_ms) if position_ms > previous[-1] else round(previous[-1] + step)
    return max(candidate, previous[-1] + 1)


def estimate_fps(timestamps_ms):
    """Середній FPS за часом кадрів; для одного кадру — DEFAULT_FPS."""
    if len(timestamps_ms) < 2 or timestamps_ms[-1] <= timestamps_ms[0]:
        return DEFAULT_FPS
    return (len(timestamps_ms) - 1) * 1000 / (timestamps_ms[-1] - timestamps_ms[0])


def build_result(exercise_name, series, rep_results, side, timestamps_ms, source="upload", visibility=None,
                 side_view=None):
    """Збирає відповідь docs/team/contract.md §2 з рядів кутів і результатів повторень (без відео й моделі).

    visibility — найменша visibility ключових точок по кадрах (для впевненості помилок);
    None — вважаємо, що точки видно впевнено.
    side_view — частка кадрів, де людина боком до камери (core.geometry.side_view_share);
    None — ракурс не перевіряємо.
    """
    exercise = get_exercise(exercise_name)
    seconds = [t / 1000 for t in timestamps_ms]
    fps = estimate_fps(timestamps_ms)
    if visibility is None:
        visibility = [1.0] * len(seconds)
    detected = sum(not math.isnan(value) for value in series[exercise.REP_ANGLE])
    video_metrics = exercise.summarize(series, detected, side)
    reps = [_rep_entry(exercise, index, result, series, seconds, visibility)
            for index, result in enumerate(rep_results, start=1)]
    return to_json({
        "exercise": exercise_name,
        "source": source,
        "side": side,
        "fps": fps,
        "duration_s": len(seconds) / fps,
        "usable": bool(exercise.is_usable(video_metrics)) and not _not_side_view(side_view),
        "warnings": _warnings(exercise, video_metrics, rep_results, side_view),
        "rep_angle": exercise.REP_ANGLE,
        "rep_count": len(reps),
        "rules": _rules(exercise),
        "reps": reps,
        "mistakes": _video_mistakes(exercise, rep_results, reps),
        "metrics": _overall_metrics(exercise, series, rep_results, seconds, visibility),
        "series": _thin_series(exercise, series, seconds, fps),
        # Заповнює analyze() після рендера; build_result відео не бачить
        "rendered_video": None,
        # Ключові кадри для LLM-критика (core/keyframes.py) — теж заповнює analyze()
        "keyframes": [],
    })


def rep_mistake_details(exercise, metrics, codes):
    """Для кожного коду помилки: значення метрики, межа й амплітуда (на скільки вийшло за межу)."""
    details = []
    for code in codes:
        rule = exercise.RULES[code]
        value = getattr(metrics, rule.metric)
        details.append({"code": code, "value": value, "limit": rule.limit, "excess": rule_excess(rule, value)})
    return details


def _rules(exercise):
    return [
        {
            "code": code, "name": exercise.MISTAKE_NAMES[code], "metric": rule.metric, "series": rule.series,
            "direction": rule.direction, "limit": rule.limit, "unit": exercise.RULE_UNITS.get(code, "°"),
            "tip": exercise.MISTAKE_TIPS[code], "cue": exercise.MISTAKE_CUES[code],
        }
        for code, rule in exercise.RULES.items()
    ]


def _rep_entry(exercise, index, result, series, seconds, visibility):
    rep = result.rep
    angles = series[exercise.REP_ANGLE][rep.start:rep.end + 1]
    rep_visibility = visibility[rep.start:rep.end + 1]
    mistakes = []
    for detail in rep_mistake_details(exercise, result.metrics, result.mistakes):
        rule = exercise.RULES[detail["code"]]
        # Темп не має ряду по кадрах — показуємо низ повторення
        worst = _worst_frame(series[rule.series], rep, detail["value"]) if rule.series in series else rep.bottom
        confidence = mistake_confidence(exercise, detail["code"], detail["excess"], angles, rep_visibility)
        mistakes.append({**detail, "worst_s": seconds[worst], "frame": worst, "confidence": confidence})
    metrics = {name: value for name, value in result.metrics._asdict().items() if name not in BOOKKEEPING_FIELDS}
    return {
        "index": index,
        "start_s": seconds[rep.start],
        "bottom_s": seconds[rep.bottom],
        "end_s": seconds[rep.end],
        "metrics": metrics,
        "mistakes": mistakes,
    }


def _worst_frame(values, rep, metric_value):
    """Кадр повторення, де ряд найближчий до метрики правила — момент, який ця метрика описує.

    Напрям правила тут не підходить: «недостатня глибина» — правило "max", але його метрика —
    нижня точка стегна, тож показувати треба низ присіду, а не максимум ряду (людина стоїть).
    """
    frames = [i for i in range(rep.start, rep.end + 1) if not math.isnan(values[i])]
    if not frames or math.isnan(metric_value):
        return rep.bottom
    return min(frames, key=lambda i: abs(values[i] - metric_value))


def _video_mistakes(exercise, rep_results, reps):
    """Помилки всього відео (≥ VIDEO_MISTAKE_SHARE повторень) з частками й амплітудою."""
    entries = []
    for code in exercise.video_mistakes(rep_results):
        hits = [(rep["index"], m["excess"]) for rep in reps for m in rep["mistakes"] if m["code"] == code]
        excesses = [excess for _, excess in hits]
        entries.append({
            "code": code,
            "name": exercise.MISTAKE_NAMES[code],
            "tip": exercise.MISTAKE_TIPS[code],
            "share": len(hits) / len(reps),
            "reps": [index for index, _ in hits],
            "max_excess": max(excesses),
            "mean_excess": mean(excesses),
        })
    return entries


def _overall_metrics(exercise, series, rep_results, seconds, visibility):
    """Загальні метрики підходу: темп і наскільки впевнено видно людину."""
    durations = [seconds[r.rep.end] - seconds[r.rep.start] for r in rep_results]
    mean_duration = mean(durations) if durations else math.nan
    return {
        "rep_duration_mean_s": mean_duration,
        # Коефіцієнт варіації: 0 — усі повторення однакові за часом, 0.3 — розкид ~30%
        "rep_duration_cv": pstdev(durations) / mean_duration if len(durations) >= 2 and mean_duration else math.nan,
        "reps_with_mistakes": sum(bool(r.mistakes) for r in rep_results),
        "tracking_confidence": confident_share(series[exercise.REP_ANGLE], visibility),
    }


def _not_side_view(side_view):
    return side_view is not None and not math.isnan(side_view) and side_view < MIN_SIDE_VIEW_SHARE


def _warnings(exercise, video_metrics, rep_results, side_view=None):
    """Чому результату не варто вірити повністю — тексти для користувача."""
    warnings = []
    if _not_side_view(side_view):
        warnings.append(
            "Схоже, камера стоїть не збоку — помилки пози можуть бути хибними. "
            "Зніми збоку, щоб було видно все тіло."
        )
    if video_metrics.detected_ratio < exercise.MIN_DETECTED_RATIO:
        warnings.append(
            f"Людину видно лише в {video_metrics.detected_ratio:.0%} кадрів — "
            "стань так, щоб усе тіло було в кадрі."
        )
    plank_min = getattr(exercise, "MIN_PLANK_TORSO_LEAN", None)
    torso = getattr(video_metrics, "torso_lean", math.nan)
    if plank_min is not None and not torso >= plank_min:
        warnings.append("Не схоже на віджимання збоку — зніми так, щоб камера бачила тіло збоку в планці.")
    if not rep_results:
        warnings.append("Не знайдено жодного повторення — можливо, рух неповний або камера стоїть не збоку.")
    return warnings


def _thin_series(exercise, series, seconds, fps):
    step = max(1, math.ceil(fps / SERIES_MAX_HZ))
    thinned = {"t": seconds[::step]}
    for name in exercise.SERIES_NAMES:
        # Ряду може не бути (старі дані без стоп) — тоді null у JSON
        thinned[name] = series.get(name, [math.nan] * len(seconds))[::step]
    return thinned


def to_json(value):
    """NaN → None, числа numpy → float, округлення; решта як є."""
    if isinstance(value, dict):
        return {key: to_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json(item) for item in value]
    if isinstance(value, bool) or value is None or isinstance(value, (str, int)):
        return value
    number = float(value)
    return None if math.isnan(number) else round(number, DECIMALS)
