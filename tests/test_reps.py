import math

import pytest

from core.reps import find_reps, phase_per_frame

PERIOD = 30  # кадрів на одне повторення


def cycles(count, high=170.0, low=70.0, period=PERIOD, start_at_bottom=False):
    """Кут, що ходить верх→низ→верх count разів; починається вгорі (або внизу)."""
    mid, amplitude = (high + low) / 2, (high - low) / 2
    phase = math.pi if start_at_bottom else 0.0
    frames = int(count * period) + 1
    return [mid + amplitude * math.cos(2 * math.pi * i / period + phase) for i in range(frames)]


# --- find_reps ---

def test_find_reps_counts_each_full_cycle():
    assert len(find_reps(cycles(3))) == 3


def test_rep_bottom_is_at_minimum_angle():
    reps = find_reps(cycles(3))
    assert [rep.bottom for rep in reps] == [pytest.approx(b, abs=1) for b in (15, 45, 75)]


def test_reps_are_ordered_and_share_boundaries():
    reps = find_reps(cycles(3))
    for rep in reps:
        assert rep.start < rep.bottom < rep.end
    for previous, following in zip(reps, reps[1:]):
        assert previous.end == following.start


def test_find_reps_ignores_small_jitter_without_real_movement():
    jitter = [160 + (3 if i % 2 else -3) for i in range(200)]
    assert find_reps(jitter) == []


def test_find_reps_skips_rep_cut_at_video_start():
    # Відео починається внизу: перший підйом — не повне повторення
    series = cycles(0.5, start_at_bottom=True) + cycles(2)
    assert len(find_reps(series)) == 2


def test_find_reps_skips_unfinished_rep_at_video_end():
    series = cycles(2) + cycles(0.5)[1:]
    assert len(find_reps(series)) == 2


def test_find_reps_tolerates_short_detection_gaps():
    series = cycles(3)
    for i in (10, 11, 40, 70):
        series[i] = math.nan
    assert len(find_reps(series)) == 3


def test_find_reps_counts_reps_with_small_range_of_motion():
    # Пороги підлаштовуються під відео: навіть «короткі» повторення рахуються,
    # а неповну амплітуду ловлять окремі правила
    assert len(find_reps(cycles(4, high=150, low=110))) == 4


def test_find_reps_returns_empty_when_no_pose():
    assert find_reps([math.nan] * 50) == []
    assert find_reps([]) == []


# --- phase_per_frame ---

def test_phase_per_frame_marks_descent_and_ascent():
    series = cycles(1)
    reps = find_reps(series)
    phases = phase_per_frame(reps, len(series))
    rep = reps[0]
    assert phases[rep.start + 1] == "down"
    assert phases[rep.bottom - 1] == "down"
    assert phases[rep.bottom + 1] == "up"
    assert phases[rep.end - 1] == "up"


def test_phase_per_frame_is_none_outside_reps():
    series = [170.0] * 10 + cycles(1) + [170.0] * 10
    reps = find_reps(series)
    phases = phase_per_frame(reps, len(series))
    assert phases[0] is None
    assert phases[-1] is None
