import cv2
import numpy as np
import pytest

from core.exercises import squats
from core.keyframes import (
    BOTTOM,
    MAX_NORMAL_FRAMES,
    MISTAKE,
    NORMAL,
    blur_face,
    render_keyframes,
    select_keyframes,
)
from core.smoothing import Landmark

FPS = 10


def rep(index, start, bottom, end, mistakes=()):
    return {"index": index, "start_s": start, "bottom_s": bottom, "end_s": end, "metrics": {},
            "mistakes": list(mistakes)}


def mistake(code, time_s, confidence=0.9, excess=10.0):
    return {"code": code, "value": 30.0, "limit": 15, "excess": excess, "worst_s": time_s,
            "frame": int(round(time_s * FPS)), "confidence": confidence}


def result_with(reps):
    return {"fps": FPS, "reps": reps}


def test_mistake_at_the_bottom_is_one_frame_not_two():
    selection = select_keyframes(result_with([rep(1, 0.0, 1.0, 2.0, [mistake("shallow_depth", 1.0)])]))
    kinds = [(entry["kind"], entry["codes"]) for entry in selection]
    # Нормального повторення немає — для порівняння береться початок першого (стоїть)
    assert kinds == [(NORMAL, []), (MISTAKE, ["shallow_depth"])]


def test_clean_reps_give_at_most_two_normal_frames():
    reps = [rep(i, i * 2.0, i * 2.0 + 1, i * 2.0 + 2) for i in range(1, 6)]
    selection = select_keyframes(result_with(reps))
    assert [entry["kind"] for entry in selection] == [NORMAL] * MAX_NORMAL_FRAMES


def test_limit_keeps_the_most_confident_mistakes():
    reps = [rep(1, 0.0, 1.0, 2.0)]
    reps += [rep(i, i * 2.0, i * 2.0 + 1, i * 2.0 + 2, [mistake("forward_lean", i * 2.0 + 0.5, confidence=i / 10)])
             for i in range(2, 9)]
    selection = select_keyframes(result_with(reps), max_frames=4)
    assert len(selection) == 4
    mistake_reps = sorted(entry["rep"] for entry in selection if entry["kind"] == MISTAKE)
    assert mistake_reps == [6, 7, 8]  # найвищі впевненості
    assert [entry["frame"] for entry in selection] == sorted(entry["frame"] for entry in selection)


def test_bottoms_of_bad_reps_are_added_when_there_is_room():
    reps = [rep(1, 0.0, 1.0, 2.0, [mistake("forward_lean", 0.4)])]
    selection = select_keyframes(result_with(reps))
    assert {entry["kind"] for entry in selection} == {NORMAL, MISTAKE, BOTTOM}


def pose_with_face(x, y, visibility=1.0):
    pose = [Landmark(0.5, 0.9, 0.0, 0.0) for _ in range(33)]
    for i in range(11):
        pose[i] = Landmark(x + 0.01 * (i % 3), y + 0.01 * (i % 2), 0.0, visibility)
    return pose


def test_face_is_pixelated_and_the_rest_is_untouched():
    frame = np.random.default_rng(0).integers(0, 255, (200, 200, 3), dtype=np.uint8)
    original = frame.copy()
    blur_face(frame, pose_with_face(0.5, 0.2))
    head = frame[30:50, 90:110]
    assert not np.array_equal(head, original[30:50, 90:110])
    assert np.array_equal(frame[150:, :], original[150:, :])


def test_invisible_face_is_not_blurred():
    frame = np.full((100, 100, 3), 7, dtype=np.uint8)
    blur_face(frame, pose_with_face(0.5, 0.2, visibility=0.0))
    assert (frame == 7).all()


def test_render_writes_jpeg_for_each_selected_frame(tmp_path):
    video = tmp_path / "set.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (320, 240))
    for i in range(30):
        writer.write(np.full((240, 320, 3), i * 8, dtype=np.uint8))
    writer.release()
    selection = select_keyframes(result_with([rep(1, 0.0, 1.0, 2.0, [mistake("shallow_depth", 1.5)])]))
    poses = [pose_with_face(0.5, 0.2)] * 30
    series = {name: [42.0] * 30 for name in squats.SERIES_NAMES}
    manifest = render_keyframes(video, tmp_path, selection, poses, series, {"fps": FPS}, squats, "left")
    assert [entry["frame"] for entry in manifest] == [entry["frame"] for entry in selection]
    for entry in manifest:
        image = cv2.imread(str(tmp_path / entry["file"]))
        assert image is not None and image.shape[1] == 320
        assert entry["angles"]["knee"] == pytest.approx(42.0)
