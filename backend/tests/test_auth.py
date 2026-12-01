"""Реєстрація, вхід за паролем, ліміт спроб і ізоляція: чужі історія, статистика, аналіз і відео не видно."""

import uuid

from backend.app.auth import MAX_FAILED_LOGINS, MAX_FAILED_LOGINS_PER_ACCOUNT, hash_password, verify_password
from backend.app.db import SessionLocal
from backend.app.models import Plan, User
from backend.app.worker import worker


def upload(client, video):
    with open(video, "rb") as f:
        response = client.post("/api/analyses", files={"video": ("set.mp4", f, "video/mp4")},
                               data={"exercise": "squats"})
    assert response.status_code == 202, response.text
    worker.join()
    return response.json()["id"]


def test_password_hash_roundtrip_and_salt():
    stored = hash_password("пароль-12345")
    assert verify_password("пароль-12345", stored)
    assert not verify_password("інший-пароль", stored)
    assert hash_password("пароль-12345") != stored  # своя сіль щоразу
    assert not verify_password("x", None)
    assert not verify_password("x", "сміття")


def test_register_logs_in_and_me_returns_user(client, register):
    user = register("Маша")
    assert client.get("/api/auth/me").json()["id"] == user["id"]
    with SessionLocal() as db:
        stored = db.get(User, uuid.UUID(user["id"])).password_hash
    assert stored.startswith("scrypt$") and "пароль" not in stored


def test_register_rejects_taken_login_short_login_and_password(client, register):
    register("Маша")
    taken = client.post("/api/auth/register", json={"login": "  маша ", "password": "інший-пароль"})
    assert taken.status_code == 409
    assert client.post("/api/auth/register", json={"login": "ab", "password": "довгий-пароль"}).status_code == 422
    assert client.post("/api/auth/register", json={"login": "Олег", "password": "1234567"}).status_code == 422


def test_login_with_wrong_password_is_401_and_same_as_unknown_login(client, register):
    register("Маша")
    client.cookies.clear()
    wrong = client.post("/api/auth/login", json={"login": "Маша", "password": "не-той-пароль"})
    unknown = client.post("/api/auth/login", json={"login": "Ніхто", "password": "не-той-пароль"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert client.get("/api/auth/me").status_code == 401


def test_too_many_failed_logins_are_blocked(client, register):
    register("Маша")
    client.cookies.clear()
    for _ in range(MAX_FAILED_LOGINS):
        assert client.post("/api/auth/login", json={"login": "Маша", "password": "не-той"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"login": "Маша", "password": "пароль-12345"})
    assert blocked.status_code == 429


def test_spoofed_forwarded_for_does_not_bypass_limit(client, register):
    register("Маша")
    client.cookies.clear()
    for i in range(MAX_FAILED_LOGINS):
        # Клієнт щоразу підставляє «новий IP» на початок заголовка; проксі дописує справжній у кінець
        headers = {"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"}
        assert client.post("/api/auth/login", json={"login": "Маша", "password": "не-той"},
                           headers=headers).status_code == 401
    blocked = client.post("/api/auth/login", json={"login": "Маша", "password": "пароль-12345"},
                          headers={"X-Forwarded-For": "10.0.0.99, 203.0.113.7"})
    assert blocked.status_code == 429


def test_many_real_ips_hit_the_per_account_limit(client, register):
    register("Маша")
    client.cookies.clear()
    for i in range(MAX_FAILED_LOGINS_PER_ACCOUNT):
        client.post("/api/auth/login", json={"login": "Маша", "password": "не-той"},
                    headers={"X-Forwarded-For": f"198.51.100.{i}"})
    blocked = client.post("/api/auth/login", json={"login": "Маша", "password": "пароль-12345"},
                          headers={"X-Forwarded-For": "192.0.2.1"})
    assert blocked.status_code == 429


def test_logout_ends_session(client, register):
    register("Маша")
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_legacy_user_without_password_cannot_log_in(client):
    with SessionLocal() as db:
        db.add(User(name="Старий", name_key="старий"))
        db.commit()
    assert client.post("/api/auth/login", json={"login": "Старий", "password": "будь-що-123"}).status_code == 401
    assert client.post("/api/auth/register", json={"login": "старий", "password": "будь-що-123"}).status_code == 409


def test_history_needs_login(client):
    assert client.get("/api/analyses").status_code == 401
    assert client.get(f"/api/users/{uuid.uuid4()}/history").status_code == 401


def test_users_do_not_see_each_others_sessions(client, sample_video, register, login):
    masha = register("Маша")
    masha_analysis = upload(client, sample_video)
    with SessionLocal() as db:
        plan = Plan(analysis_id=uuid.UUID(masha_analysis), user_id=uuid.UUID(masha["id"]), status="done", content={})
        db.add(plan)
        db.commit()
        plan_id = plan.id

    register("Богдан")
    assert client.get("/api/analyses").json() == []
    assert client.get("/api/stats?weeks=4").json()["total_workouts"] == 0
    assert client.get(f"/api/users/{masha['id']}/history").status_code == 403
    for url in (
        f"/api/analyses/{masha_analysis}",
        f"/api/analyses/{masha_analysis}/video?kind=original",
        f"/api/analyses/{masha_analysis}/critique",
        f"/api/analyses/{masha_analysis}/answers",
        f"/api/analyses/{masha_analysis}/plan",
        f"/api/analyses/{masha_analysis}/progress",
        f"/api/plans/{plan_id}",
    ):
        assert client.get(url).status_code == 404, url
    assert client.post(f"/api/analyses/{masha_analysis}/critique").status_code == 404
    assert client.post(f"/api/analyses/{masha_analysis}/plan").status_code == 404

    login("Маша")
    (item,) = client.get("/api/analyses").json()
    assert item["id"] == masha_analysis
    assert client.get(f"/api/analyses/{masha_analysis}").status_code == 200
    assert client.get("/api/stats?weeks=4").json()["total_workouts"] == 1


def test_anonymous_analysis_opens_by_link(client, sample_video):
    analysis_id = upload(client, sample_video)
    assert client.get(f"/api/analyses/{analysis_id}").status_code == 200
