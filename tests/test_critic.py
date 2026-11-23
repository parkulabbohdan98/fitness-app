"""LLM-критик на підставному LLMClient (мок): без мережі й ключів."""
import json

import pytest

from core import critic
from core.critic import CritiqueOut, critic_input, critique, error_id, rules_critique
from core.llm import LLMClient, LLMError, generate_validated, inline_refs, make_llm_client


class FakeLLM(LLMClient):
    """Віддає заготовлені відповіді по черзі; запам'ятовує запити."""

    provider = "fake"

    def __init__(self, *answers):
        super().__init__("fake-model")
        self.answers = list(answers)
        self.calls = []

    def complete_json(self, system, text, images, schema):
        self.calls.append({"system": system, "text": text, "images": images, "schema": schema})
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)


def make_result(with_keyframe=True):
    rules = [
        {"code": "shallow_depth", "name": "Недостатня глибина", "direction": "max", "limit": 15, "unit": "°",
         "tip": "Опускайся до паралелі.", "metric": "thigh_bottom", "series": "thigh", "cue": "Присідай глибше"},
        {"code": "forward_lean", "name": "Надмірний нахил корпусу вперед", "direction": "max", "limit": 20,
         "unit": "°", "tip": "Тримай груди піднятими.", "metric": "lean_excess", "series": "lean_excess", "cue": "…"},
    ]
    reps = [
        {"index": 1, "start_s": 0.0, "bottom_s": 1.0, "end_s": 2.0, "metrics": {},
         "mistakes": [{"code": "shallow_depth", "value": 29.0, "limit": 15, "excess": 14.0, "worst_s": 1.0,
                       "frame": 30, "confidence": 0.9}]},
        {"index": 2, "start_s": 2.0, "bottom_s": 3.0, "end_s": 4.0, "metrics": {},
         "mistakes": [{"code": "shallow_depth", "value": 25.0, "limit": 15, "excess": 10.0, "worst_s": 3.0,
                       "frame": 90, "confidence": 0.9},
                      {"code": "forward_lean", "value": 40.0, "limit": 20, "excess": 20.0, "worst_s": 3.2,
                       "frame": 96, "confidence": 0.5}]},
    ]
    keyframes = [{"file": "keyframes/kf_01.jpg", "frame": 30, "time_s": 1.0, "kind": "mistake", "rep": 1,
                  "codes": ["shallow_depth"], "angles": {"knee": 80.0}}] if with_keyframe else []
    return {
        "exercise": "squats", "rep_count": 2, "usable": True, "warnings": [], "metrics": {}, "rules": rules,
        "reps": reps, "keyframes": keyframes,
        "mistakes": [{"code": "shallow_depth", "name": "Недостатня глибина", "tip": "Опускайся до паралелі.",
                      "share": 1.0, "reps": [1, 2], "max_excess": 14.0, "mean_excess": 12.0}],
    }


def good_answer(lean_verdict="rejected"):
    return {
        "verdicts": [
            {"error_id": "r1:shallow_depth", "verdict": "confirmed", "reason": "Стегно видно вище паралелі."},
            {"error_id": "r2:shallow_depth", "verdict": "uncertain", "reason": "Кадру немає, лише числа."},
            {"error_id": "r2:forward_lean", "verdict": lean_verdict, "reason": "Скелет ліг на рюкзак."},
        ],
        "summary": "Два повторення, глибини бракує.",
        "mistakes": [{"code": "shallow_depth", "text": "Не доходиш до паралелі в обох повтореннях."}],
        "advice": ["У першому повторенні стегно на 14° вище паралелі — сідай на лаву, щоб відчути глибину."],
        "questions": ["Чи відчував, що не доходиш до паралелі?", "Чи була вага важкою?"],
    }


@pytest.fixture
def frames_dir(tmp_path):
    (tmp_path / "keyframes").mkdir()
    (tmp_path / "keyframes" / "kf_01.jpg").write_bytes(b"\xff\xd8fake-jpeg")
    return tmp_path


def test_input_lists_every_rep_error_with_id_and_image():
    payload = critic_input(make_result())
    assert [e["id"] for e in payload["errors"]] == ["r1:shallow_depth", "r2:shallow_depth", "r2:forward_lean"]
    assert payload["errors"][0]["image"] == 1 and payload["errors"][1]["image"] is None
    assert error_id(3, "heel_lift") == "r3:heel_lift"
    json.dumps(payload, ensure_ascii=False, allow_nan=False)


