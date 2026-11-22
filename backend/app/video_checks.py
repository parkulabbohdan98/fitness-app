"""Перевірки завантаженого відео до того, як воно потрапить у чергу."""

from pathlib import Path

import cv2

ALLOWED_EXTENSIONS = (".mp4", ".mov", ".webm", ".avi")


def extension_of(filename: str | None) -> str | None:
    """Розширення в нижньому регістрі, якщо воно дозволене; інакше None."""
    if not filename:
        return None
    ext = Path(filename).suffix.lower()
    return ext if ext in ALLOWED_EXTENSIONS else None


def video_duration_s(path: str) -> float | None:
    """Тривалість відео в секундах.

    ValueError — файл не читається як відео. None — тривалість невідома (так буває з .webm
    з MediaRecorder: у метаданих немає кількості кадрів), тоді перевірку пропускаємо.
    """
    cap = cv2.VideoCapture(path)
    try:
        if not cap.isOpened():
            raise ValueError("Не вдалося прочитати відео: файл пошкоджений або формат не підтримується")
        ok, _ = cap.read()
        if not ok:
            raise ValueError("Не вдалося прочитати відео: у файлі немає кадрів")
        fps = cap.get(cv2.CAP_PROP_FPS)
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if fps and fps > 0 and frames and frames > 0 and fps < 1000:
            return float(frames / fps)
        return None
    finally:
        cap.release()
