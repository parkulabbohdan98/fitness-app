from pathlib import Path

from core.dataset import excluded_stems, is_excluded, load_excluded


def write_exclude(tmp_path):
    path = tmp_path / "data_exclude.txt"
    path.write_text(
        "# коментар\n"
        "\n"
        "squats/subject_006_squat_bad_side.mp4\n"
        "squats/subject_015_squat_good_side.mp4  # дублікат\n"
        "pushups/v_PushUps_g01_c01.avi\n",
        encoding="utf-8",
    )
    return path


def test_load_excluded_skips_comments_and_blank_lines(tmp_path):
    assert load_excluded(write_exclude(tmp_path)) == {
        "squats/subject_006_squat_bad_side.mp4",
        "squats/subject_015_squat_good_side.mp4",
        "pushups/v_PushUps_g01_c01.avi",
    }


def test_load_excluded_missing_file_excludes_nothing(tmp_path):
    assert load_excluded(tmp_path / "nope.txt") == set()


def test_is_excluded_matches_exercise_folder_and_file_name(tmp_path):
    excluded = load_excluded(write_exclude(tmp_path))
    assert is_excluded(Path("data/raw/squats/subject_006_squat_bad_side.mp4"), excluded)
    assert not is_excluded(Path("data/raw/squats/subject_005_squat_bad_side.mp4"), excluded)
    # Те саме ім'я в іншій вправі не виключене
    assert not is_excluded(Path("data/raw/pushups/subject_006_squat_bad_side.mp4"), excluded)


def test_excluded_stems_per_exercise(tmp_path):
    excluded = load_excluded(write_exclude(tmp_path))
    assert excluded_stems("squats", excluded) == {"subject_006_squat_bad_side", "subject_015_squat_good_side"}
    assert excluded_stems("pushups", excluded) == {"v_PushUps_g01_c01"}


def test_repo_exclude_file_lists_known_squat_duplicates():
    excluded = load_excluded()
    assert "squats/subject_023_squat_good_side.mp4" in excluded
    assert "squats/subject_023_squat_bad_side.mp4" in excluded
