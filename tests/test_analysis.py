import json
import math

import pytest

from core.analysis import analyze, build_result, estimate_fps, rep_mistake_details
from core.exercises import pushups, squats

FPS = 30
PERIOD = 30  # кадрів на одне присідання
CONTRACT_KEYS = {
    "exercise", "source", "side", "fps", "duration_s", "usable", "warnings", "rep_angle", "rep_count",
    "rules", "reps", "mistakes", "metrics", "series", "rendered_video", "keyframes",
}


def squat_series(reps_thigh_bottom, lead_in=10):
    """Присідання: стоїть lead_in кадрів, потім повторення; reps_thigh_bottom[k] — стегно внизу k-го."""
    knee, thigh = [175.0] * lead_in, [90.0] * lead_in
    for thigh_bottom in reps_thigh_bottom:
        for i in range(PERIOD):
            depth = (1 - math.cos(2 * math.pi * i / PERIOD)) / 2  # 0 вгорі, 1 внизу
            knee.append(175 - 100 * depth)
            thigh.append(90 - (90 - thigh_bottom) * depth)
    knee += [175.0] * lead_in
    thigh += [90.0] * lead_in
    frames = len(knee)
    return {
        "knee": knee,
        "thigh": thigh,
        "torso_lean": [20.0] * frames,
        "shin_lean": [15.0] * frames,
        "lean_excess": [5.0] * frames,
        "neck": [165.0] * frames,
        "heel_lift": [2.0] * frames,
    }


def timestamps(frames, fps=FPS):
    return [i * 1000 / fps for i in range(frames)]


def squat_result(reps_thigh_bottom, **series_overrides):
    series = {**squat_series(reps_thigh_bottom), **series_overrides}
    rep_results = squats.analyze_reps(series, "left")
    return build_result("squats", series, rep_results, "left", timestamps(len(series["knee"])))


# --- build_result: форма відповіді (docs/team/contract.md §2) ---

def test_result_has_exactly_the_contract_keys():
    result = squat_result([-5, -5, -5])
    assert set(result) == CONTRACT_KEYS
    assert result["exercise"] == "squats"
    assert result["source"] == "upload"
    assert result["rep_angle"] == "knee"
    assert result["rep_count"] == 3 == len(result["reps"])


def test_rules_list_every_squat_rule_with_tip_and_cue():
    rules = squat_result([-5, -5])["rules"]
    assert [rule["code"] for rule in rules] == list(squats.MISTAKE_NAMES)
    depth = rules[0]
    assert depth == {
        "code": "shallow_depth", "name": squats.MISTAKE_NAMES["shallow_depth"], "metric": "thigh_bottom",
        "series": "thigh", "direction": "max", "limit": squats.THIGH_BOTTOM_MAX, "unit": "°",
        "tip": squats.MISTAKE_TIPS["shallow_depth"], "cue": squats.MISTAKE_CUES["shallow_depth"],
    }


def test_good_squats_have_no_mistakes():
    result = squat_result([-5, -5, -5])
    assert result["mistakes"] == []
    assert all(rep["mistakes"] == [] for rep in result["reps"])
    assert result["usable"] is True
    assert result["warnings"] == []


def test_rep_times_are_in_seconds_and_ordered():
    for rep in squat_result([-5, -5])["reps"]:
        assert rep["start_s"] < rep["bottom_s"] < rep["end_s"]
    first = squat_result([-5, -5])["reps"][0]
    assert first["bottom_s"] == pytest.approx((10 + PERIOD / 2) / FPS, abs=0.1)


def test_rep_metrics_drop_bookkeeping_fields():
    metrics = squat_result([-5])["reps"][0]["metrics"]
    assert set(metrics) == {"knee_bottom", "knee_top", "thigh_bottom", "lean_excess", "neck", "heel_lift", "tempo_dev"}


# --- амплітуда помилки ---

def test_shallow_rep_reports_value_limit_excess_and_worst_moment():
    shallow = squats.THIGH_BOTTOM_MAX + 20
    result = squat_result([-5, shallow, -5])
    rep = result["reps"][1]
    (mistake,) = rep["mistakes"]
    assert mistake["code"] == "shallow_depth"
    assert mistake["limit"] == squats.THIGH_BOTTOM_MAX
    assert mistake["value"] == pytest.approx(rep["metrics"]["thigh_bottom"])
    assert mistake["excess"] == pytest.approx(mistake["value"] - mistake["limit"])
    assert mistake["excess"] > 15
    # Найгірший момент глибини — найнижча точка стегна, тобто низ присіду
    assert rep["start_s"] <= mistake["worst_s"] <= rep["end_s"]
    assert mistake["worst_s"] == pytest.approx(rep["bottom_s"], abs=0.1)


