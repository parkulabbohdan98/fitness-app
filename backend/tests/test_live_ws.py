"""Л-4: WebSocket /ws/live на заглушці LiveAnalyzer."""

import pytest

pytest.importorskip("fastapi")

from starlette.websockets import WebSocketDisconnect  # noqa: E402

from backend.app.config import get_settings  # noqa: E402

POSE = [[0.5, 0.5, 0.0, 0.99]] * 33


def frame(t_ms, landmarks=POSE):
    return {"type": "frame", "t_ms": t_ms, "landmarks": landmarks}


def start(ws, exercise="squats"):
    ws.send_json({"type": "start", "exercise": exercise, "width": 720, "height": 1280})


def test_happy_path(client):
    with client.websocket_connect("/ws/live") as ws:
        start(ws)
        ws.send_json(frame(0, None))
        assert ws.receive_json()["code"] == "no_person"

        ws.send_json(frame(100))
        ready = ws.receive_json()
        assert ready == {"type": "status", "state": "ready", "code": "ready",
                         "text": "Можна починати", "audio": "status_ready.mp3"}

        # Заглушка: повторення кожні 3 с, підказка на кожне друге
        ws.send_json(frame(3200))
        rep1 = ws.receive_json()
        assert rep1["type"] == "rep" and rep1["count"] == 1 and rep1["rep"]["mistakes"] == []

        ws.send_json(frame(6300))
        rep2 = ws.receive_json()
        assert rep2["count"] == 2 and rep2["rep"]["mistakes"][0]["code"] == "forward_lean"
        cue = ws.receive_json()
        assert cue == {"type": "cue", "code": "forward_lean", "text": "Підніми тулуб", "audio": "forward_lean.mp3"}

        ws.send_json({"type": "stop"})
        summary = ws.receive_json()
        assert summary["type"] == "summary" and summary["rep_count"] == 2
        assert summary["mistakes"][0]["reps"] == [2]
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


@pytest.mark.parametrize(
    "bad, text",
    [
        ({"type": "frame", "t_ms": 50, "landmarks": [[0.5, 0.5, 0, 1]] * 32}, "33 точки"),
        ({"type": "frame", "t_ms": 50, "landmarks": [[0.5, 0.5, 0]] * 33}, "4 числа"),
        ({"type": "frame", "t_ms": 50, "landmarks": [["a", 0.5, 0, 1]] * 33}, "4 числа"),
        ({"type": "frame", "t_ms": "soon", "landmarks": None}, "t_ms"),
        ({"type": "wave"}, "Невідомий тип"),
    ],
)
def test_bad_frame_reports_error_and_continues(client, bad, text):
    with client.websocket_connect("/ws/live") as ws:
        start(ws)
        ws.send_json(bad)
        err = ws.receive_json()
        assert err["type"] == "error" and text in err["text"]
        # Сесія жива: наступний нормальний кадр обробляється
        ws.send_json(frame(100))
        assert ws.receive_json()["state"] == "ready"


def test_t_ms_must_increase(client):
    with client.websocket_connect("/ws/live") as ws:
        start(ws)
        ws.send_json(frame(100))
        ws.receive_json()
        ws.send_json(frame(100))
        assert "зростати" in ws.receive_json()["text"]
        ws.send_json(frame(50))
        assert "зростати" in ws.receive_json()["text"]


def test_invalid_json_and_frame_before_start(client):
    with client.websocket_connect("/ws/live") as ws:
        ws.send_text("{oops")
        assert "JSON" in ws.receive_json()["text"]
        ws.send_json(frame(100))
        assert ws.receive_json()["text"] == "Спершу надішли start"


def test_unknown_exercise(client):
    with client.websocket_connect("/ws/live") as ws:
        start(ws, exercise="burpees")
        assert "Невідома вправа" in ws.receive_json()["text"]
        start(ws)  # після помилки можна почати знову
        ws.send_json(frame(100))
        assert ws.receive_json()["state"] == "ready"


def test_analyzer_frame_limit_sends_error_and_closes(client, monkeypatch):
    from backend.app import analysis_adapter

    def too_many(self, pose, t_ms):
        raise ValueError("Підхід задовгий: максимум 10 хв")

    monkeypatch.setattr(analysis_adapter.StubLiveAnalyzer, "update", too_many)
    with client.websocket_connect("/ws/live") as ws:
        start(ws)
        ws.send_json(frame(100))
        assert ws.receive_json() == {"type": "error", "text": "Підхід задовгий: максимум 10 хв"}
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_session_time_limit(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "live_session_limit_s", 0.2)
    with client.websocket_connect("/ws/live") as ws:
        start(ws)
        err = ws.receive_json()
        assert err["type"] == "error" and "Сесію завершено" in err["text"]
        assert ws.receive_json()["type"] == "summary"
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
