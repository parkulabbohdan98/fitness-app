"""Тести бекенду: SQLite у тимчасовій теці, заглушка аналізу без затримки.

Змінні середовища виставляються до імпорту backend.*, бо налаштування кешуються.
"""

import os
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="fitness-backend-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'test.db'}"
os.environ["STORAGE_DIR"] = str(_TMP / "storage")
os.environ["ANALYSIS_STUB"] = "1"
os.environ["STUB_DELAY_S"] = "0"
os.environ["FRONTEND_DIST"] = str(_TMP / "no-dist")
# Тести не ходять до справжньої LLM, навіть якщо в .env є ключ (змінні середовища важливіші за .env)
os.environ["LLM_PROVIDER"] = "none"
os.environ["LLM_API_KEY"] = ""


@pytest.fixture
def tmp_root() -> Path:
    return _TMP


@pytest.fixture
def client():
    """TestClient з чистою БД і запущеним воркером."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from backend.app import models  # noqa: F401
    from backend.app.db import Base, engine
    from backend.app.main import app

    from backend.app.auth import login_limiter

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    login_limiter._failures.clear()
    with TestClient(app) as c:
        yield c


PASSWORD = "пароль-12345"


@pytest.fixture
def register(client):
    """Реєструє користувача й лишає client увійденим ним (cookie сесії); повертає {id, name, created_at}.

    Щоб діяти від іншого користувача — ще раз register(...) з іншим логіном або login(...).
    """
    def _register(login="Богдан", password=PASSWORD):
        response = client.post("/api/auth/register", json={"login": login, "password": password})
        assert response.status_code == 200, response.text
        return response.json()

    return _register


@pytest.fixture
def login(client):
    def _login(login="Богдан", password=PASSWORD):
        response = client.post("/api/auth/login", json={"login": login, "password": password})
        assert response.status_code == 200, response.text
        return response.json()

    return _login


@pytest.fixture(scope="session")
def sample_video(tmp_path_factory) -> Path:
    """Справжнє коротке mp4 (1 с, 10 кадрів), щоб OpenCV міг прочитати тривалість."""
    import cv2
    import numpy as np

    path = tmp_path_factory.mktemp("video") / "set.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 64))
    for i in range(10):
        writer.write(np.full((64, 64, 3), i * 20, dtype=np.uint8))
    writer.release()
    return path
