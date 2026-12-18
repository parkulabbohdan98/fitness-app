"""Відео з лініями тіла для екрана огляду (таска 4.3; `rendered_video` у docs/team/contract.md §2).

Скелет на кожному кадрі, лічильник повторень, а біля найгіршого моменту кожної помилки (worst_s)
частина тіла з помилкою червона й назва помилки текстом. Файл — H.264 (через ffmpeg), бо
mp4v, який пише OpenCV за замовчуванням, браузери не відтворюють.
"""
import logging
import os
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core.drawing import MIN_VISIBILITY, draw_skeleton
from core.geometry import SIDE_LANDMARKS
from core.smoothing import LandmarkSmoother

logger = logging.getLogger(__name__)

# Помилку підсвічуємо на ± стільки секунд від її найгіршого моменту
HIGHLIGHT_WINDOW_S = 0.5
MISTAKE_COLOR_BGR = (0, 0, 255)
MISTAKE_COLOR_RGB = (255, 70, 70)
TEXT_COLOR_RGB = (255, 255, 255)
TEXT_BACKGROUND_RGBA = (0, 0, 0, 150)
# Розміри відносно висоти кадру, щоб однаково виглядало і на 480p, і на 1080p
LINE_THICKNESS_RATIO = 0.012
FONT_SIZE_RATIO = 0.045
MIN_FONT_SIZE = 14
TEXT_MARGIN_RATIO = 0.02
FFMPEG_TIMEOUT_S = 600
# libx264 за замовчуванням бере потоки за кількістю ядер хоста (у контейнері Railway — десятки),
# і разом з MediaPipe в пам'яті процес вбиває OOM. Друга спроба — найекономніший режим.
FFMPEG_ATTEMPTS = (("veryfast", "2"), ("ultrafast", "1"))
# Дивляться з телефона: довша сторона 1280 px досить, а 1080p рендериться втричі довше
MAX_RENDER_SIDE = 1280
# Кирилицю cv2.putText не малює, тому текст — через Pillow з TTF-шрифтом.
# RENDER_FONT — свій шлях (наприклад, у Docker-образі); далі типові місця на Windows / Linux / macOS
FONT_CANDIDATES = (
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
)


def find_font(size):
    """TTF-шрифт з кирилицею або None (тоді відео буде без тексту)."""
    candidates = [os.environ.get("RENDER_FONT"), *FONT_CANDIDATES]
    for path in candidates:
        if not path or not Path(path).is_file():
            continue
        try:
            return ImageFont.truetype(path, size)
        except OSError:  # битий файл або не TTF — пробуємо наступний
            logger.warning("Шрифт не відкрився: %s", path)
    return None


def reps_done(result, t):
    """Скільки повторень уже завершилось на момент t (секунди)."""
    return sum(rep["end_s"] <= t for rep in result["reps"])


def active_mistakes(result, t):
    """Коди помилок, найгірший момент яких не далі HIGHLIGHT_WINDOW_S від t (без повторів, за порядком)."""
    codes = []
    for rep in result["reps"]:
        for mistake in rep["mistakes"]:
            near = abs(mistake["worst_s"] - t) <= HIGHLIGHT_WINDOW_S + 1e-9
            if near and mistake["code"] not in codes:
                codes.append(mistake["code"])
    return codes


