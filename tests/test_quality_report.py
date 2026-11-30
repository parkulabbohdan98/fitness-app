from types import SimpleNamespace

from tools.quality_report import (
    TEST_SHARE,
    build_report,
    detection_rate,
    person_of,
    split_rows,
)

EXERCISE = SimpleNamespace(MISTAKE_NAMES={"a": "Помилка A", "b": "Помилка B"})


def row(video, mistakes=(), predicted=(), confidence="high", reps=3, rep_count=None, note=""):
    return {
        "video": video, "verdict": "bad" if mistakes else "good", "mistakes": list(mistakes),
        "predicted": list(predicted), "confidence": confidence, "reps": reps, "rep_count": rep_count,
        "shares": {}, "medians": {"a": 10.0, "b": 20.0}, "note": note,
    }


def test_person_of_groups_all_videos_of_one_squat_subject():
    assert person_of("subject_001_squat_good_side") == "subject_001"
    assert person_of("subject_001_squat_good_side1") == "subject_001"
    assert person_of("Copy of push up 7") == "Copy of push up 7"


def test_split_is_deterministic_and_keeps_one_person_on_one_side():
    rows = [row(f"subject_{i:03d}_squat_{kind}_side") for i in range(1, 41) for kind in ("good", "bad")]

    train, test = split_rows(rows)

    assert split_rows(rows) == (train, test)
    test_people = {person_of(r["video"]) for r in test}
    assert not test_people & {person_of(r["video"]) for r in train}
    assert len(train) + len(test) == len(rows)
    assert 0.05 < len(test) / len(rows) < 0.45, "приблизно TEST_SHARE відео в тестовій вибірці"
    assert TEST_SHARE == 0.2


def test_detection_rate_counts_found_labelled_mistakes():
    rows = [row("v1", ["a"], ["a"]), row("v2", ["a", "b"], ["b"]), row("v3", [], ["a"])]

    found, total = detection_rate(EXERCISE, rows)

    assert (found, total) == (2, 3)


def test_detection_rate_ignores_low_confidence_labels():
    rows = [row("v1", ["a"], [], confidence="low")]

    assert detection_rate(EXERCISE, rows) == (0, 0)


def test_report_lists_failures_with_label_note_and_timing():
    results = {"squats": (EXERCISE, [row("v1", ["a"], [], note="таз низько")], [])}

    report = build_report(results, {"squats": [12.0, 18.0]})

    assert "v1" in report and "таз низько" in report
    assert "FN (пропуск)" in report
    assert "15 с" in report  # середній час обробки
    assert "Немає відео з ручним підрахунком" in report
