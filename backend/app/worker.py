"""Фонова черга аналізів: один потік, бо MediaPipe на CPU важкий і два аналізи паралельно
лише сповільнять обидва. Статус і результат пишуться в БД."""

import logging
import queue
import threading
import uuid
from pathlib import Path

from sqlalchemy import select

from backend.app import analysis_adapter, db
from backend.app.models import Analysis
from backend.app.persistence import store_analysis_rows

log = logging.getLogger(__name__)

GENERIC_ERROR = "Під час аналізу сталася внутрішня помилка. Спробуй ще раз або інше відео."


class AnalysisWorker:
    def __init__(self) -> None:
        self._queue: queue.Queue[uuid.UUID | None] = queue.Queue()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name="analysis-worker", daemon=True)
        self._thread.start()
        self._requeue_unfinished()

    def stop(self, timeout: float = 5.0) -> None:
        if self._thread and self._thread.is_alive():
            self._queue.put(None)
            self._thread.join(timeout)
        self._thread = None

    def submit(self, analysis_id: uuid.UUID) -> None:
        self._queue.put(analysis_id)

    def submit_task(self, func, *args) -> None:
        """Інша фонова задача (LLM-критик, план) у тій самій черзі: один потік на все важке."""
        self._queue.put((func, args))

    def join(self) -> None:
        """Дочекатися, поки черга спорожніє (для тестів)."""
        self._queue.join()

    def _requeue_unfinished(self) -> None:
        """Після перезапуску сервера — дорахувати те, що лишилось у processing."""
        with db.SessionLocal() as session:
            ids = session.scalars(select(Analysis.id).where(Analysis.status == "processing")).all()
        for analysis_id in ids:
            self.submit(analysis_id)
        # Імпорт тут: модуль задач сам імпортує worker
        from backend.app import jobs

        jobs.requeue_unfinished(self)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            try:
                if item is None:
                    return
                if isinstance(item, tuple):
                    func, args = item
                    func(*args)
                else:
                    self.process(item)
            except Exception:  # noqa: BLE001 — воркер не має падати
                log.exception("Збій воркера на %s", item)
            finally:
                self._queue.task_done()

    @staticmethod
    def process(analysis_id: uuid.UUID) -> None:
        with db.SessionLocal() as session:
            row = session.get(Analysis, analysis_id)
            if row is None or row.status != "processing":
                return
            out_dir = Path(row.original_path).parent
            try:
                result = analysis_adapter.analyze(row.original_path, row.exercise, str(out_dir), source=row.source)
            except ValueError as e:
                row.status, row.error = "failed", str(e)
            except Exception:  # noqa: BLE001
                log.exception("analyze() впав на %s", analysis_id)
                row.status, row.error = "failed", GENERIC_ERROR
            else:
                rendered = out_dir / (result.get("rendered_video") or "rendered.mp4")
                row.status = "done"
                row.result = result
                row.rendered_path = str(rendered) if rendered.exists() else None
                store_analysis_rows(session, row.id, result)
            session.commit()


worker = AnalysisWorker()
