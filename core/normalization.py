"""Нормалізація ключових точок: початок координат у стегнах, масштаб — довжина тулуба.

Так координати не залежать від відстані до камери та положення людини в кадрі.
Довжину тулуба рахуємо в пікселях, щоб не спотворити пропорції через
співвідношення сторін кадру. Очікується серія після `core.smoothing`
(ненадійні точки — NaN).
"""
from collections import deque

import numpy as np

from core.drawing import MIN_VISIBILITY
from core.smoothing import landmarks_to_array

SHOULDERS = (11, 12)
HIPS = (23, 24)

# Менша довжина тулуба вважається виродженою
MIN_TORSO_PX = 1e-6

# Вікно (кадрів) для біжучої медіани тулуба в потоці
TORSO_WINDOW = 30


def _centers(points):
    shoulders = points[..., list(SHOULDERS), :].mean(axis=-2)
    hips = points[..., list(HIPS), :].mean(axis=-2)
    return shoulders, hips


def torso_length(points):
    """Довжина тулуба: від середини плечей до середини стегон. points: (..., 33, 2)."""
    shoulders, hips = _centers(points)
    return np.linalg.norm(shoulders - hips, axis=-1)


def normalize_series(landmarks, width, height):
    """Нормалізує серію (T, 33, 4): центр — стегна, масштаб — медіана тулуба по серії."""
    scale_xy = np.array([width, height], dtype=float)
    points = np.asarray(landmarks, dtype=float)[..., :2] * scale_xy

    lengths = torso_length(points)
    lengths = lengths[np.isfinite(lengths)]
    if lengths.size == 0 or np.median(lengths) < MIN_TORSO_PX:
        raise ValueError("Не вдалося визначити довжину тулуба: плечі або стегна не видно")
    torso = np.median(lengths)

    _, hips = _centers(points)
    result = np.array(landmarks, dtype=float)
    result[..., :2] = (points - hips[:, None, :]) / torso
    return result


class TorsoNormalizer:
    """Потокова нормалізація: масштаб — біжуча медіана тулуба за останні кадри."""

    def __init__(self, width, height, window=TORSO_WINDOW, min_visibility=MIN_VISIBILITY):
        self._scale = np.array([width, height], dtype=float)
        self._min_visibility = min_visibility
        self._lengths = deque(maxlen=window)

    def __call__(self, pose):
        """Приймає 33 точки MediaPipe, повертає масив (33, 4) з нормалізованими x, y."""
        raw = landmarks_to_array(pose)
        points = raw[:, :2] * self._scale
        points[raw[:, 3] < self._min_visibility] = np.nan

        length = torso_length(points)
        if np.isfinite(length) and length >= MIN_TORSO_PX:
            self._lengths.append(length)

        result = raw.copy()
        if not self._lengths:
            result[:, :2] = np.nan
            return result

        _, hips = _centers(points)
        if np.isnan(hips).any():
            result[:, :2] = np.nan
            return result
        result[:, :2] = (points - hips) / np.median(self._lengths)
        return result
