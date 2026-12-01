"""Історія сесій користувача й рядки reps / detected_errors після аналізу. Вхід — test_auth.py."""

import uuid

from sqlalchemy import select

from backend.app import analysis_adapter
from backend.app.db import SessionLocal
from backend.app.models import DetectedError, Plan, Rep
from backend.app.worker import worker


def upload_for(client, video, **fields):
    with open(video, "rb") as f:
        data = {"exercise": "squats", **{k: str(v) for k, v in fields.items()}}
        return client.post("/api/analyses", files={"video": ("set.mp4", f, "video/mp4")}, data=data)


def test_session_of_a_user_appears_in_history_with_rows(client, sample_video, register):
    user = register()
    created = upload_for(client, sample_video)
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


def test_sessions_without_user_are_not_in_anyones_history(client, sample_video, register):
    upload_for(client, sample_video)  # ще не увійшов — анонімна сесія
    worker.join()
    user = register()
    assert client.get(f"/api/users/{user['id']}/history").json()["sessions"] == []


def test_unknown_plan_is_rejected_on_upload(client, sample_video):
    assert upload_for(client, sample_video, plan_id=uuid.uuid4()).status_code == 422


def test_next_session_links_to_a_plan_of_the_same_user(client, sample_video, register, login):
    register("Льоша")
    user = register("Богдан")
    first = upload_for(client, sample_video).json()
    worker.join()
    with SessionLocal() as db:
        plan = Plan(analysis_id=uuid.UUID(first["id"]), user_id=uuid.UUID(user["id"]), status="done", content={})
        db.add(plan)
        db.commit()
        plan_id = plan.id

    login("Льоша")
    assert upload_for(client, sample_video, plan_id=plan_id).status_code == 422
    login("Богдан")
    second = upload_for(client, sample_video, plan_id=plan_id)
    assert second.status_code == 202
    worker.join()
    sessions = client.get(f"/api/users/{user['id']}/history").json()["sessions"]
    assert sessions[0]["id"] == second.json()["id"]
    assert sessions[0]["plan_id"] == str(plan_id)
