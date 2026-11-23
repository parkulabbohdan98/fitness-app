"""Інтерфейс аналізатора відео: зараз — правила (RuleBasedAnalyzer), пізніше можна підставити ML.

Бекенд викликає get_analyzer().analyze(...), а не core.analysis.analyze напряму. Нова реалізація
(наприклад, MLAnalyzer) має повертати той самий JSON (docs/team/contract.md §2) — тоді LLM-критик,
план і фронт працюють без змін. Яку реалізацію брати — параметр name (у бекенді — з конфігу).
"""
from abc import ABC, abstractmethod

from core import analysis


class Analyzer(ABC):
    """Відео → результат аналізу (dict за docs/team/contract.md §2)."""

    name = "base"

    @abstractmethod
    def analyze(self, video_path, exercise, out_dir, source="upload"):
        """Аналізує відео; пише out_dir/rendered.mp4. ValueError з українським текстом, якщо не вийшло."""


class RuleBasedAnalyzer(Analyzer):
    """MediaPipe → кути → повторення → правила з порогами (core/analysis.py)."""

    name = "rules"

    def analyze(self, video_path, exercise, out_dir, source="upload"):
        return analysis.analyze(video_path, exercise, out_dir, source)


ANALYZERS = {RuleBasedAnalyzer.name: RuleBasedAnalyzer}


def get_analyzer(name=RuleBasedAnalyzer.name):
    """Аналізатор за назвою; ValueError, якщо такого немає."""
    try:
        return ANALYZERS[name]()
    except KeyError:
        raise ValueError(f"Невідомий аналізатор «{name}». Можливі: {', '.join(ANALYZERS)}.") from None