def test_video_mistakes_summarize_share_reps_and_excess():
    shallow = squats.THIGH_BOTTOM_MAX + 20
    result = squat_result([shallow, shallow + 10, -5])
    (mistake,) = result["mistakes"]
    assert mistake["code"] == "shallow_depth"
    assert mistake["reps"] == [1, 2]
    assert mistake["share"] == pytest.approx(2 / 3, abs=0.01)
    excesses = [m["excess"] for rep in result["reps"][:2] for m in rep["mistakes"]]
    assert mistake["max_excess"] == pytest.approx(max(excesses), abs=0.01)
    assert mistake["mean_excess"] == pytest.approx(sum(excesses) / 2, abs=0.01)
    assert mistake["tip"] == squats.MISTAKE_TIPS["shallow_depth"]


def test_rep_mistake_details_for_min_rule_has_positive_excess():
    metrics = pushups.PushupMetrics(
        frames=30, detected_ratio=1.0, side="left", torso_lean=80.0,
        elbow_bottom=80.0, elbow_top=170.0, bend_sag=0.0, bend_pike=-16.0, neck=165.0,
    )
    (detail,) = rep_mistake_details(pushups, metrics, ["hip_pike"])
    assert detail == {"code": "hip_pike", "value": -16.0, "limit": -pushups.BEND_PIKE_LIMIT,
                      "excess": pytest.approx(6.0)}


# --- ряди для графіків ---

def test_series_are_thinned_to_ten_points_per_second():
    result = squat_result([-5, -5, -5])
    frames = len(squat_series([-5, -5, -5])["knee"])
    series = result["series"]
    assert set(series) == {"t", *squats.SERIES_NAMES}
    assert len(series["t"]) <= frames / FPS * 10 + 1
    assert all(len(values) == len(series["t"]) for values in series.values())


def test_nan_becomes_null_and_result_is_strict_json():
    series = squat_series([-5, -5])
    neck = series["neck"]
    neck[:5] = [math.nan] * 5
    result = squat_result([-5, -5], neck=neck)
    json.dumps(result, allow_nan=False)
    assert result["series"]["neck"][0] is None


# --- придатність відео ---

def test_person_seen_in_few_frames_makes_result_unusable_with_warning():
    series = squat_series([-5, -5])
    frames = len(series["knee"])
    hidden = {name: [math.nan] * frames for name in squats.SERIES_NAMES}
    # Людину видно лише в першій третині кадрів
    visible = frames // 3
    mixed = {name: series[name][:visible] + hidden[name][visible:] for name in squats.SERIES_NAMES}
    result = build_result("squats", mixed, squats.analyze_reps(mixed, "left"), "left", timestamps(frames))
    assert result["usable"] is False
    assert any("кадр" in warning for warning in result["warnings"])


def test_mistake_has_frame_and_confidence():
    shallow = squats.THIGH_BOTTOM_MAX + 20
    result = squat_result([-5, shallow, -5])
    (mistake,) = result["reps"][1]["mistakes"]
    # frame — індекс кадру відео, той самий момент, що й worst_s
    assert mistake["worst_s"] == pytest.approx(mistake["frame"] / FPS)
    # Точки видно впевнено, перевищення ≥ 5° — впевненість = надійність правила
    assert mistake["confidence"] == pytest.approx(squats.RULE_RELIABILITY["shallow_depth"])


def test_poor_tracking_lowers_mistake_confidence():
    shallow = squats.THIGH_BOTTOM_MAX + 20
    series = squat_series([-5, shallow, -5])
    rep_results = squats.analyze_reps(series, "left")
    frames = len(series["knee"])
    result = build_result("squats", series, rep_results, "left", timestamps(frames), visibility=[0.6] * frames)
    (mistake,) = result["reps"][1]["mistakes"]
    assert mistake["confidence"] == 0
    assert result["metrics"]["tracking_confidence"] == 0


def test_overall_metrics_describe_tempo():
    metrics = squat_result([-5, -5, -5])["metrics"]
    # Межі повторення — верхні точки, тож трохи стоячих кадрів теж потрапляє в тривалість
    assert metrics["rep_duration_mean_s"] == pytest.approx(PERIOD / FPS, rel=0.25)
    # Крайні повторення захоплюють трохи стоячих кадрів — розкид невеликий, але не нуль
    assert metrics["rep_duration_cv"] < 0.2
    assert metrics["reps_with_mistakes"] == 0
    assert metrics["tracking_confidence"] == 1


