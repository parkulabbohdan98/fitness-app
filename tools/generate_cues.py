"""Генерує mp3 голосових підказок для живого режиму (docs/team/contract.md §4) → frontend/public/cues/.

Тексти беруться з коду: MISTAKE_CUES кожної вправи → <code>.mp3, STATUS_TEXTS з core/live.py →
status_<code>.mp3. Запускати після зміни цих текстів.

Голос — Microsoft Edge TTS (пакет edge-tts, ставиться окремо: `pip install edge-tts`; у requirements.txt
його немає, бо застосунку він не потрібен — лише цей скрипт). У сервіс ідуть тільки ці короткі тексти.

Використання: python -m tools.generate_cues [--force] [--voice uk-UA-OstapNeural]
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.analysis import EXERCISES  # noqa: E402
from core.live import STATUS_TEXTS  # noqa: E402

OUT_DIR = Path("frontend/public/cues")
DEFAULT_VOICE = "uk-UA-PolinaNeural"


def cue_texts():
    """{ім'я файлу без .mp3: текст}. Однаковий код у різних вправах має мати однаковий текст."""
    texts = {}
    for exercise_name, exercise in EXERCISES.items():
        for code, text in exercise.MISTAKE_CUES.items():
            if texts.get(code, text) != text:
                raise SystemExit(f"Різні підказки для «{code}» у вправах — один файл {code}.mp3 не підійде "
                                 f"({exercise_name}: «{text}», інша: «{texts[code]}»)")
            texts[code] = text
    for code, text in STATUS_TEXTS.items():
        texts[f"status_{code}"] = text
    return texts


async def generate(texts, out_dir, voice, force):
    import edge_tts  # dev-інструмент, потрібен лише тут

    out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        path = out_dir / f"{name}.mp3"
        if path.exists() and path.stat().st_size > 0 and not force:
            print(f"  є: {path.name}")
            continue
        # Пишемо в тимчасовий файл і перейменовуємо: обірваний запуск не лишить «готовий» порожній mp3
        partial = path.with_suffix(".part")
        try:
            await edge_tts.Communicate(text, voice).save(str(partial))
            if partial.stat().st_size == 0:
                raise SystemExit(f"Порожній файл: {path}")
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)
        print(f"  новий: {path.name} — «{text}»")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="перезаписати наявні файли")
    parser.add_argument("--voice", default=DEFAULT_VOICE, help=f"голос Edge TTS (за замовчуванням {DEFAULT_VOICE})")
    args = parser.parse_args()
    asyncio.run(generate(cue_texts(), OUT_DIR, args.voice, args.force))


if __name__ == "__main__":
    main()
