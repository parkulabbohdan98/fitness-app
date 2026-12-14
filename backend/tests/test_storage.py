"""Місце на диску для відео: прибирання старих відео, 507 замість 500, порожній файл (баги T3 №3–5, 8)."""

import io
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from backend.app import storage  # noqa: E402
from backend.app.config import get_settings  # noqa: E402
from backend.app.worker import worker  # noqa: E402
from backend.tests.test_api import upload  # noqa: E402

PLENTY = 10 * 1024**3


def finished_upload(client, sample_video) -> str:
    r = upload(client, sample_video)
    assert r.status_code == 202, r.text
    worker.join()
    return r.json()["id"]


def storage_folders() -> set[Path]:
    return set(get_settings().storage_dir.iterdir())


def test_old_videos_are_removed_when_disk_is_full(client, sample_video, monkeypatch):
    old_id = finished_upload(client, sample_video)
    new_id = finished_upload(client, sample_video)
    old_folder = get_settings().storage_dir / old_id
    # Диск «повний», поки лежить відео найстарішого аналізу
    monkeypatch.setattr(storage, "free_bytes", lambda _: 0 if old_folder.exists() else PLENTY)

    r = upload(client, sample_video)

    assert r.status_code == 202, r.text
    assert not old_folder.exists()
    assert (get_settings().storage_dir / new_id).exists()
    # Результат аналізу лишився, зникло лише відео
    assert client.get(f"/api/analyses/{old_id}").json()["result"]["rep_count"] == 3
    assert client.get(f"/api/analyses/{old_id}/video").status_code == 404


def test_full_disk_gives_507_with_explanation(client, sample_video, monkeypatch):
    monkeypatch.setattr(storage, "free_bytes", lambda _: 0)
    before = storage_folders()

    r = upload(client, sample_video)

    assert r.status_code == 507
    assert "місце" in r.json()["detail"]
    assert storage_folders() == before


def test_write_error_gives_507_and_leaves_no_folder(client, sample_video, monkeypatch):
    import backend.app.routes.analyses as analyses_routes

    def no_space(*args, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(analyses_routes, "video_duration_s", no_space)
    before = storage_folders()

    r = upload(client, sample_video)

    assert r.status_code == 507
    assert storage_folders() == before


def test_empty_file_is_rejected_before_touching_disk(client, monkeypatch):
    # Навіть на повному диску порожній файл — зрозуміла 422, а не помилка сервера
    monkeypatch.setattr(storage, "free_bytes", lambda _: 0)
    before = storage_folders()

    r = client.post("/api/analyses", data={"exercise": "squats"},
                    files={"video": ("empty.mp4", io.BytesIO(b""), "video/mp4")})

    assert r.status_code == 422
    assert r.json()["detail"] == "Файл порожній"
    assert storage_folders() == before


def test_cleanup_never_leaves_storage_dir(client, sample_video, monkeypatch, tmp_path):
    analysis_id = finished_upload(client, sample_video)
    outside = tmp_path / "outside" / "original.mp4"
    outside.parent.mkdir()
    outside.write_bytes(b"x")
    from backend.app.db import SessionLocal
    from backend.app.models import Analysis

    with SessionLocal() as session:
        session.get(Analysis, __import__("uuid").UUID(analysis_id)).original_path = str(outside)
        session.commit()
    monkeypatch.setattr(storage, "free_bytes", lambda _: 0)

    upload(client, sample_video)

    assert outside.exists()