def squats_with_periods(periods, lead_in=10):
    """Глибокі присідання різної тривалості: periods[k] — кадрів у k-му повторенні."""
    knee = [175.0] * lead_in
    for period in periods:
        knee += [175 - 100 * (1 - math.cos(2 * math.pi * i / period)) / 2 for i in range(period)]
    knee += [175.0] * lead_in
    frames = len(knee)
    series = {name: [values[0]] * frames for name, values in squat_series([]).items()}
    series["knee"] = knee
    series["thigh"] = [-5.0 if angle < 100 else 90.0 for angle in knee]
    return series


def test_uneven_tempo_is_a_mistake_with_percent_unit():
    # Третє повторення вдвічі довше за інші — темп відхиляється на ~100% від медіани
    series = squats_with_periods([PERIOD, PERIOD, 2 * PERIOD, PERIOD])
    rep_results = squats.analyze_reps(series, "left")
    result = build_result("squats", series, rep_results, "left", timestamps(len(series["knee"])))
    tempo_rule = next(rule for rule in result["rules"] if rule["code"] == "tempo_uneven")
    assert tempo_rule["unit"] == "%"
    uneven = [rep["index"] for rep in result["reps"] if any(m["code"] == "tempo_uneven" for m in rep["mistakes"])]
    assert result["rep_count"] == 4
    assert uneven == [3]


def test_tempo_is_not_judged_with_too_few_reps():
    series = squats_with_periods([PERIOD, 2 * PERIOD])
    rep_results = squats.analyze_reps(series, "left")
    assert all(math.isnan(result.metrics.tempo_dev) for result in rep_results)
    assert all("tempo_uneven" not in result.mistakes for result in rep_results)


def test_no_reps_gives_warning():
    standing = {name: [175.0] * 60 for name in squats.SERIES_NAMES}
    result = build_result("squats", standing, [], "left", timestamps(60))
    assert result["rep_count"] == 0
    assert any("повторен" in warning for warning in result["warnings"])


# --- estimate_fps ---

def test_estimate_fps_from_timestamps():
    assert estimate_fps(timestamps(31, fps=25)) == pytest.approx(25)


def test_estimate_fps_falls_back_for_single_frame():
    assert estimate_fps([0.0]) > 0


# --- analyze: перевірки на вході (без моделі й відео) ---

def test_analyze_rejects_unknown_exercise(tmp_path):
    with pytest.raises(ValueError, match="вправ"):
        analyze(tmp_path / "video.mp4", "lunges", tmp_path)


def test_analyze_rejects_missing_file(tmp_path):
    with pytest.raises(ValueError, match="не знайдено"):
        analyze(tmp_path / "missing.mp4", "squats", tmp_path)


def test_analyze_rejects_unknown_source(tmp_path):
    with pytest.raises(ValueError, match="source"):
        analyze(tmp_path / "video.mp4", "squats", tmp_path, source="camera")


# --- знахідки рев'ю: збій рендера не викидає готовий аналіз ---

def test_analyze_keeps_result_when_rendering_fails(tmp_path, monkeypatch):
    from test_live import FRAME_SIZE, knee_angles, squat_pose

    import core.analysis as analysis

    video = tmp_path / "video.mp4"
    video.write_bytes(b"fake")
    poses = [squat_pose(angle) for angle in knee_angles(3)]
    stamps = [i * 1000 / 15 for i in range(len(poses))]
    monkeypatch.setattr(analysis, "extract_poses", lambda path: (FRAME_SIZE, stamps, poses))

    def broken_render(*args, **kwargs):
        raise OSError("диск повний")

    monkeypatch.setattr(analysis, "render_video", broken_render)
    result = analyze(video, "squats", tmp_path / "out")
    assert result["rep_count"] == 3
    assert result["rendered_video"] is None
    assert any("лініями тіла" in warning for warning in result["warnings"])


# --- ракурс: камера не збоку ---

def test_front_view_gives_warning_and_not_usable():
    series = squat_series([-5, -5, -5])
    rep_results = squats.analyze_reps(series, "left")
    frames = len(series["knee"])
    front = build_result("squats", series, rep_results, "left", timestamps(frames), side_view=0.2)
    assert front["usable"] is False
    assert any("не збоку" in warning for warning in front["warnings"])

    side = build_result("squats", series, rep_results, "left", timestamps(frames), side_view=0.9)
    assert side["usable"] is True
    assert not any("не збоку" in warning for warning in side["warnings"])
