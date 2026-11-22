"""Л-1: сервер стартує, міграції створюють схему, що збігається з моделями."""

import pytest

pytest.importorskip("fastapi")

from alembic import command  # noqa: E402
from alembic.autogenerate import compare_metadata  # noqa: E402
from alembic.config import Config  # noqa: E402
from alembic.migration import MigrationContext  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, inspect  # noqa: E402

from backend.app import models  # noqa: E402,F401 — реєструє таблиці
from backend.app.db import Base  # noqa: E402
from backend.app.main import app  # noqa: E402


def test_health():
    with TestClient(app) as client:
        r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "analysis": "stub", "live": "stub"}


def test_alembic_upgrade_creates_schema(tmp_path):
    url = f"sqlite:///{tmp_path / 'migr.db'}"
    cfg = Config("backend/alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")

    engine = create_engine(url)
    assert {"users", "analyses", "alembic_version"} <= set(inspect(engine).get_table_names())
    # Міграція не розходиться з моделями
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []
