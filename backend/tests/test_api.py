"""Л-3: REST API за docs/team/contract.md §3 (заглушка аналізу, SQLite)."""

import pytest

pytest.importorskip("fastapi")

from backend.app import analysis_adapter  # noqa: E402
from backend.app.config import get_settings  # noqa: E402
from backend.app.worker import worker  # noqa: E402


def upload(client, path, exercise="squats", source=None, name=None):
    data = {"exercise": exercise}
    if source:
        data["source"] = source
    with open(path, "rb") as f:
        return client.post("/api/analyses", data=data, files={"video": (name or path.name, f, "video/mp4")})


def test_upload_analyze_and_fetch(client, sample_video):
    r = upload(client, sample_video)
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "processing"

    worker.join()
    r = client.get(f"/api/analyses/{body['id']}")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "done"
    assert data["error"] is None
    assert data["exercise"] == "squats" and data["source"] == "upload"
    assert data["created_at"].endswith(("Z", "+00:00"))
    assert data["result"]["rep_count"] == 3
    assert data["result"]["exercise"] == "squats"


def test_source_live_is_kept(client, sample_video):
    r = upload(client, sample_video, exercise="pushups", source="live", name="live.webm")
    assert r.status_code == 202
    worker.join()
    data = client.get(f"/api/analyses/{r.json()['id']}").json()
    assert data["source"] == "live"
    assert data["result"]["source"] == "live"


def test_unknown_exercise(client, sample_video):
    r = upload(client, sample_video, exercise="burpees")
    assert r.status_code == 422
    assert "Невідома вправа" in r.json()["detail"]


def test_bad_extension(client, sample_video):
    r = upload(client, sample_video, name="photo.png")
    assert r.status_code == 422
    assert "Непідтримуваний формат" in r.json()["detail"]


def test_missing_field_message_is_ukrainian(client, sample_video):
    with open(sample_video, "rb") as f:
        r = client.post("/api/analyses", files={"video": ("set.mp4", f, "video/mp4")})
    assert r.status_code == 422
    assert r.json()["detail"] == "Помилка запиту: не вказано поле «вправа»"


def test_too_large(client, sample_video, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    r = upload(client, sample_video)
    assert r.status_code == 413
    assert "завеликий" in r.json()["detail"]


def test_too_long(client, sample_video, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_duration_s", 0.5)
    r = upload(client, sample_video)
    assert r.status_code == 422
    assert "задовге" in r.json()["detail"]


def test_not_a_video(client, tmp_path):
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(b"not a video at all" * 100)
    before = set(get_settings().storage_dir.iterdir())
    r = upload(client, junk)
    assert r.status_code == 422
    assert "Не вдалося прочитати відео" in r.json()["detail"]
    # Відхилений файл не лишається на диску
    assert set(get_settings().storage_dir.iterdir()) == before


def test_analyze_value_error_marks_failed(client, sample_video, monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("Людину в кадрі не знайдено")

    monkeypatch.setattr(analysis_adapter, "analyze", boom)
    r = upload(client, sample_video)
    worker.join()
    data = client.get(f"/api/analyses/{r.json()['id']}").json()
    assert data["status"] == "failed"
    assert data["error"] == "Людину в кадрі не знайдено"
    assert data["result"] is None


def test_analyze_crash_marks_failed_with_generic_text(client, sample_video, monkeypatch):
    def crash(*args, **kwargs):
        raise RuntimeError("segfault-ish")

    monkeypatch.setattr(analysis_adapter, "analyze", crash)
    r = upload(client, sample_video)
    worker.join()
    data = client.get(f"/api/analyses/{r.json()['id']}").json()
    assert data["status"] == "failed"
    assert "внутрішня помилка" in data["error"]


def test_unknown_id(client):
    r = client.get("/api/analyses/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
    assert r.json()["detail"] == "Аналіз не знайдено"


def test_video_supports_range(client, sample_video):
    r = upload(client, sample_video)
    worker.join()
    analysis_id = r.json()["id"]
    size = sample_video.stat().st_size

    full = client.get(f"/api/analyses/{analysis_id}/video?kind=rendered")
    assert full.status_code == 200
    assert full.headers["accept-ranges"] == "bytes"
    assert full.headers["content-type"] == "video/mp4"
    assert len(full.content) == size

    part = client.get(f"/api/analyses/{analysis_id}/video?kind=original", headers={"Range": "bytes=0-99"})
    assert part.status_code == 206
    assert part.headers["content-range"] == f"bytes 0-99/{size}"
    assert len(part.content) == 100


def test_history(client, sample_video, register):
    register()
    ids = [upload(client, sample_video).json()["id"] for _ in range(3)]
    worker.join()
    r = client.get("/api/analyses?limit=2")
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 2
    assert [i["id"] for i in items] == ids[::-1][:2]
    assert items[0]["rep_count"] == 3
    assert items[0]["mistakes"] == ["shallow_depth"]
    assert set(items[0]) == {"id", "exercise", "source", "created_at", "status", "rep_count", "mistakes"}
