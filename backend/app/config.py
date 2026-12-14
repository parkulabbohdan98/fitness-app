"""Налаштування бекенду зі змінних середовища."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # PostgreSQL з docker-compose.yml; для тестів підставляється SQLite
    database_url: str = "postgresql+psycopg://fitness:fitness@localhost:5432/fitness"
    # Тека з відео: STORAGE_DIR/<id>/original.<ext>, rendered.mp4
    storage_dir: Path = Path("storage")
    # 1 — замість core.analysis / core.live працюють заглушки з docs/team/contract.md
    analysis_stub: bool = False
    # Затримка заглушки analyze(), с (у тестах — 0)
    stub_delay_s: float = 3.0
    # Реалізація core.analyzer: rules (правила); ML-аналізатор підставляється сюди пізніше
    analyzer: str = "rules"
    # LLM-критик і план (core/llm.py): провайдер gemini або none (тоді — відгук з правил).
    # Ключ лише з .env / змінних середовища, ніколи з коду
    llm_provider: str = "none"
    llm_model: str = ""
    llm_api_key: str = ""
    max_upload_mb: int = 200
    # Скільки місця має бути вільно в STORAGE_DIR перед прийомом відео (файл + рендер + кадри);
    # якщо менше — видаляються відео найстаріших аналізів (backend/app/storage.py)
    storage_min_free_mb: int = 400
    max_duration_s: float = 120.0
    # Ліміт однієї сесії живого режиму, с
    live_session_limit_s: float = 600.0
    # Зібраний фронт (frontend/dist); якщо теки немає — статика не віддається
    frontend_dist: Path = Path("frontend/dist")


    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Railway / Heroku дають postgres:// чи postgresql:// — SQLAlchemy потрібен драйвер psycopg 3."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
