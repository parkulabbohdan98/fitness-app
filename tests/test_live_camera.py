from pathlib import Path

import tools.live_camera as live_camera
from core.exercises import squats
from tools.live_camera import CUE_SHOW_S, Overlay, print_summary


def test_overlay_shows_status_reps_and_fresh_cue(monkeypatch):
    played = []
    monkeypatch.setattr(live_camera, "play_audio", played.append)
    overlay = Overlay()
    overlay.handle({"type": "status", "state": "ready", "code": "ready", "text": "Можна починати",
                    "audio": "status_ready.mp3"}, now=0.0)
    overlay.handle({"type": "rep", "count": 3, "rep": {"index": 3, "mistakes": []}}, now=1.0)
    overlay.handle({"type": "cue", "code": "forward_lean", "text": "Підніми тулуб",
                    "audio": "forward_lean.mp3"}, now=2.0)
    texts = [text for text, _ in overlay.lines(now=2.5)]
    assert texts == ["Можна починати", "Повторень: 3", "Підніми тулуб"]
    assert [path.name for path in played] == ["status_ready.mp3", "forward_lean.mp3"]


def test_overlay_shows_not_counted_next_to_the_cue(monkeypatch):
    monkeypatch.setattr(live_camera, "play_audio", lambda path: None)
    overlay = Overlay()
    overlay.handle({"type": "rep", "count": 2, "counted": False,
                    "rep": {"index": 3, "mistakes": [], "penalty": 1.4, "reason": "mistakes"}}, now=0.0)
    overlay.handle({"type": "cue", "code": "shallow_depth", "text": "Присідай глибше",
                    "audio": "shallow_depth.mp3"}, now=0.0)
    texts = [text for text, _ in overlay.lines(now=0.5)]
    assert texts[1:] == ["Повторень: 2", live_camera.NOT_COUNTED_TEXTS["mistakes"], "Присідай глибше"]


def test_overlay_hides_cue_after_a_while(monkeypatch):
    monkeypatch.setattr(live_camera, "play_audio", lambda path: None)
    overlay = Overlay()
    overlay.handle({"type": "cue", "code": "shallow_depth", "text": "Присідай глибше",
                    "audio": "shallow_depth.mp3"}, now=0.0)
    assert "Присідай глибше" not in [text for text, _ in overlay.lines(now=CUE_SHOW_S + 0.1)]


def test_play_audio_ignores_missing_file():
    live_camera.play_audio(Path("frontend/public/cues/no_such_cue.mp3"))


def test_summary_prints_tip_for_each_mistake(capsys):
    summary = {"type": "summary", "rep_count": 4, "mistakes": [
        {"code": "shallow_depth", "name": "Недостатня глибина", "share": 0.75, "reps": [1, 2, 4]}]}
    print_summary(summary, squats)
    out = capsys.readouterr().out
    assert "Повторень зараховано: 4 із 4" in out
    assert "75%" in out and "1, 2, 4" in out
    assert squats.MISTAKE_TIPS["shallow_depth"] in out