def test_llm_critique_keeps_verdicts_and_names(frames_dir):
    llm = FakeLLM(good_answer())
    out = critique(make_result(), llm, frames_dir, history=[{"date": "2026-11-20", "mistakes": ["shallow_depth"]}])
    assert out["source"] == "llm" and out["model"] == "fake-model"
    assert {v["error_id"]: v["verdict"] for v in out["verdicts"]}["r2:forward_lean"] == "rejected"
    assert out["mistakes"] == [{"code": "shallow_depth", "name": "Недостатня глибина",
                                "text": "Не доходиш до паралелі в обох повтореннях."}]
    (call,) = llm.calls
    assert call["images"] == [b"\xff\xd8fake-jpeg"]
    assert "Зображення 1: 1.0 с, повторення 1" in call["text"]
    assert '"history"' in call["text"] and "2026-11-20" in call["text"]
    assert call["system"] == critic.SYSTEM_PROMPT.read_text(encoding="utf-8")


def test_missing_verdict_triggers_a_retry_with_the_reason(frames_dir):
    incomplete = good_answer()
    incomplete["verdicts"] = incomplete["verdicts"][:2]
    llm = FakeLLM(incomplete, good_answer())
    out = critique(make_result(), llm, frames_dir)
    assert out["source"] == "llm"
    assert len(llm.calls) == 2
    assert "r2:forward_lean" in llm.calls[1]["text"] and "не пройшла перевірку" in llm.calls[1]["text"]


def test_describing_a_rejected_mistake_is_not_accepted(frames_dir):
    bad = good_answer(lean_verdict="rejected")
    bad["mistakes"].append({"code": "forward_lean", "text": "Нахиляєшся."})
    llm = FakeLLM(bad, bad, bad)
    out = critique(make_result(), llm, frames_dir)
    assert out["source"] == "rules"  # три невдалі спроби → запасний варіант
    assert len(llm.calls) == 3


@pytest.mark.parametrize("answer", ["не JSON", {"summary": "без решти полів"}])
def test_invalid_json_is_retried_then_falls_back(frames_dir, answer):
    out = critique(make_result(), FakeLLM(answer, answer, answer), frames_dir)
    assert out["source"] == "rules"


def test_provider_failure_falls_back_to_rules(frames_dir):
    out = critique(make_result(), FakeLLM(RuntimeError("429 RESOURCE_EXHAUSTED")), frames_dir)
    assert out["source"] == "rules"
    assert all(v["verdict"] == "uncertain" for v in out["verdicts"])
    assert len(out["verdicts"]) == 3


def test_without_llm_questions_and_advice_still_exist():
    out = critique(make_result(), None)
    assert out["source"] == "rules" and out["model"] is None
    assert 2 <= len(out["questions"]) <= 4
    assert out["advice"] == ["Опускайся до паралелі."]
    assert out["mistakes"][0]["code"] == "shallow_depth"


def test_rules_critique_without_reps():
    result = make_result(with_keyframe=False)
    result.update(rep_count=0, reps=[], mistakes=[])
    out = rules_critique(result)
    assert "Повторень не знайдено" in out["summary"] and out["verdicts"] == []


def test_schema_has_no_refs_for_providers():
    schema = inline_refs(CritiqueOut.model_json_schema())
    assert "$defs" not in json.dumps(schema) and "$ref" not in json.dumps(schema)
    assert schema["properties"]["verdicts"]["items"]["properties"]["verdict"]["enum"] == [
        "confirmed", "rejected", "uncertain"]


def test_generate_validated_raises_after_attempts():
    with pytest.raises(LLMError):
        generate_validated(FakeLLM("x", "y"), "s", "t", [], CritiqueOut, attempts=2)


def test_client_comes_from_settings_and_needs_a_key():
    assert make_llm_client("none", "m", "key") is None
    assert make_llm_client("gemini", "m", "") is None
    assert make_llm_client("", None, "key") is None
    with pytest.raises(ValueError):
        make_llm_client("openai-ish", "m", "key")
