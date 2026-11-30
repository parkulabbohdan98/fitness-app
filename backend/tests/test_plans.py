"""План через API: фонова задача, прив'язка наступної сесії, прогрес в історії. LLM вимкнена."""

import uuid

from backend.app.worker import worker


def upload(client, video, **fields):
    with open(video, "rb") as f:
        data = {"exercise": "squats", **{k: str(v) for k, v in fields.items()}}
        response = client.post("/api/analyses", files={"video": ("set.mp4", f, "video/mp4")}, data=data)
    assert response.status_code == 202, response.text
    worker.join()
    return response.json()["id"]


def test_plan_is_built_in_background_from_rules(client, sample_video):
    analysis_id = upload(client, sample_video)
    client.post(f"/api/analyses/{analysis_id}/answers", json={"answers": [{"question": "Біль?", "answer": "Ні"}]})
    started = client.post(f"/api/analyses/{analysis_id}/plan")
    assert started.status_code == 202 and started.json()["status"] == "processing"
    worker.join()

    plan = client.get(f"/api/analyses/{analysis_id}/plan").json()
    assert plan["status"] == "done" and plan["source"] == "rules"
    content = plan["plan"]
    assert 1 <= len(content["focus"]) <= 3 and content["load"]["sets"] >= 1 and content["filming"]
    assert content["progress"] is None  # перша сесія — порівнювати нема з чим
    assert client.get(f"/api/plans/{plan['id']}").json()["id"] == plan["id"]


def test_next_session_by_plan_shows_progress(client, sample_video):
    user = client.post("/api/users", json={"name": "Богдан"}).json()
    first = upload(client, sample_video, user_id=user["id"])
    plan_id = client.post(f"/api/analyses/{first}/plan").json()["id"]
    worker.join()

    second = upload(client, sample_video, user_id=user["id"], plan_id=plan_id)
    progress = client.get(f"/api/analyses/{second}/progress").json()
    assert progress["previous_id"] == first
    # Заглушка повертає той самий приклад — помилка лишилась, тренд «same»
    assert progress["progress"]["remaining"][0]["trend"] == "same"

    sessions = client.get(f"/api/users/{user['id']}/history").json()["sessions"]
    assert sessions[0]["plan_id"] == plan_id
    assert sessions[0]["progress"]["remaining"] and sessions[1]["progress"] is None


def test_progress_ignores_other_exercise(client, sample_video):
    user = client.post("/api/users", json={"name": "Льоша"}).json()
    pushups = upload(client, sample_video, user_id=user["id"], exercise="pushups")
    plan_id = client.post(f"/api/analyses/{pushups}/plan").json()["id"]
    worker.join()

    # Присідання після віджимань (навіть за планом віджимань) — порівнювати нема з чим
    squats = upload(client, sample_video, user_id=user["id"], plan_id=plan_id)
    assert client.get(f"/api/analyses/{squats}/progress").json() == {"previous_id": None, "progress": None}

    later = upload(client, sample_video, user_id=user["id"])
    assert client.get(f"/api/analyses/{later}/progress").json()["previous_id"] == squats


def test_plan_errors(client):
    assert client.post(f"/api/analyses/{uuid.uuid4()}/plan").status_code == 404
    assert client.get(f"/api/plans/{uuid.uuid4()}").status_code == 404
