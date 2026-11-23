"""Єдине місце, що імпортує core.analysis і core.live (див. docs/team/contract.md).

Якщо ANALYSIS_STUB=1 або модулів Богдана ще немає — працюють заглушки,
що повертають приклади з контракту. Так бекенд і фронт розвиваються без чекання на core.
"""

import json
import logging
import shutil
import time
from pathlib import Path

from backend.app.config import get_settings

log = logging.getLogger(__name__)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "analysis_example.json"
DEFAULT_EXERCISES = ("pushups", "squats")

try:  # pragma: no cover - залежить від стану core/
    from core import analysis as _core_analysis
    from core.analyzer import get_analyzer as _get_analyzer
except ImportError:
    _core_analysis = None
    _get_analyzer = None

try:  # pragma: no cover
    from core import live as _core_live
except ImportError:
    _core_live = None


def _use_stub_analysis() -> bool:
    return get_settings().analysis_stub or _core_analysis is None


def _use_stub_live() -> bool:
    return get_settings().analysis_stub or _core_live is None


def exercises() -> tuple[str, ...]:
    if _core_analysis is not None and hasattr(_core_analysis, "EXERCISES"):
        return tuple(_core_analysis.EXERCISES)
    return DEFAULT_EXERCISES


# ---------- Аналіз відео ----------

def load_example() -> dict:
    with open(FIXTURE_PATH, encoding="utf-8") as f:
        return json.load(f)


def stub_analyze(video_path: str, exercise: str, out_dir: str, source: str = "upload") -> dict:
    """Заглушка analyze(): чекає stub_delay_s, «рендерить» копією оригіналу і віддає приклад."""
    if exercise not in exercises():
        raise ValueError(f"Невідома вправа: {exercise}")
    time.sleep(get_settings().stub_delay_s)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(video_path, out / "rendered.mp4")
    result = load_example()
    result["exercise"] = exercise
    result["source"] = source
    return result


def analyze(video_path: str, exercise: str, out_dir: str, source: str = "upload") -> dict:
    """Повний аналіз відео (контракт §2). ValueError — зрозуміла користувачу помилка."""
    if _use_stub_analysis():
        return stub_analyze(video_path, exercise, out_dir, source)
    # Реалізація з конфігу (ANALYZER): rules зараз, ML — пізніше, з тим самим JSON
    return _get_analyzer(get_settings().analyzer).analyze(video_path, exercise, out_dir, source=source)


# ---------- Живий режим ----------

def stub_landmarks_from_json(points):
    """Заглушка core.live.landmarks_from_json: точки не перетворює, лише пропускає далі."""
    return None if points is None else points


class StubLiveAnalyzer:
    """Заглушка core.live.LiveAnalyzer: `ready` на першому кадрі з людиною,
    повторення кожні 3 с, підказка на кожне друге повторення."""

    REP_EVERY_MS = 3000.0

    def __init__(self, exercise: str, frame_size: tuple[int, int]):
        if exercise not in exercises():
            raise ValueError(f"Невідома вправа: {exercise}")
        self.exercise = exercise
        self.frame_size = frame_size
        self.state = None
        self.count = 0
        self.last_rep_ms = None
        self.cue_reps = []

    def _cue(self) -> dict:
        example = load_example()
        rule = example["rules"][1] if self.exercise == "squats" else example["rules"][0]
        return {"code": rule["code"], "text": rule["cue"], "audio": f"{rule['code']}.mp3"}

    def update(self, pose, timestamp_ms: float) -> list[dict]:
        msgs = []
        if pose is None:
            if self.state != "no_person":
                self.state = "no_person"
                msgs.append({"type": "status", "state": "not_ready", "code": "no_person",
                             "text": "Не бачу тебе в кадрі", "audio": "status_no_person.mp3"})
            return msgs
        if self.state != "ready":
            self.state = "ready"
            self.last_rep_ms = timestamp_ms
            msgs.append({"type": "status", "state": "ready", "code": "ready",
                         "text": "Можна починати", "audio": "status_ready.mp3"})
            return msgs
        if timestamp_ms - self.last_rep_ms >= self.REP_EVERY_MS:
            self.last_rep_ms = timestamp_ms
            self.count += 1
            cue = self._cue()
            mistakes = []
            if self.count % 2 == 0:
                mistakes = [{"code": cue["code"], "value": 27.0, "limit": 20, "excess": 7.0}]
                self.cue_reps.append(self.count)
            msgs.append({"type": "rep", "count": self.count,
                         "rep": {"index": self.count, "mistakes": mistakes}})
            if mistakes:
                msgs.append({"type": "cue", **cue})
        return msgs

    def finish(self) -> dict:
        mistakes = []
        if self.cue_reps:
            cue = self._cue()
            mistakes.append({"code": cue["code"], "name": cue["text"],
                             "share": round(len(self.cue_reps) / self.count, 2), "reps": self.cue_reps})
        return {"type": "summary", "rep_count": self.count, "mistakes": mistakes}


def landmarks_from_json(points):
    if _use_stub_live():
        return stub_landmarks_from_json(points)
    return _core_live.landmarks_from_json(points)


def make_live_analyzer(exercise: str, frame_size: tuple[int, int]):
    if _use_stub_live():
        return StubLiveAnalyzer(exercise, frame_size)
    return _core_live.LiveAnalyzer(exercise, frame_size)


def describe() -> dict:
    """Що зараз працює — справжній core чи заглушки (для /api/health)."""
    return {"analysis": "stub" if _use_stub_analysis() else "core",
            "live": "stub" if _use_stub_live() else "core"}
