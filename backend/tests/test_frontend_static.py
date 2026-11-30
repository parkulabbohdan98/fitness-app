"""Л-7: бекенд віддає зібраний фронт і робить SPA-fallback, не ховаючи 404 API."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import get_settings  # noqa: E402
from backend.app.main import create_app  # noqa: E402


@pytest.fixture
def spa_client(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "cues").mkdir()
    (dist / "index.html").write_text("<!doctype html><div id=root></div>")
    (dist / "assets" / "app-123.js").write_text("console.log(1)")
    (dist / "cues" / "status_ready.mp3").write_bytes(b"ID3")
    (tmp_path / "secret.txt").write_text("nope")
    monkeypatch.setattr(get_settings(), "frontend_dist", dist)
    with TestClient(create_app()) as c:
        yield c


def test_index_and_spa_routes(spa_client):
    for path in ("/", "/review/abc", "/live?exercise=squats", "/history"):
        r = spa_client.get(path)
        assert r.status_code == 200
        assert "id=root" in r.text


def test_static_files(spa_client):
    r = spa_client.get("/assets/app-123.js")
    assert r.status_code == 200 and "immutable" in r.headers["cache-control"]
    assert spa_client.get("/cues/status_ready.mp3").content == b"ID3"


def test_api_404_is_not_swallowed(spa_client):
    r = spa_client.get("/api/nope")
    assert r.status_code == 404
    assert r.json() == {"detail": "Не знайдено"}
    assert spa_client.get("/api/health").json()["status"] == "ok"


def test_no_path_traversal(spa_client):
    r = spa_client.get("/..%2Fsecret.txt")
    assert "nope" not in r.text
