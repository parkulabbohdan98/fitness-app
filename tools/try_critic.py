"""Ручна перевірка LLM-критика на справжньому відео: аналіз (або готовий result.json) → рев'ю.

Налаштування LLM — як у бекенді: змінні середовища або файл .env у корені репо (не в git):
LLM_PROVIDER (gemini | none), LLM_MODEL, LLM_API_KEY. Без ключа — рев'ю з порад правил.
Після зміни prompts/critic_*.md — прогнати на кількох відео й порівняти вердикти з тим, що видно.

Використання:
  python -m tools.try_critic data/raw/squats/subject_019_squat_bad_side.mp4 --exercise squats --out out/019
  python -m tools.try_critic --result out/019/result.json
"""
import argparse
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.critic import critique  # noqa: E402
from core.llm import make_llm_client  # noqa: E402


def llm_settings():
    """(provider, model, key) як у бекенді: змінні середовища, а якщо їх немає — файл .env у корені."""
    try:
        from backend.app.config import get_settings  # pydantic-settings сам читає .env
    except ImportError:  # бекенд-залежності не встановлені — лише змінні середовища
        return os.environ.get("LLM_PROVIDER"), os.environ.get("LLM_MODEL"), os.environ.get("LLM_API_KEY")
    settings = get_settings()
    return settings.llm_provider, settings.llm_model or None, settings.llm_api_key


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", nargs="?", type=Path, help="відео для аналізу")
    parser.add_argument("--exercise", default="squats")
    parser.add_argument("--out", type=Path, help="тека для rendered.mp4, ключових кадрів і result.json")
    parser.add_argument("--result", type=Path, help="готовий result.json (кадри — у тій самій теці)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.result:
        result = json.loads(args.result.read_text(encoding="utf-8"))
        out_dir = args.result.parent
    elif args.video and args.out:
        from core.analyzer import get_analyzer

        result = get_analyzer().analyze(args.video, args.exercise, args.out)
        out_dir = args.out
        (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    else:
        parser.error("потрібно відео з --out або --result")

    client = make_llm_client(*llm_settings())
    review = critique(result, client, out_dir)
    print(json.dumps(review, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
