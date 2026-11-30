"""Ключові кадри для LLM-критика: кадри з помилками, низ кожного повторення й 1–2 «нормальні» кадри.

LLM API не приймають відео, тому критик дивиться на кілька кадрів. На кожному — скелет, частина тіла
з помилкою червоним і підписи: час, повторення, помилки з кутами. Обличчя розмите ще тут, до
збереження: кадри йдуть у зовнішній сервіс (на безкоштовному тарифі Gemini дані використовуються
для покращення продуктів Google).

select_keyframes — чиста функція (тестується без відео); render_keyframes читає відео й пише JPEG.
"""
import math
from pathlib import Path

import cv2

from core.drawing import MIN_VISIBILITY, draw_skeleton
from core.geometry import SIDE_LANDMARKS
from core.rendering import MISTAKE_COLOR_BGR, MISTAKE_COLOR_RGB, TEXT_COLOR_RGB, draw_text_lines, find_font

KEYFRAMES_DIR = "keyframes"
# Скільки кадрів максимум іде в LLM: більше — довше й дорожче, а нового мало
MAX_KEYFRAMES = 10
MAX_NORMAL_FRAMES = 2
# Кадри, ближчі за стільки, вважаємо одним моментом (низ повторення й помилка глибини — один кадр)
SAME_MOMENT_FRAMES = 3
# Довша сторона кадру для LLM: ~768 px досить, щоб бачити позу, і запит лишається малим
MAX_KEYFRAME_SIDE = 768
JPEG_QUALITY = 85
FONT_SIZE_RATIO = 0.035
LINE_THICKNESS_RATIO = 0.01

# Точки обличчя MediaPipe: ніс, очі, вуха, рот
FACE_POINTS = range(0, 11)
FACE_MIN_VISIBILITY = 0.3
# Обличчя розмиваємо з запасом: точки MediaPipe — центр очей/вух, а не контур голови
FACE_PAD_RATIO = 1.2
MIN_FACE_PAD_PX = 12
PIXELATE_BLOCKS = 6

MISTAKE, BOTTOM, NORMAL = "mistake", "bottom", "normal"


def select_keyframes(result, max_frames=MAX_KEYFRAMES):
    """Результат аналізу → список кадрів {frame, time_s, kind, rep, codes}, впорядкований за часом.

    Пріоритет: «нормальні» (до MAX_NORMAL_FRAMES, для порівняння) → помилки (від найвпевненіших
    і найбільших) → низ повторень. Помилки, що припали на той самий момент, — один кадр.
    """
    fps = result["fps"] or 30.0
    mistakes = []
    bottoms = []
    normals = []
    for rep in result["reps"]:
        bottom = _frame_of(rep["bottom_s"], fps)
        if rep["mistakes"]:
            bottoms.append(_entry(bottom, rep["bottom_s"], BOTTOM, rep["index"], []))
        else:
            normals.append(_entry(bottom, rep["bottom_s"], NORMAL, rep["index"], []))
        for mistake in rep["mistakes"]:
            frame = mistake.get("frame")
            if frame is None:
                frame = _frame_of(mistake["worst_s"], fps)
            score = (mistake.get("confidence") or 0.5) * max(mistake.get("excess") or 0.0, 0.0)
            mistakes.append((score, _entry(frame, mistake["worst_s"], MISTAKE, rep["index"], [mistake["code"]])))
    if not normals and result["reps"]:
        # Без чистих повторень — порівнюємо з початком першого (людина стоїть)
        first = result["reps"][0]
        normals.append(_entry(_frame_of(first["start_s"], fps), first["start_s"], NORMAL, first["index"], []))

    chosen = []
    for entry in normals[:MAX_NORMAL_FRAMES]:
        _add(chosen, entry, max_frames)
    for _, entry in sorted(mistakes, key=lambda item: -item[0]):
        _add(chosen, entry, max_frames)
    for entry in bottoms:
        _add(chosen, entry, max_frames)
    return sorted(chosen, key=lambda entry: entry["frame"])


