"""План і прогрес (крок 4) на підставному LLM."""
import json

import pytest

from core.llm import LLMClient
from core.planner import PlanOut, kept_mistakes, make_plan, plan_input
from core.progress import IMPROVED, SAME, WORSE, compare_sessions


class FakeLLM(LLMClient):
    provider = "fake"

    def __init__(self, *answers):
        super().__init__("fake-model")
        self.answers = list(answers)
        self.texts = []

    def complete_json(self, system, text, images, schema):
        self.texts.append(text)
        answer = self.answers.pop(0)
        return answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)


def mistake(code, name, max_excess):
    return {"code": code, "name": name, "tip": "…", "share": 1.0, "reps": [1], "max_excess": max_excess,
            "mean_excess": max_excess}


RESULT = {
    "exercise": "squats", "rep_count": 6, "warnings": [],
    "rules": [{"code": "shallow_depth", "cue": "Присідай глибше"}, {"code": "forward_lean", "cue": "Підніми тулуб"},
              {"code": "heel_lift", "cue": "П'яти на підлогу"}],
}
REVIEW = {
    "verdicts": [
        {"error_id": "r1:shallow_depth", "verdict": "confirmed", "reason": "…"},
        {"error_id": "r2:shallow_depth", "verdict": "uncertain", "reason": "…"},
        {"error_id": "r1:forward_lean", "verdict": "rejected", "reason": "скелет зсунувся"},
        {"error_id": "r3:heel_lift", "verdict": "uncertain", "reason": "…"},
    ],
    "mistakes": [{"code": "shallow_depth", "name": "Недостатня глибина", "text": "…"},
                 {"code": "forward_lean", "name": "Нахил", "text": "…"},
                 {"code": "heel_lift", "name": "Відрив п'ят від підлоги", "text": "…"}],
    "advice": ["Сідай на лаву."],
}

LLM_PLAN = {
    "summary": "Глибина й п'яти.",
    "focus": [{"title": "Глибше", "cue": "Таз нижче колін", "code": "shallow_depth"}],
    "drills": [{"name": "Присідання на бокс", "dosage": "3 × 8", "why": "глибина"}],
    "load": {"weight": "та сама", "sets": 3, "reps": 8, "note": "…"},
    "filming": ["Камера збоку."],
}


# --- прогрес ---

def test_progress_splits_fixed_remaining_and_new():
    previous = {"rep_count": 5, "mistakes": [mistake("shallow_depth", "Глибина", 14.0),
                                             mistake("forward_lean", "Нахил", 20.0)]}
    current = {"rep_count": 7, "mistakes": [mistake("shallow_depth", "Глибина", 6.0),
                                            mistake("heel_lift", "П'яти", 5.0)]}
    progress = compare_sessions(previous, current)
    assert progress["fixed"] == [{"code": "forward_lean", "name": "Нахил"}]
    assert progress["new"] == [{"code": "heel_lift", "name": "П'яти"}]
    (remaining,) = progress["remaining"]
    assert remaining["trend"] == IMPROVED and remaining["before"] == 14.0 and remaining["after"] == 6.0
    assert progress["rep_count"] == {"before": 5, "after": 7}


@pytest.mark.parametrize("before, after, trend", [(10, 11, SAME), (10, 13, WORSE), (10, 7, IMPROVED)])
def test_small_changes_are_noise(before, after, trend):
    progress = compare_sessions({"mistakes": [mistake("x", "X", before)]}, {"mistakes": [mistake("x", "X", after)]})
    assert progress["remaining"][0]["trend"] == trend


# --- план ---

def test_rejected_mistakes_do_not_reach_the_plan():
    kept = {m["code"]: m for m in kept_mistakes(REVIEW)}
    assert set(kept) == {"shallow_depth", "heel_lift"}
    assert kept["shallow_depth"]["verdict"] == "confirmed" and kept["shallow_depth"]["reps"] == 2
    assert kept["heel_lift"]["verdict"] == "uncertain"


def test_llm_plan_gets_answers_progress_and_history():
    llm = FakeLLM(LLM_PLAN)
    answers = [{"question": "Біль?", "answer": "Ні"}]
    progress = {"fixed": [{"code": "forward_lean", "name": "Нахил"}], "remaining": [], "new": []}
    plan = make_plan(RESULT, REVIEW, llm, answers=answers, progress=progress, history=[{"date": "2026-11-20"}])
    assert plan["source"] == "llm" and plan["focus"][0]["code"] == "shallow_depth"
    text = llm.texts[0]
    assert "Біль?" in text and "forward_lean" in text and "2026-11-20" in text
    assert '"verdict": "rejected"' not in text


def test_focus_on_a_rejected_mistake_is_retried():
    bad = {**LLM_PLAN, "focus": [{"title": "Нахил", "cue": "Груди вгору", "code": "forward_lean"}]}
    llm = FakeLLM(bad, LLM_PLAN)
    assert make_plan(RESULT, REVIEW, llm)["source"] == "llm"
    assert len(llm.texts) == 2 and "forward_lean" in llm.texts[1]


def test_rules_plan_without_llm():
    plan = make_plan(RESULT, REVIEW, None)
    assert plan["source"] == "rules" and plan["model"] is None
    assert [f["code"] for f in plan["focus"]] == ["shallow_depth", "heel_lift"]
    assert plan["focus"][0]["cue"] == "Присідай глибше"
    assert {d["name"] for d in plan["drills"]} >= {"Присідання на лаву або бокс"}
    assert plan["load"]["weight"].startswith("−10")  # дві помилки → легше
    PlanOut.model_validate({k: v for k, v in plan.items() if k not in ("source", "model")})


def test_pain_in_answers_lowers_the_load():
    plan = make_plan(RESULT, REVIEW, None, answers=[{"question": "Дискомфорт?", "answer": "Болить коліно"}])
    assert plan["load"]["sets"] == 2 and "лікар" in plan["load"]["note"]


def test_clean_session_keeps_the_load():
    review = {"verdicts": [], "mistakes": [], "advice": []}
    plan = make_plan(RESULT, review, None)
    assert plan["load"]["weight"] == "та сама вага" and plan["focus"][0]["code"] is None
    assert plan_input(RESULT, review)["mistakes"] == []
