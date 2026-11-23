import pytest

from core import analyzer
from core.analyzer import Analyzer, RuleBasedAnalyzer, get_analyzer


def test_default_analyzer_is_rule_based():
    assert isinstance(get_analyzer(), RuleBasedAnalyzer)
    assert isinstance(get_analyzer("rules"), Analyzer)


def test_unknown_analyzer_is_rejected():
    with pytest.raises(ValueError):
        get_analyzer("ml")


def test_rule_based_analyzer_delegates_to_core_analysis(monkeypatch):
    calls = []
    monkeypatch.setattr(analyzer.analysis, "analyze", lambda *args: calls.append(args) or {"rep_count": 3})
    assert get_analyzer().analyze("video.mp4", "squats", "out", "live") == {"rep_count": 3}
    assert calls == [("video.mp4", "squats", "out", "live")]


def test_new_analyzer_plugs_in_without_changes(monkeypatch):
    class FakeML(Analyzer):
        name = "ml"

        def analyze(self, video_path, exercise, out_dir, source="upload"):
            return {"exercise": exercise}

    monkeypatch.setitem(analyzer.ANALYZERS, "ml", FakeML)
    assert get_analyzer("ml").analyze("v.mp4", "squats", "out") == {"exercise": "squats"}