def render_keyframes(video_path, out_dir, selection, poses, series, result, exercise, side):
    """Пише out_dir/keyframes/kf_NN.jpg; повертає маніфест [{file, frame, time_s, kind, rep, codes, angles}]."""
    if not selection:
        return []
    folder = Path(out_dir) / KEYFRAMES_DIR
    folder.mkdir(parents=True, exist_ok=True)
    wanted = {entry["frame"]: entry for entry in selection}
    manifest = []
    cap = cv2.VideoCapture(str(video_path))
    try:
        index = 0
        while wanted and index <= max(wanted):
            success, frame = cap.read()
            if not success:
                break
            entry = wanted.pop(index, None)
            if entry is not None:
                pose = poses[index] if index < len(poses) else None
                angles = _angles_at(series, exercise, index)
                image = _draw_keyframe(frame, pose, entry, angles, result, exercise, side)
                name = f"kf_{len(manifest) + 1:02d}.jpg"
                cv2.imwrite(str(folder / name), image, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
                manifest.append({**entry, "file": f"{KEYFRAMES_DIR}/{name}", "angles": angles})
            index += 1
    finally:
        cap.release()
    return manifest


def blur_face(frame, pose):
    """Пікселізує голову за точками обличчя MediaPipe (на місці); без видимих точок — нічого."""
    height, width = frame.shape[:2]
    points = [(pose[i].x * width, pose[i].y * height) for i in FACE_POINTS if pose[i].visibility >= FACE_MIN_VISIBILITY]
    if not points:
        return
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    size = max(max(xs) - min(xs), max(ys) - min(ys))
    pad = max(size * FACE_PAD_RATIO, MIN_FACE_PAD_PX)
    x0, x1 = int(max(min(xs) - pad, 0)), int(min(max(xs) + pad, width))
    y0, y1 = int(max(min(ys) - pad, 0)), int(min(max(ys) + pad, height))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    region = frame[y0:y1, x0:x1]
    small = cv2.resize(region, (PIXELATE_BLOCKS, PIXELATE_BLOCKS), interpolation=cv2.INTER_LINEAR)
    frame[y0:y1, x0:x1] = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)


def _draw_keyframe(frame, pose, entry, angles, result, exercise, side):
    if pose is not None:
        blur_face(frame, pose)
        draw_skeleton(frame, pose)
        for code in entry["codes"]:
            _highlight(frame, pose, exercise.MISTAKE_JOINTS[code], side)
    frame = _resize(frame)
    font = find_font(max(14, int(frame.shape[0] * FONT_SIZE_RATIO)))
    if font is None:
        return frame
    kinds = {MISTAKE: "помилка", BOTTOM: "низ повторення", NORMAL: "для порівняння"}
    lines = [(f"{entry['time_s']:.1f} с · повторення {entry['rep']} · {kinds[entry['kind']]}", TEXT_COLOR_RGB)]
    lines += [(exercise.MISTAKE_NAMES[code], MISTAKE_COLOR_RGB) for code in entry["codes"]]
    lines += [(f"{name}: {value:.0f}°", TEXT_COLOR_RGB) for name, value in angles.items()]
    return draw_text_lines(frame, lines, font)


def _highlight(frame, pose, joints, side):
    height, width = frame.shape[:2]
    thickness = max(3, int(height * LINE_THICKNESS_RATIO))
    indices = [SIDE_LANDMARKS[side][name] for name in joints]
    for start, end in zip(indices, indices[1:]):
        a, b = pose[start], pose[end]
        if a.visibility < MIN_VISIBILITY or b.visibility < MIN_VISIBILITY:
            continue
        cv2.line(frame, (int(a.x * width), int(a.y * height)), (int(b.x * width), int(b.y * height)),
                 MISTAKE_COLOR_BGR, thickness)


def _angles_at(series, exercise, index):
    """Кути кадру для підпису: ряди вправи, що відомі на цьому кадрі (NaN — пропускаємо)."""
    angles = {}
    for name in exercise.SERIES_NAMES:
        values = series.get(name, [])
        if index < len(values) and not math.isnan(values[index]):
            angles[name] = float(values[index])
    return angles


def _resize(frame):
    height, width = frame.shape[:2]
    scale = MAX_KEYFRAME_SIDE / max(height, width)
    if scale >= 1:
        return frame
    return cv2.resize(frame, (int(width * scale), int(height * scale)), interpolation=cv2.INTER_AREA)


def _frame_of(seconds, fps):
    return max(0, int(round(seconds * fps)))


def _entry(frame, time_s, kind, rep, codes):
    return {"frame": frame, "time_s": time_s, "kind": kind, "rep": rep, "codes": list(codes)}


def _add(chosen, entry, max_frames):
    """Додає кадр; якщо поруч уже є кадр того самого повторення — зливає помилки в нього."""
    for existing in chosen:
        if existing["rep"] == entry["rep"] and abs(existing["frame"] - entry["frame"]) <= SAME_MOMENT_FRAMES:
            for code in entry["codes"]:
                if code not in existing["codes"]:
                    existing["codes"].append(code)
            if entry["kind"] == MISTAKE:
                existing["kind"] = MISTAKE
            return
    if len(chosen) < max_frames:
        chosen.append(entry)
