"""Відкидання ненадійних точок і згладжування траєкторій ключових точок.

Серія ключових точок — масив numpy форми (T, 33, 4): x, y, z, visibility.
Координати x, y нормалізовані до [0, 1] (як віддає MediaPipe); z і visibility
функції не змінюють. Згладжування рахується в пікселях, щоб параметри
фільтра не залежали від співвідношення сторін кадру.
"""
from collections import deque, namedtuple

import numpy as np

from core.drawing import MIN_VISIBILITY

# Параметри One Euro (стартові значення для відео ~30 FPS)
ONE_EURO_MIN_CUTOFF = 1.0
ONE_EURO_BETA = 0.007
ONE_EURO_D_CUTOFF = 1.0

# Вікно ковзного середнього (кадрів)
MOVING_AVERAGE_WINDOW = 5

# Найдовший пропуск (кадрів), який ще заповнюємо інтерполяцією
MAX_GAP = 10

Landmark = namedtuple("Landmark", "x y z visibility")


def landmarks_to_array(pose):
    """Перетворює 33 точки MediaPipe на масив (33, 4): x, y, z, visibility."""
    return np.array([[p.x, p.y, p.z, p.visibility] for p in pose], dtype=float)


class OneEuroFilter:
    """Фільтр One Euro: сильне згладжування на повільному русі, мало лагу на швидкому.

    Працює над масивом довільної форми. NaN на вході означає «точки немає»:
    стан фільтра для неї не оновлюється, повертається останнє значення.
    """

    def __init__(
        self,
        min_cutoff=ONE_EURO_MIN_CUTOFF,
        beta=ONE_EURO_BETA,
        d_cutoff=ONE_EURO_D_CUTOFF,
    ):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x_prev = None
        self._dx_prev = None
        self._t_prev = None

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x, t):
        """x — нове значення, t — час у секундах (має зростати)."""
        x = np.asarray(x, dtype=float)
        if self._x_prev is None:
            self._x_prev = np.full_like(x, np.nan)
            self._dx_prev = np.zeros_like(x)
            dt = 1.0
        else:
            dt = t - self._t_prev
            if dt <= 0:
                return self._x_prev.copy()
        self._t_prev = t

        valid = ~np.isnan(x)
        first = valid & np.isnan(self._x_prev)

        with np.errstate(invalid="ignore"):
            dx = np.where(valid & ~first, (x - self._x_prev) / dt, 0.0)
            a_d = self._alpha(self.d_cutoff, dt)
            dx_hat = np.where(valid, a_d * dx + (1 - a_d) * self._dx_prev, self._dx_prev)
            a = self._alpha(self.min_cutoff + self.beta * np.abs(dx_hat), dt)
            x_hat = np.where(
                first,
                x,
                np.where(valid, a * x + (1 - a) * self._x_prev, self._x_prev),
            )

        self._x_prev = x_hat
        self._dx_prev = dx_hat
        return x_hat.copy()


class MovingAverage:
    """Ковзне середнє по останніх `window` кадрах (NaN ігноруються)."""

    def __init__(self, window=MOVING_AVERAGE_WINDOW):
        self._buffer = deque(maxlen=window)

    def __call__(self, x, t=None):
        self._buffer.append(np.asarray(x, dtype=float))
        stack = np.stack(self._buffer)
        valid = ~np.isnan(stack)
        count = valid.sum(axis=0)
        total = np.where(valid, stack, 0.0).sum(axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(count > 0, total / count, np.nan)


METHODS = {
    "one_euro": OneEuroFilter,
    "moving_average": MovingAverage,
}


def _make_filter(method, **params):
    if method not in METHODS:
        raise ValueError(f"Невідомий метод згладжування: {method}")
    return METHODS[method](**params)


def drop_low_visibility(landmarks, min_visibility=MIN_VISIBILITY):
    """Ставить NaN в x, y для точок, у яких visibility нижче порога."""
    result = np.array(landmarks, dtype=float)
    result[landmarks[..., 3] < min_visibility, :2] = np.nan
    return result


def _fill_gaps_1d(values, max_gap):
    nan = np.isnan(values)
    if not nan.any() or nan.all():
        return values
    index = np.arange(len(values))
    interpolated = np.interp(index, index[~nan], values[~nan])
    result = values.copy()
    i = 0
    while i < len(values):
        if not nan[i]:
            i += 1
            continue
        j = i
        while j < len(values) and nan[j]:
            j += 1
        # заповнюємо лише короткі пропуски з відомими краями з обох боків
        if i > 0 and j < len(values) and j - i <= max_gap:
            result[i:j] = interpolated[i:j]
        i = j
    return result


def fill_gaps(landmarks, max_gap=MAX_GAP):
    """Лінійно інтерполює пропуски (NaN) у x, y не довші за `max_gap` кадрів."""
    result = np.array(landmarks, dtype=float)
    for point in range(result.shape[1]):
        for channel in (0, 1):
            result[:, point, channel] = _fill_gaps_1d(result[:, point, channel], max_gap)
    return result


def smooth_series(landmarks, timestamps_ms, width, height, method="one_euro", **params):
    """Згладжує всю серію (T, 33, 4). NaN, що лишилися після заповнення, зберігаються."""
    scale = np.array([width, height], dtype=float)
    points = np.asarray(landmarks, dtype=float)[..., :2] * scale
    filt = _make_filter(method, **params)

    smoothed = np.empty_like(points)
    for i, t_ms in enumerate(timestamps_ms):
        smoothed[i] = filt(points[i], t_ms / 1000)
    smoothed[np.isnan(points)] = np.nan

    result = np.array(landmarks, dtype=float)
    result[..., :2] = smoothed / scale
    return result


def preprocess_series(
    landmarks,
    timestamps_ms,
    width,
    height,
    method="one_euro",
    min_visibility=MIN_VISIBILITY,
    max_gap=MAX_GAP,
    **params,
):
    """Повний конвеєр для серії: відкинути низьку visibility, заповнити пропуски, згладити."""
    cleaned = drop_low_visibility(landmarks, min_visibility)
    filled = fill_gaps(cleaned, max_gap)
    return smooth_series(filled, timestamps_ms, width, height, method, **params)


class LandmarkSmoother:
    """Потокове згладжування однієї пози покадрово (для відео в реальному часі)."""

    def __init__(self, width, height, method="one_euro", min_visibility=MIN_VISIBILITY, **params):
        self._scale = np.array([width, height], dtype=float)
        self._min_visibility = min_visibility
        self._filter = _make_filter(method, **params)
        self._last = None

    def __call__(self, pose, timestamp_ms):
        """Приймає 33 точки MediaPipe, повертає список `Landmark` зі згладженими x, y."""
        raw = landmarks_to_array(pose)
        points = raw[:, :2] * self._scale
        reliable = points.copy()
        reliable[raw[:, 3] < self._min_visibility] = np.nan

        smoothed = self._filter(reliable, timestamp_ms / 1000)
        # для ненадійних точок тримаємо останнє значення
        fallback = points if self._last is None else self._last
        smoothed = np.where(np.isnan(smoothed), fallback, smoothed)
        self._last = smoothed

        xy = smoothed / self._scale
        return [
            Landmark(xy[i, 0], xy[i, 1], raw[i, 2], raw[i, 3]) for i in range(len(raw))
        ]
