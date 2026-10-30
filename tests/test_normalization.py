import numpy as np
import pytest

from core.normalization import TorsoNormalizer, normalize_series, torso_length

WIDTH, HEIGHT = 640, 480


def make_pose(shoulder_y=0.3, hip_y=0.6, x=0.5):
    """Проста поза: плечі та стегна в одній вертикалі, решта точок на місці стегон."""
    pose = np.zeros((33, 4))
    pose[:, 0] = x
    pose[:, 1] = hip_y
    pose[:, 3] = 1.0
    pose[[11, 12], 1] = shoulder_y
    return pose


def make_series(frames=10, **kwargs):
    return np.stack([make_pose(**kwargs) for _ in range(frames)])


def to_px(series):
    return series[..., :2] * np.array([WIDTH, HEIGHT])


def test_torso_length_in_pixels():
    length = torso_length(to_px(make_pose()))
    assert length == pytest.approx(0.3 * HEIGHT)


def test_hips_become_origin_and_torso_is_one():
    result = normalize_series(make_series(), WIDTH, HEIGHT)
    assert np.allclose(result[:, [23, 24], :2], 0)
    shoulders = result[:, [11, 12], :2].mean(axis=1)
    assert np.allclose(np.linalg.norm(shoulders, axis=-1), 1.0)


def test_invariant_to_shift_and_scale():
    base = make_series(shoulder_y=0.3, hip_y=0.6, x=0.5)
    # людина далі від камери (вдвічі менша) і зсунута в кадрі
    far = make_series(shoulder_y=0.45, hip_y=0.6, x=0.3)
    far[..., 0] = 0.3 + (base[..., 0] - 0.5) / 2
    a = normalize_series(base, WIDTH, HEIGHT)
    b = normalize_series(far, WIDTH, HEIGHT)
    assert np.allclose(a[..., 1], b[..., 1])


def test_uses_median_torso_over_series():
    series = make_series(frames=11)
    series[0, [11, 12], 1] = 0.1  # викид в одному кадрі
    result = normalize_series(series, WIDTH, HEIGHT)
    shoulders = result[5, [11, 12], :2].mean(axis=0)
    assert np.linalg.norm(shoulders) == pytest.approx(1.0)


def test_keeps_z_and_visibility():
    series = make_series()
    series[..., 2] = 0.2
    result = normalize_series(series, WIDTH, HEIGHT)
    assert np.array_equal(result[..., 2:], series[..., 2:])


def test_raises_when_torso_unknown():
    series = make_series()
    series[:, [11, 12], :2] = np.nan
    with pytest.raises(ValueError):
        normalize_series(series, WIDTH, HEIGHT)


class FakePoint:
    def __init__(self, x, y, z, visibility):
        self.x, self.y, self.z, self.visibility = x, y, z, visibility


def as_pose(array):
    return [FakePoint(*row) for row in array]


def test_streaming_matches_series_on_static_pose():
    series = make_series(frames=5)
    expected = normalize_series(series, WIDTH, HEIGHT)
    normalizer = TorsoNormalizer(WIDTH, HEIGHT)
    for i in range(5):
        out = normalizer(as_pose(series[i]))
    assert np.allclose(out, expected[-1])


def test_streaming_returns_nan_without_torso():
    pose = make_pose()
    pose[[11, 12], 3] = 0.1
    out = TorsoNormalizer(WIDTH, HEIGHT)(as_pose(pose))
    assert np.isnan(out[:, :2]).all()
