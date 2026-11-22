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


@pytest.fixture
def tmp_root() -> Path:
    return _TMP
