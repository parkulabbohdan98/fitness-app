"""FastAPI-застосунок. Запуск з кореня репо: uvicorn backend.app.main:app"""

from fastapi import FastAPI

from backend.app import analysis_adapter
from backend.app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)

    app = FastAPI(title="Workout Tracker API")

    @app.get("/api/health")
    def health():
        return {"status": "ok", **analysis_adapter.describe()}

    return app


app = create_app()
