from tools.evaluate import load_labels, rep_count_section
from tools.label_reps import read_labels, verdict_from_name, write_labels


def write_csv(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def test_load_labels_parses_rep_count_and_skips_excluded(tmp_path):
    path = write_csv(tmp_path / "squats.csv", (
        "video,rep_count,verdict,mistakes,confidence,labeled_by,note\n"
        "a,5,good,,medium,x,\n"
        "b,,bad,,medium,x,\n"
        "c,3,bad,,medium,x,\n"
    ))
    rows = load_labels(path, skip={"c"})
    assert [r["video"] for r in rows] == ["a", "b"]
    assert rows[0]["rep_count"] == 5
    assert rows[1]["rep_count"] is None
    assert rows[0]["mistakes"] == []


def test_load_labels_works_without_rep_count_column(tmp_path):
    path = write_csv(tmp_path / "pushups.csv", (
        "video,verdict,mistakes,confidence,labeled_by,note\n"
        "a,bad,hip_sag;head_position,high,x,\n"
    ))
    [row] = load_labels(path)
    assert row["rep_count"] is None
    assert row["mistakes"] == ["hip_sag", "head_position"]


def test_rep_count_section_reports_share_and_mismatches():
    rows = [{"video": f"v{i}", "rep_count": 5, "reps": 5} for i in range(9)]
    rows.append({"video": "wrong", "rep_count": 5, "reps": 4})
    rows.append({"video": "unlabelled", "rep_count": None, "reps": 7})
    text = "\n".join(rep_count_section(rows))
    assert "9/10 (90%)" in text
    assert "— виконано" in text
    assert "| wrong | 5 | 4 | -1 |" in text
    assert "Відео без rep_count у розмітці: 1" in text


def test_rep_count_section_below_target():
    rows = [{"video": "a", "rep_count": 5, "reps": 5}, {"video": "b", "rep_count": 5, "reps": 6}]
    assert "не виконано" in "\n".join(rep_count_section(rows))


def test_rep_count_section_empty_without_labels():
    assert rep_count_section([{"video": "a", "rep_count": None, "reps": 3}]) == []


def test_label_tool_keeps_other_columns_and_rows(tmp_path):
    path = write_csv(tmp_path / "pushups.csv", (
        "video,verdict,mistakes,confidence,labeled_by,note\n"
        "a,bad,hip_sag,high,claude-draft,нотатка\n"
        "b,good,,medium,claude-draft,\n"
    ))
    rows, fields = read_labels(path)
    rows["a"]["rep_count"] = "7"
    write_labels(path, rows, fields)

    rows_after, fields_after = read_labels(path)
    assert fields_after[:6] == ["video", "verdict", "mistakes", "confidence", "labeled_by", "note"]
    assert "rep_count" in fields_after
    assert rows_after["a"]["rep_count"] == "7"
    assert rows_after["a"]["note"] == "нотатка"
    assert rows_after["b"]["rep_count"] == ""


def test_verdict_from_squat_file_name():
    assert verdict_from_name("subject_002_squat_bad_side") == "bad"
    assert verdict_from_name("subject_001_squat_good_side1") == "good"
    assert verdict_from_name("02dd7b9d-c7fe-41b8-993a-e250b07a5ceb") == ""
