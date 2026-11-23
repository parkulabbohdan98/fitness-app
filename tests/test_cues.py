from pathlib import Path

from core.analysis import EXERCISES
from core.live import STATUS_TEXTS
from scripts.generate_cues import OUT_DIR, cue_texts

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_cue_texts_cover_every_mistake_and_status():
    texts = cue_texts()
    for exercise in EXERCISES.values():
        for code, text in exercise.MISTAKE_CUES.items():
            assert texts[code] == text
    for code, text in STATUS_TEXTS.items():
        assert texts[f"status_{code}"] == text


def test_every_cue_has_an_audio_file():
    # Упав — змінили / додали текст підказки: `python scripts/generate_cues.py --force`
    missing = [name for name in cue_texts() if not (REPO_ROOT / OUT_DIR / f"{name}.mp3").is_file()]
    assert missing == []
