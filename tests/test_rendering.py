import cv2
import numpy as np
import pytest

from core import rendering
from core.exercises import squats
from core.rendering import active_mistakes, render_video, reps_done
from core.smoothing import Landmark

RESULT = {
    "reps": [
        {"index": 1, "start_s": 0.0, "bottom_s": 0.5, "end_s": 1.0,
         "mistakes": [{"code": "shallow_depth", "worst_s": 0.5}]},
        {"index": 2, "start_s": 1.0, "bottom_s": 1.5, "end_s": 2.0, "mistakes": []},
    ],
}


# --- що показувати в момент t ---

def test_reps_done_counts_reps_finished_by_time():
    assert reps_done(RESULT, 0.4) == 0
    assert reps_done(RESULT, 1.0) == 1
    assert reps_done(RESULT, 5.0) == 2


def test_mistake_is_highlighted_only_near_its_worst_moment():
    assert active_mistakes(RESULT, 0.5) == ["shallow_depth"]
    assert active_mistakes(RESULT, 0.5 + rendering.HIGHLIGHT_WINDOW_S) == ["shallow_depth"]
    assert active_mistakes(RESULT, 0.5 + rendering.HIGHLIGHT_WINDOW_S + 0.01) == []
    assert active_mistakes(RESULT, 1.5) == []


def test_same_mistake_in_overlapping_windows_is_listed_once():
    result = {"reps": [
        {"end_s": 1.0, "mistakes": [{"code": "forward_lean", "worst_s": 0.9}]},
        {"end_s": 2.0, "mistakes": [{"code": "forward_lean", "worst_s": 1.2}]},
    ]}
    assert active_mistakes(result, 1.0) == ["forward_lean"]


def test_render_size_limits_long_side_and_keeps_even_dimensions():
    assert rendering._render_size(1920, 1080) == (1280, 720)
    assert rendering._render_size(1080, 1920) == (720, 1280)
    assert rendering._render_size(641, 361) == (640, 360)


# --- запис відео ---

def write_video(path, frames=12, size=(96, 64), fps=10):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for i in range(frames):
        writer.write(np.full((size[1], size[0], 3), 20 * i % 255, dtype=np.uint8))
    writer.release()
    return [i * 1000 / fps for i in range(frames)]


def pose_at_center():
    return [Landmark(0.5, 0.5, 0.0, 1.0) for _ in range(33)]


def read_frame_count(path):
    cap = cv2.VideoCapture(str(path))
    count = 0
    while cap.read()[0]:
        count += 1
    cap.release()
    return count


def test_render_video_writes_every_frame(tmp_path):
    source = tmp_path / "in.mp4"
    timestamps = write_video(source)
    poses = [pose_at_center() if i % 3 else None for i in range(len(timestamps))]
    out = tmp_path / "rendered.mp4"
    warning = render_video(source, out, poses, timestamps, 10, RESULT, squats, "left")
    assert out.is_file()
    assert read_frame_count(out) == len(timestamps)
    assert warning is None or isinstance(warning, str)
    assert not list(tmp_path.glob("*.tmp.mp4")), "тимчасовий файл має бути прибраний"


def test_render_video_works_without_font(tmp_path, monkeypatch):
    monkeypatch.setattr(rendering, "find_font", lambda size: None)
    source = tmp_path / "in.mp4"
    timestamps = write_video(source, frames=5)
    out = tmp_path / "rendered.mp4"
    render_video(source, out, [pose_at_center()] * 5, timestamps, 10, RESULT, squats, "left")
    assert read_frame_count(out) == 5


def test_render_video_rejects_unreadable_source(tmp_path):
    with pytest.raises(ValueError):
        render_video(tmp_path / "missing.mp4", tmp_path / "out.mp4", [], [], 10, RESULT, squats, "left")


# --- знахідки рев'ю ---

def test_broken_render_font_falls_back_to_system_font(tmp_path, monkeypatch):
    broken = tmp_path / "broken.ttf"
    broken.write_bytes(b"not a font")
    monkeypatch.setenv("RENDER_FONT", str(broken))
    rendering.find_font(20)  # не має падати; повертає системний шрифт або None


def test_render_without_frames_raises_and_leaves_no_temp_file(tmp_path):
    source = tmp_path / "in.mp4"
    write_video(source, frames=3)
    with pytest.raises(ValueError):
        render_video(source, tmp_path / "rendered.mp4", [], [], 10, RESULT, squats, "left")
    assert not list(tmp_path.glob("*.tmp.mp4"))


def test_encode_rejects_empty_temp_file(tmp_path):
    empty = tmp_path / "x.tmp.mp4"
    empty.write_bytes(b"")
    with pytest.raises(ValueError):
        rendering._encode_for_browser(empty, tmp_path / "out.mp4")