def render_video(video_path, out_path, poses, timestamps_ms, fps, result, exercise, side):
    """Пише out_path з лініями тіла; повертає текст попередження для користувача або None.

    poses і timestamps_ms — по кадрах, як їх дає core.analysis.extract_poses.
    ValueError — вихідне відео не відкривається, немає кадрів або не вдалося створити файл.
    Тимчасовий файл прибирається за будь-якого результату.
    """
    out_path = Path(out_path)
    temp_path = out_path.with_name(out_path.stem + ".tmp.mp4")
    cap = cv2.VideoCapture(str(video_path))
    writer = None
    try:
        if not cap.isOpened():
            raise ValueError(f"Не вдалося відкрити відео: {Path(video_path).name}")
        for pose, timestamp_ms in zip(poses, timestamps_ms):
            success, frame = cap.read()
            if not success:
                break
            if writer is None:
                # Розмір — з першого кадру, а не з метаданих (поворот у відео з телефона)
                width, height = _render_size(frame.shape[1], frame.shape[0])
                writer = cv2.VideoWriter(str(temp_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
                if not writer.isOpened():
                    raise ValueError("Не вдалося створити відео з лініями тіла")
                font = find_font(max(MIN_FONT_SIZE, int(height * FONT_SIZE_RATIO)))
                smoother = LandmarkSmoother(width, height)
            if frame.shape[1] != width or frame.shape[0] != height:
                frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
            writer.write(_render_frame(frame, pose, timestamp_ms, smoother, font, result, exercise, side))
        if writer is None:
            raise ValueError("У відео немає кадрів для рендера")
        writer.release()
        writer = None
        return _encode_for_browser(temp_path, out_path)
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        temp_path.unlink(missing_ok=True)


def _render_size(width, height):
    """Розмір вихідного відео: не більше MAX_RENDER_SIDE по довшій стороні, парні сторони (вимога H.264)."""
    scale = min(1.0, MAX_RENDER_SIDE / max(width, height, 1))
    return int(width * scale) // 2 * 2, int(height * scale) // 2 * 2


def _render_frame(frame, pose, timestamp_ms, smoother, font, result, exercise, side):
    t = timestamp_ms / 1000
    codes = active_mistakes(result, t)
    if pose is not None:
        # Згладжуємо лише намальований скелет, як у core/video_processing.py; метрики — із сирих поз
        drawn = smoother(pose, timestamp_ms)
        draw_skeleton(frame, drawn)
        for code in codes:
            _highlight(frame, drawn, exercise.MISTAKE_JOINTS[code], side)
    if font is None:
        return frame
    lines = [(f"Повторень: {reps_done(result, t)}", TEXT_COLOR_RGB)]
    lines += [(exercise.MISTAKE_NAMES[code], MISTAKE_COLOR_RGB) for code in codes]
    return draw_text_lines(frame, lines, font)


def _highlight(frame, pose, joints, side):
    """Червоні товсті лінії між точками частини тіла з помилкою (лише видимі сегменти)."""
    height, width = frame.shape[:2]
    thickness = max(3, int(height * LINE_THICKNESS_RATIO))
    indices = [SIDE_LANDMARKS[side][name] for name in joints]
    for start, end in zip(indices, indices[1:]):
        a, b = pose[start], pose[end]
        if a.visibility < MIN_VISIBILITY or b.visibility < MIN_VISIBILITY:
            continue
        cv2.line(frame, (int(a.x * width), int(a.y * height)), (int(b.x * width), int(b.y * height)),
                 MISTAKE_COLOR_BGR, thickness)


def draw_text_lines(frame, lines, font):
    """Рядки тексту в лівому верхньому куті на напівпрозорій підкладці.

    Через Pillow проганяємо лише прямокутник з текстом, а не весь кадр: на 1080p це в рази швидше.
    """
    height, width = frame.shape[:2]
    margin = int(height * TEXT_MARGIN_RATIO)
    line_height = int(font.size * 1.3)
    text_width = max(font.getlength(text) for text, _ in lines)
    box_width = min(width, int(text_width) + 2 * margin)
    box_height = min(height, len(lines) * line_height + 2 * margin)

    region = Image.fromarray(cv2.cvtColor(frame[:box_height, :box_width], cv2.COLOR_BGR2RGB)).convert("RGBA")
    overlay = Image.new("RGBA", region.size, TEXT_BACKGROUND_RGBA)
    draw = ImageDraw.Draw(overlay)
    for row, (text, color) in enumerate(lines):
        draw.text((margin, margin + row * line_height), text, font=font, fill=color)
    combined = Image.alpha_composite(region, overlay).convert("RGB")
    frame[:box_height, :box_width] = cv2.cvtColor(np.asarray(combined), cv2.COLOR_RGB2BGR)
    return frame


def _encode_for_browser(temp_path, out_path):
    """mp4v → H.264: ffmpeg, якщо є; інакше OpenCV з кодеком avc1; інакше лишаємо mp4v з попередженням.

    ValueError, якщо тимчасовий файл порожній (нічого не записалось).
    """
    if not temp_path.is_file() or temp_path.stat().st_size == 0:
        raise ValueError("Відео з лініями тіла порожнє")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        for preset, threads in FFMPEG_ATTEMPTS:
            if _run_ffmpeg(ffmpeg, temp_path, out_path, preset, threads):
                return None
    if _reencode_with_opencv(temp_path, out_path, "avc1"):
        return None
    temp_path.replace(out_path)
    return "Відео з лініями тіла збережено в кодеку, який браузер може не відтворити (не вдалося перекодувати в H.264)."


def _run_ffmpeg(ffmpeg, temp_path, out_path, preset, threads):
    """Одна спроба перекодувати в H.264; True, якщо вийшло."""
    # Абсолютні шляхи: ім'я, що починається з «-», ffmpeg прийняв би за параметр.
    # -nostdin і stdin=DEVNULL: у фоновому воркері ffmpeg не має чекати на термінал
    command = [ffmpeg, "-nostdin", "-y", "-loglevel", "error", "-i", str(temp_path.resolve()),
               "-c:v", "libx264", "-preset", preset, "-threads", threads, "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(out_path.resolve())]
    try:
        subprocess.run(command, check=True, capture_output=True, stdin=subprocess.DEVNULL,
                       timeout=FFMPEG_TIMEOUT_S)
        return True
    except subprocess.CalledProcessError as error:
        # Від'ємний код — процес вбито сигналом (-9 — OOM), тоді stderr порожній
        logger.warning("ffmpeg (preset %s) не перекодував відео, код %s: %s", preset, error.returncode,
                       error.stderr.decode(errors="replace").strip())
    except (subprocess.TimeoutExpired, OSError):
        logger.warning("ffmpeg (preset %s) не перекодував відео", preset, exc_info=True)
    return False


def _reencode_with_opencv(source, target, fourcc):
    cap = cv2.VideoCapture(str(source))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    size = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    writer = cv2.VideoWriter(str(target), cv2.VideoWriter_fourcc(*fourcc), fps, size)
    if not writer.isOpened():
        cap.release()
        return False
    try:
        while True:
            success, frame = cap.read()
            if not success:
                break
            writer.write(frame)
    finally:
        cap.release()
        writer.release()
    return True
