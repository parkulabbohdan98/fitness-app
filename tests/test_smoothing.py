import numpy as np

from core.smoothing import (
    LandmarkSmoother,
    MovingAverage,
    OneEuroFilter,
    drop_low_visibility,
    fill_gaps,
    landmarks_to_array,
    preprocess_series,
    smooth_series,
)

WIDTH, HEIGHT = 640, 480
FPS = 30


def make_series(frames=120, noise=0.003, seed=0):
    """Синусоїда руху для всіх 33 точок + гаусів шум."""
    rng = np.random.default_rng(seed)
    t = np.arange(frames) / FPS
    clean = np.zeros((frames, 33, 4))
    clean[..., 0] = 0.5
    clean[..., 1] = 0.5 + 0.2 * np.sin(2 * np.pi * 0.5 * t)[:, None]
    clean[..., 3] = 1.0
    noisy = clean.copy()
    noisy[..., :2] += rng.normal(0, noise, size=noisy[..., :2].shape)
    timestamps_ms = t * 1000
    return clean, noisy, timestamps_ms


def jitter(series):
    return np.std(np.diff(series[:, :, 1], n=2, axis=0))


def test_one_euro_reduces_jitter():
    _, noisy, ts = make_series()
    smoothed = smooth_series(noisy, ts, WIDTH, HEIGHT, "one_euro")
    assert jitter(smoothed) < jitter(noisy) * 0.5


def test_moving_average_reduces_jitter():
    _, noisy, ts = make_series()
    smoothed = smooth_series(noisy, ts, WIDTH, HEIGHT, "moving_average")
    assert jitter(smoothed) < jitter(noisy) * 0.5


def test_smoothing_keeps_z_and_visibility():
    _, noisy, ts = make_series()
    noisy[..., 2] = 0.1
    smoothed = smooth_series(noisy, ts, WIDTH, HEIGHT)
    assert np.array_equal(smoothed[..., 2:], noisy[..., 2:])


def test_one_euro_follows_fast_motion():
    flt = OneEuroFilter()
    out = [flt(np.array([float(i * 10)]), i / FPS)[0] for i in range(60)]
    # постійна швидкість: відставання невелике, а не накопичується
    assert abs(out[-1] - 590) < 30


def test_one_euro_holds_last_value_on_nan():
    flt = OneEuroFilter()
    flt(np.array([1.0]), 0.0)
    held = flt(np.array([1.0]), 1 / FPS)
    out = flt(np.array([np.nan]), 2 / FPS)
    assert out[0] == held[0]


def test_moving_average_ignores_nan():
    avg = MovingAverage(window=3)
    avg(np.array([1.0]))
    out = avg(np.array([np.nan]))
    assert out[0] == 1.0


def test_drop_low_visibility_marks_nan():
    _, noisy, _ = make_series(frames=5)
    noisy[2, 7, 3] = 0.1
    result = drop_low_visibility(noisy, min_visibility=0.5)
    assert np.isnan(result[2, 7, :2]).all()
    assert not np.isnan(result[1, 7, :2]).any()
    assert not np.isnan(noisy[2, 7, :2]).any()  # вхід не змінюється


def test_fill_gaps_fills_short_and_keeps_long():
    series = np.zeros((30, 33, 4))
    series[:, 0, 0] = np.arange(30, dtype=float)
    series[5:8, 0, 0] = np.nan  # короткий пропуск
    series[15:28, 0, 0] = np.nan  # довгий пропуск
    result = fill_gaps(series, max_gap=10)
    assert np.allclose(result[5:8, 0, 0], [5, 6, 7])
    assert np.isnan(result[15:28, 0, 0]).all()


def test_fill_gaps_does_not_extrapolate_edges():
    series = np.zeros((10, 33, 4))
    series[:3, 0, 0] = np.nan
    result = fill_gaps(series, max_gap=10)
    assert np.isnan(result[:3, 0, 0]).all()


def test_preprocess_series_keeps_long_gaps_nan():
    _, noisy, ts = make_series(frames=60)
    noisy[10:40, 5, 3] = 0.0
    result = preprocess_series(noisy, ts, WIDTH, HEIGHT)
    assert np.isnan(result[10:40, 5, :2]).all()
    assert not np.isnan(result[:, 6, :2]).any()


class FakePoint:
    def __init__(self, x, y, z=0.0, visibility=1.0):
        self.x, self.y, self.z, self.visibility = x, y, z, visibility


def test_landmark_smoother_streaming_reduces_jitter():
    _, noisy, ts = make_series()
    smoother = LandmarkSmoother(WIDTH, HEIGHT)
    out = np.empty_like(noisy)
    for i in range(len(noisy)):
        pose = [FakePoint(*row) for row in noisy[i]]
        out[i] = landmarks_to_array(smoother(pose, ts[i]))
    assert jitter(out) < jitter(noisy) * 0.5


def test_landmark_smoother_holds_value_for_low_visibility():
    smoother = LandmarkSmoother(WIDTH, HEIGHT)
    good = [FakePoint(0.5, 0.5) for _ in range(33)]
    bad = [FakePoint(0.9, 0.9, visibility=0.1) for _ in range(33)]
    first = smoother(good, 0)
    held = smoother(bad, 33)
    assert held[0].x == first[0].x
    assert held[0].visibility == 0.1
