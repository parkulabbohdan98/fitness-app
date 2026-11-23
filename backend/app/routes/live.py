"""WebSocket живого режиму /ws/live (docs/team/contract.md §4).

Браузер шле 33 точки пози на кадр, сервер рахує повторення й помилки через core.live
і відповідає повідомленнями status / rep / cue / summary. Кривий кадр — повідомлення error,
сесія триває далі.
"""

import asyncio
import json
import math
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from backend.app import analysis_adapter
from backend.app.config import get_settings

router = APIRouter()

N_LANDMARKS = 33
MAX_FRAME_SIDE = 10000


class FrameError(ValueError):
    """Повідомлення клієнта некоректне — шлемо error і працюємо далі."""


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def parse_start(msg: dict) -> tuple[str, tuple[int, int]]:
    exercise = msg.get("exercise")
    exercises = analysis_adapter.exercises()
    if exercise not in exercises:
        raise FrameError(f"Невідома вправа «{exercise}». Доступні: {', '.join(exercises)}")
    w, h = msg.get("width"), msg.get("height")
    if not all(isinstance(v, int) and not isinstance(v, bool) and 0 < v <= MAX_FRAME_SIDE for v in (w, h)):
        raise FrameError("Некоректний розмір кадру: width і height — додатні цілі числа")
    return exercise, (w, h)


def parse_frame(msg: dict, last_t_ms: float | None) -> tuple[float, list | None]:
    t_ms = msg.get("t_ms")
    if not _is_number(t_ms):
        raise FrameError("Кадр без коректного t_ms")
    if last_t_ms is not None and t_ms <= last_t_ms:
        raise FrameError("t_ms має строго зростати")
    points = msg.get("landmarks")
    if points is None:
        return float(t_ms), None
    if not isinstance(points, list) or len(points) != N_LANDMARKS:
        raise FrameError(f"Очікується {N_LANDMARKS} точки пози")
    for p in points:
        if not isinstance(p, list) or len(p) != 4 or not all(_is_number(v) for v in p):
            raise FrameError("Кожна точка — 4 числа: x, y, z, visibility")
    return float(t_ms), points


@router.websocket("/ws/live")
async def live(ws: WebSocket):
    await ws.accept()
    limit_s = get_settings().live_session_limit_s
    deadline = time.monotonic() + limit_s
    analyzer = None
    last_t_ms: float | None = None

    async def send_error(text: str):
        await ws.send_json({"type": "error", "text": text})

    async def finish_and_close():
        if analyzer is not None:
            await ws.send_json(await run_in_threadpool(analyzer.finish))
        await ws.close()

    try:
        while True:
            remaining = deadline - time.monotonic()
            try:
                raw = await asyncio.wait_for(ws.receive_text(), timeout=max(remaining, 0))
            except TimeoutError:
                await send_error(f"Сесію завершено: максимум {limit_s / 60:.0f} хв")
                await finish_and_close()
                return

            try:
                msg = json.loads(raw)
                if not isinstance(msg, dict):
                    raise ValueError
            except ValueError:
                await send_error("Повідомлення має бути JSON-об'єктом")
                continue

            kind = msg.get("type")
            try:
                if kind == "start":
                    if analyzer is not None:
                        raise FrameError("Сесію вже розпочато")
                    exercise, frame_size = parse_start(msg)
                    try:
                        analyzer = analysis_adapter.make_live_analyzer(exercise, frame_size)
                    except ValueError as e:
                        raise FrameError(str(e)) from e
                elif kind == "frame":
                    if analyzer is None:
                        raise FrameError("Спершу надішли start")
                    t_ms, points = parse_frame(msg, last_t_ms)
                    last_t_ms = t_ms
                    pose = analysis_adapter.landmarks_from_json(points)
                    try:
                        messages = await run_in_threadpool(analyzer.update, pose, t_ms)
                    except ValueError as e:
                        # Контракт §4: межа кадрів підходу — error з текстом і закриття
                        await send_error(str(e))
                        await ws.close()
                        return
                    for out in messages:
                        await ws.send_json(out)
                elif kind == "stop":
                    await finish_and_close()
                    return
                else:
                    raise FrameError(f"Невідомий тип повідомлення: {kind}")
            except FrameError as e:
                await send_error(str(e))
    except WebSocketDisconnect:
        return
