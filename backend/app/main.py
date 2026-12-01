"""FastAPI-застосунок. Запуск з кореня репо: uvicorn backend.app.main:app"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from backend.app import analysis_adapter
from backend.app.config import get_settings
from backend.app.routes import analyses, critique, live, plans, stats, users
from backend.app.worker import worker

FIELD_NAMES = {
    "video": "файл відео", "exercise": "вправа", "source": "джерело", "limit": "limit", "kind": "kind",
    "weeks": "weeks", "tz": "tz", "login": "логін", "password": "пароль",
}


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
    app.include_router(stats.router)
    app.include_router(users.router)
    app.include_router(users.auth_router)
    app.include_router(critique.router)
    app.include_router(plans.router)
    mount_frontend(app, get_settings().frontend_dist)
    return app


def mount_frontend(app: FastAPI, dist: Path) -> None:
    """Зібраний фронт (frontend/dist) з того ж сервера: файли як є, решта шляхів — index.html (SPA)."""
    index = dist / "index.html"
    if not index.is_file():
        return
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith(("api/", "ws/")) or path in ("api", "ws"):
            raise HTTPException(404, "Не знайдено")
        candidate = (root / path).resolve()
        if path and candidate.is_file() and root in candidate.parents:
            # Файли з хешем в імені кешуються назавжди, index.html — ні
            headers = {"Cache-Control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else None
            return FileResponse(candidate, headers=headers)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()
