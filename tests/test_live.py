import json
import math

import pytest

from core.exercises import squats
from core.geometry import SIDE_LANDMARKS
from core.live import (
    CUE_COOLDOWN_MS,
    STATUS_CONFIRM_FRAMES,
    STATUS_COOLDOWN_MS,
    STATUS_TEXTS,
    LiveAnalyzer,
    StreamingRepCounter,
    landmarks_from_json,
)
from core.smoothing import Landmark

FPS = 15
FRAME_SIZE = (1000, 1000)
PERIOD = 40  # кадрів на одне присідання (~2.7 с при 15 кадрах/с)


def knee_angles(count, high=175.0, low=85.0, lead_in=20):
    """Кут коліна: стоїть, count присідань, стоїть."""
    mid, amplitude = (high + low) / 2, (high - low) / 2
    angles = [high] * lead_in
    angles += [mid + amplitude * math.cos(2 * math.pi * i / PERIOD) for i in range(count * PERIOD + 1)]
    return angles + [high] * lead_in


def squat_pose(knee_angle, shoulder_gap=0.0, ankle_visibility=1.0):
    """Поза збоку з заданим кутом коліна: гомілка вертикальна, корпус вертикальний над тазом.

    shoulder_gap — відстань між плечима по x (камера не збоку, якщо велика).
    """
    theta = math.radians(knee_angle)
    ankle, knee = (0.5, 0.9), (0.5, 0.7)
    hip = (knee[0] - 0.2 * math.sin(theta), knee[1] + 0.2 * math.cos(theta))
    shoulder = (hip[0], hip[1] - 0.25)
    ear = (shoulder[0] + 0.02, shoulder[1] - 0.05)
    points = {"ear": ear, "shoulder": shoulder, "elbow": shoulder, "wrist": shoulder,
              "hip": hip, "knee": knee, "ankle": ankle}
    pose = [Landmark(*shoulder, 0.0, 1.0) for _ in range(33)]
    for side, offset in (("left", -shoulder_gap / 2), ("right", shoulder_gap / 2)):
        for name, index in SIDE_LANDMARKS[side].items():
            x, y = points[name]
            if name == "shoulder":
                x += offset
            visibility = ankle_visibility if name == "ankle" else 1.0
            pose[index] = Landmark(x, y, 0.0, visibility)
    return pose


def run(analyzer, poses):
    """Проганяє пози з 15 кадрами/с; повертає всі повідомлення з часом кадру."""
    messages = []
    for i, pose in enumerate(poses):
        t_ms = i * 1000 / FPS
        messages += [(t_ms, message) for message in analyzer.update(pose, t_ms)]
    return messages


def of_type(messages, kind):
    return [message for _, message in messages if message["type"] == kind]


# --- landmarks_from_json ---

def test_landmarks_from_json_none_means_no_person():
    assert landmarks_from_json(None) is None


def test_landmarks_from_json_builds_33_landmarks():
    pose = landmarks_from_json([[0.5, 0.25, -0.1, 0.9]] * 33)
    assert len(pose) == 33
    assert pose[0] == Landmark(0.5, 0.25, -0.1, 0.9)


@pytest.mark.parametrize("points", [
    [[0.5, 0.5, 0.0, 1.0]] * 32,                       # не 33 точки
    [[0.5, 0.5, 0.0]] * 33,                            # не 4 числа
    [[0.5, "x", 0.0, 1.0]] * 33,                       # не число
    [[0.5, float("nan"), 0.0, 1.0]] * 33,              # NaN
    [[True, 0.5, 0.0, 1.0]] * 33,                      # bool — не число
    "points",
])
def test_landmarks_from_json_rejects_malformed_points(points):
    with pytest.raises(ValueError):
        landmarks_from_json(points)


# --- StreamingRepCounter ---

def count_reps(angles):
    counter = StreamingRepCounter()
    reps = [counter.update(i, angle) for i, angle in enumerate(angles)]
    reps.append(counter.flush())
    return [rep for rep in reps if rep is not None]


def test_counter_counts_full_squats():
    assert len(count_reps(knee_angles(5))) == 5


def test_counter_counts_shallow_squats_too():
    # Глибину оцінюють правила, а не лічильник — як у core.reps.find_reps
    assert len(count_reps(knee_angles(4, low=130))) == 4


def test_counter_ignores_standing_jitter():
    assert count_reps([175.0 + (1 if i % 2 else -1) for i in range(300)]) == []


