"""FastAPI-застосунок. Запуск з кореня репо: uvicorn backend.app.main:app"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.app import analysis_adapter
from backend.app.config import get_settings
from backend.app.routes import analyses, live
from backend.app.worker import worker

FIELD_NAMES = {"video": "файл відео", "exercise": "вправа", "source": "джерело", "limit": "limit", "kind": "kind"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings().storage_dir.mkdir(parents=True, exist_ok=True)
    worker.start()
    yield
    worker.stop()


def create_app() -> FastAPI:
    app = FastAPI(title="Workout Tracker API", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        """Помилки валідації FastAPI — одним українським рядком, як решта API."""
        parts = []
        for err in exc.errors():
            field = str(err.get("loc", ["?"])[-1])
            name = FIELD_NAMES.get(field, field)
            parts.append(f"не вказано поле «{name}»" if err.get("type") == "missing" else f"некоректне поле «{name}»")
        return JSONResponse({"detail": "Помилка запиту: " + "; ".join(parts)}, status_code=422)

    @app.get("/api/health")
    def health():
        return {"status": "ok", **analysis_adapter.describe()}

    app.include_router(analyses.router)
    app.include_router(live.router)
    return app


app = create_app()
