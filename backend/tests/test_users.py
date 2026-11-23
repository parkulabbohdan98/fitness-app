"""Користувачі, історія сесій і рядки reps / detected_errors після аналізу."""

import uuid

from sqlalchemy import select

from backend.app import analysis_adapter
from backend.app.db import SessionLocal
from backend.app.models import DetectedError, Plan, Rep
from backend.app.worker import worker


def make_user(client, name="Богдан"):
    response = client.post("/api/users", json={"name": name})
    assert response.status_code == 200
    return response.json()


def upload_for(client, video, **fields):
    with open(video, "rb") as f:
        data = {"exercise": "squats", **{k: str(v) for k, v in fields.items()}}
        return client.post("/api/analyses", files={"video": ("set.mp4", f, "video/mp4")}, data=data)


def test_same_name_returns_same_user(client):
    first = make_user(client, "Богдан")
    again = make_user(client, "  богдан ")
    assert again["id"] == first["id"]
    assert make_user(client, "Льоша")["id"] != first["id"]


def test_empty_name_is_rejected(client):
    assert client.post("/api/users", json={"name": "   "}).status_code == 422
    assert client.post("/api/users", json={"name": ""}).status_code == 422


def test_unknown_user_is_404(client):
    assert client.get(f"/api/users/{uuid.uuid4()}").status_code == 404
    assert client.get(f"/api/users/{uuid.uuid4()}/history").status_code == 404


def test_session_of_a_user_appears_in_history_with_rows(client, sample_video):
    user = make_user(client)
    created = upload_for(client, sample_video, user_id=user["id"])
    assert created.status_code == 202
    worker.join()

    history = client.get(f"/api/users/{user['id']}/history").json()
    (session,) = history["sessions"]
    assert session["id"] == created.json()["id"]
    assert session["status"] == "done"
    assert session["rep_count"] == 3  # приклад з контракту (заглушка аналізу)
    assert session["mistakes"] == ["shallow_depth"]

    analysis_id = uuid.UUID(session["id"])
    with SessionLocal() as db:
        reps = db.scalars(select(Rep).where(Rep.analysis_id == analysis_id)).all()
        errors = db.scalars(select(DetectedError).where(DetectedError.analysis_id == analysis_id)).all()
    example = analysis_adapter.load_example()
    assert sorted(rep.index for rep in reps) == [rep["index"] for rep in example["reps"]]
    # Усі помилки повторень, а не лише помилки відео (≥ 50% повторень)
    expected = sorted((rep["index"], m["code"]) for rep in example["reps"] for m in rep["mistakes"])
    assert sorted((error.rep_index, error.code) for error in errors) == expected
    assert all(error.time_s >= 0 for error in errors)


def test_sessions_without_user_are_not_in_anyones_history(client, sample_video):
    user = make_user(client)
    upload_for(client, sample_video)
    worker.join()
    assert client.get(f"/api/users/{user['id']}/history").json()["sessions"] == []


def test_unknown_user_or_plan_is_rejected_on_upload(client, sample_video):
    assert upload_for(client, sample_video, user_id=uuid.uuid4()).status_code == 422
    assert upload_for(client, sample_video, plan_id=uuid.uuid4()).status_code == 422


def test_next_session_links_to_a_plan_of_the_same_user(client, sample_video):
    user, other = make_user(client, "Богдан"), make_user(client, "Льоша")
    first = upload_for(client, sample_video, user_id=user["id"]).json()
    worker.join()
    with SessionLocal() as db:
        plan = Plan(analysis_id=uuid.UUID(first["id"]), user_id=uuid.UUID(user["id"]), status="done", content={})
        db.add(plan)
        db.commit()
        plan_id = plan.id

    assert upload_for(client, sample_video, user_id=other["id"], plan_id=plan_id).status_code == 422
    second = upload_for(client, sample_video, user_id=user["id"], plan_id=plan_id)
    assert second.status_code == 202
    worker.join()
    sessions = client.get(f"/api/users/{user['id']}/history").json()["sessions"]
    assert sessions[0]["id"] == second.json()["id"]
    assert sessions[0]["plan_id"] == str(plan_id)