def test_counter_closes_rep_at_the_top_not_at_the_threshold():
    angles = knee_angles(3)
    for rep in count_reps(angles):
        # Кінець повторення — верхня точка, щоб метрика «вгорі» бачила повне випрямлення
        assert angles[rep.end] > 170
        assert angles[rep.bottom] < 90


def test_counter_ignores_single_frame_tracking_spikes():
    standing = [175.0] * 200
    for i in range(30, 200, 40):
        standing[i] = 40.0  # трекінг на один кадр «зламав» коліно
    assert count_reps(standing) == []


def test_counter_skips_nan_frames():
    angles = knee_angles(3)
    angles[30:33] = [math.nan] * 3
    assert len(count_reps(angles)) == 3


# --- LiveAnalyzer: статус готовності ---

HOLD = STATUS_CONFIRM_FRAMES + 2  # кадрів, щоб статус точно прийняли


def test_status_no_person_then_ready():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    messages = run(analyzer, [None] * HOLD + [squat_pose(175)] * HOLD)
    codes = [message["code"] for message in of_type(messages, "status")]
    assert codes == ["no_person", "ready"]
    ready = of_type(messages, "status")[-1]
    assert ready == {"type": "status", "state": "ready", "code": "ready",
                     "text": STATUS_TEXTS["ready"], "audio": "status_ready.mp3"}


def test_status_not_side_view_when_shoulders_far_apart():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    statuses = of_type(run(analyzer, [squat_pose(175, shoulder_gap=0.2)] * HOLD), "status")
    assert [s["code"] for s in statuses] == ["not_side_view"]
    assert statuses[0]["state"] == "not_ready"


def test_status_not_full_body_when_ankle_not_visible():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    statuses = of_type(run(analyzer, [squat_pose(175, ankle_visibility=0.1)] * HOLD), "status")
    assert [s["code"] for s in statuses] == ["not_full_body"]


def test_single_bad_frame_does_not_flip_status():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    poses = [squat_pose(175)] * HOLD + [None] + [squat_pose(175)] * HOLD
    assert [s["code"] for s in of_type(run(analyzer, poses), "status")] == ["ready"]


