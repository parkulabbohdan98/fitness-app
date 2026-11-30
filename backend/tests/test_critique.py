"""LLM-критик через API: фонова задача, вердикти в БД, відповіді користувача. LLM — мок."""

import json
import uuid

import pytest

from backend.app import jobs
from backend.app.worker import worker
from core.llm import LLMClient


class FakeLLM(LLMClient):
    provider = "fake"

    def __init__(self, answer):
        super().__init__("fake-model")
        self.answer = answer
        self.texts = []

    def complete_json(self, system, text, images, schema):
        self.texts.append(text)
        return json.dumps(self.answer, ensure_ascii=False)


def upload(client, video, **fields):
    with open(video, "rb") as f:
        data = {"exercise": "squats", **{k: str(v) for k, v in fields.items()}}
        response = client.post("/api/analyses", files={"video": ("set.mp4", f, "video/mp4")}, data=data)
    assert response.status_code == 202
    worker.join()
    return response.json()["id"]


def judge_all(verdict):
    """Відповідь критика для прикладу з контракту (3 повторення)."""
    from backend.app.analysis_adapter import load_example

    example = load_example()
    ids = [f"r{rep['index']}:{m['code']}" for rep in example["reps"] for m in rep["mistakes"]]
    return {
        "verdicts": [{"error_id": i, "verdict": verdict, "reason": "Видно на кадрі."} for i in ids],
        "summary": "Підсумок.",
        "mistakes": [] if verdict == "rejected" else [{"code": "shallow_depth", "text": "Неглибоко."}],
        "advice": ["Порада з числами."],
        "questions": ["Як відчуття?", "Чи важко?"],
    }


@pytest.fixture
def fake_llm(monkeypatch):
    llm = FakeLLM(judge_all("confirmed"))
    monkeypatch.setattr(jobs, "llm_client", lambda: llm)
    return llm


def test_critique_without_llm_gives_rules_review(client, sample_video):
    analysis_id = upload(client, sample_video)
    assert client.post(f"/api/analyses/{analysis_id}/critique").status_code == 202
    worker.join()
    body = client.get(f"/api/analyses/{analysis_id}/critique").json()
    assert body["status"] == "done" and body["source"] == "rules"
    assert 2 <= len(body["review"]["questions"]) <= 4
    assert body["verdicts"] and all(v["verdict"] == "uncertain" for v in body["verdicts"])


def test_llm_verdicts_are_stored_per_detected_error(client, sample_video, fake_llm):
    analysis_id = upload(client, sample_video)
    client.post(f"/api/analyses/{analysis_id}/critique")
    worker.join()
    body = client.get(f"/api/analyses/{analysis_id}/critique").json()
    assert body["source"] == "llm" and body["model"] == "fake-model"
    assert {v["verdict"] for v in body["verdicts"]} == {"confirmed"}
    assert all(v["error_id"] > 0 and v["code"] for v in body["verdicts"])
    assert body["review"]["mistakes"][0]["name"] == "Недостатня глибина"


def test_critique_needs_a_finished_analysis(client):
    assert client.post(f"/api/analyses/{uuid.uuid4()}/critique").status_code == 404
    assert client.get(f"/api/analyses/{uuid.uuid4()}/critique").status_code == 404


def test_answers_are_saved_and_replaced(client, sample_video):
    analysis_id = upload(client, sample_video)
    first = [{"question": "Як відчуття?", "answer": "Болить коліно"}]
    assert client.post(f"/api/analyses/{analysis_id}/answers", json={"answers": first}).status_code == 200
    second = [{"question": "Як відчуття?", "answer": "Нормально"}, {"question": "Чи важко?", "answer": "Ні"}]
    client.post(f"/api/analyses/{analysis_id}/answers", json={"answers": second})
    assert client.get(f"/api/analyses/{analysis_id}/answers").json() == second
    assert client.post(f"/api/analyses/{analysis_id}/answers", json={"answers": []}).status_code == 422


def test_next_session_critique_sees_history(client, sample_video, fake_llm):
    user = client.post("/api/users", json={"name": "Богдан"}).json()
    first = upload(client, sample_video, user_id=user["id"])
    client.post(f"/api/analyses/{first}/critique")
    worker.join()
    client.post(f"/api/analyses/{first}/answers", json={"answers": [{"question": "Біль?", "answer": "Коліно"}]})

    second = upload(client, sample_video, user_id=user["id"])
    client.post(f"/api/analyses/{second}/critique")
    worker.join()
    payload = fake_llm.texts[-1]
    assert '"history"' in payload
    assert "Коліно" in payload and "confirmed_by_judge" in payload