def test_walking_to_the_spot_does_not_spam_statuses():
    # 4 с людина йде до місця: стан міняється кожні ~0.5 с, далі стоїть боком, але ноги поза кадром
    walking = [None, squat_pose(175, ankle_visibility=0.1), squat_pose(175, shoulder_gap=0.2)]
    poses = [walking[(i // 8) % 3] for i in range(4 * FPS)]
    poses += [squat_pose(175, ankle_visibility=0.1)] * (4 * FPS)
    messages = [(t, m) for t, m in run(LiveAnalyzer("squats", FRAME_SIZE), poses) if m["type"] == "status"]
    # Проміжні стани не тримались і секунди — їх не озвучено; лишився лише підсумковий
    assert [m["code"] for _, m in messages] == ["not_full_body"]


def test_not_ready_statuses_respect_the_cooldown_but_ready_does_not():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    poses = [None] * HOLD + [squat_pose(175, shoulder_gap=0.2)] * HOLD + [squat_pose(175)] * HOLD
    messages = [(t, m) for t, m in run(analyzer, poses) if m["type"] == "status"]
    codes = [m["code"] for _, m in messages]
    times = [t for t, m in messages if m["code"] != "ready"]
    # «Не боком» тримається недовго після «не бачу» — чекає паузу; «готово» приходить одразу
    assert codes[0] == "no_person" and codes[-1] == "ready"
    assert all(later - earlier >= STATUS_COOLDOWN_MS for earlier, later in zip(times, times[1:]))


# --- LiveAnalyzer: повторення, помилки, підказки ---

def test_good_squats_give_reps_without_cues():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    messages = run(analyzer, [squat_pose(angle) for angle in knee_angles(5)])
    reps = of_type(messages, "rep")
    assert [rep["count"] for rep in reps] == [1, 2, 3, 4, 5]
    assert all(rep["rep"]["mistakes"] == [] for rep in reps)
    assert all(rep["counted"] and rep["rep"]["reason"] is None for rep in reps)
    assert of_type(messages, "cue") == []
    assert analyzer.finish() == {"type": "summary", "rep_count": 5, "attempts": 5, "mistakes": []}


def test_shallow_squats_give_cues_with_cooldown():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    messages = run(analyzer, [squat_pose(angle) for angle in knee_angles(6, low=130)])
    reps = of_type(messages, "rep")
    assert len(reps) == 6
    for rep in reps:
        (mistake,) = rep["rep"]["mistakes"]
        assert mistake["code"] == "shallow_depth"
        assert mistake["limit"] == squats.THIGH_BOTTOM_MAX
        assert mistake["excess"] > 0
        # Стегно на ~40° від горизонталі — недобір глибини ≫ 10°, спроба не зараховується
        assert rep["counted"] is False
        assert rep["rep"]["reason"] == "mistakes"
    assert [rep["count"] for rep in reps] == [0] * 6
    cues = [(t, m) for t, m in messages if m["type"] == "cue"]
    assert 1 <= len(cues) < len(reps)
    assert cues[0][1] == {"type": "cue", "code": "shallow_depth", "text": squats.MISTAKE_CUES["shallow_depth"],
                          "audio": "shallow_depth.mp3"}
    times = [t for t, _ in cues]
    assert all(later - earlier >= CUE_COOLDOWN_MS for earlier, later in zip(times, times[1:]))


def test_summary_lists_video_mistakes_with_reps():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    run(analyzer, [squat_pose(angle) for angle in knee_angles(4, low=130)])
    summary = analyzer.finish()
    # Усі 4 спроби — глибоко недоприсіли: жодна не зарахована, але помилка в підсумку є
    assert summary["rep_count"] == 0
    assert summary["attempts"] == 4
    (mistake,) = summary["mistakes"]
    assert mistake["code"] == "shallow_depth"
    assert mistake["name"] == squats.MISTAKE_NAMES["shallow_depth"]
    assert mistake["share"] == pytest.approx(1.0)
    assert mistake["reps"] == [1, 2, 3, 4]


def test_messages_are_strict_json():
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    messages = run(analyzer, [None] * 6 + [squat_pose(angle) for angle in knee_angles(2, low=130)])
    for _, message in messages:
        json.dumps(message, allow_nan=False)
    json.dumps(analyzer.finish(), allow_nan=False)


def test_unknown_exercise_is_rejected():
    with pytest.raises(ValueError):
        LiveAnalyzer("lunges", FRAME_SIZE)


# --- знахідки рев'ю ---

def test_landmarks_from_json_rejects_huge_integers():
    # JSON дозволяє цілі будь-якої довжини; float() на такому дає OverflowError, а не ValueError
    with pytest.raises(ValueError):
        landmarks_from_json([[10 ** 400, 0, 0, 1]] * 33)


def test_counter_keeps_counting_after_a_long_pause_at_the_bottom():
    # 12 с унизу (вікно порогів ~10 с «схлопується»), далі ще 3 повторення
    angles = [170.0] * 20 + [170 - 10 * i for i in range(1, 11)] + [70.0] * 180
    angles += knee_angles(3, high=170, low=70, lead_in=0)[1:] + [170.0] * 20
    reps = count_reps(angles)
    assert len(reps) == 4
    assert angles[reps[0].end] > 160


def test_slightly_shallow_squat_is_counted_but_cued():
    # Стегно ≈ 18° від горизонталі (коліно 108°): недобір ~3° → тяжкість ~0.3 < 1 — зараховано
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    messages = run(analyzer, [squat_pose(angle) for angle in knee_angles(3, low=108)])
    reps = of_type(messages, "rep")
    assert [rep["count"] for rep in reps] == [1, 2, 3]
    assert all(rep["counted"] for rep in reps)
    assert all(0 < rep["rep"]["penalty"] < 1 for rep in reps)
    assert of_type(messages, "cue")[0]["code"] == "shallow_depth"


def test_reps_are_not_counted_when_key_points_are_uncertain():
    # Щиколотку видно з visibility 0.6: статус «готово» (≥ 0.5), кут рахується,
    # але надійних кадрів (≥ 0.7) немає — спроби не зараховуються й не озвучуються
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    messages = run(analyzer, [squat_pose(angle, ankle_visibility=0.6) for angle in knee_angles(4, low=130)])
    reps = of_type(messages, "rep")
    assert len(reps) == 4
    assert all(rep["counted"] is False and rep["rep"]["reason"] == "low_confidence" for rep in reps)
    assert all(rep["rep"]["mistakes"] == [] for rep in reps)
    assert of_type(messages, "cue") == []
    summary = analyzer.finish()
    assert summary["rep_count"] == 0
    assert summary["attempts"] == 4
    assert summary["mistakes"] == []  # ненадійним спробам не віримо


def test_session_has_a_frame_limit(monkeypatch):
    monkeypatch.setattr("core.live.MAX_SESSION_FRAMES", 10)
    analyzer = LiveAnalyzer("squats", FRAME_SIZE)
    run(analyzer, [None] * 10)
    with pytest.raises(ValueError):
        analyzer.update(None, 1000)
