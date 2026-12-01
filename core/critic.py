"""LLM-критик (крок 3 пайплайну): суддя помилок алгоритму, опис, персональні поради, запитання.

Вхід — результат аналізу (docs/team/contract.md §2) з ключовими кадрами (core/keyframes.py) і,
якщо є, історія попередніх сесій. Вихід — dict:
  {verdicts: [{error_id, verdict, reason}], summary, mistakes: [{code, name, text}], advice: [...],
   questions: [...], source: "llm" | "rules", model}
Відповідь LLM перевіряється Pydantic-схемою CritiqueOut і check_critique (вердикт для кожної помилки,
лише невідхилені помилки в описі); невалідна — повтор (core/llm.generate_validated). Якщо LLM
вимкнена чи недоступна — відгук з порад правил (source="rules"), усі вердикти uncertain.

Промпти — prompts/critic_system.md і prompts/critic_user.md.
"""
import json
import logging
from pathlib import Path
from string import Template
from typing import Literal

from pydantic import BaseModel, Field

from core.llm import LLMError, generate_validated

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
SYSTEM_PROMPT = PROMPTS_DIR / "critic_system.md"
USER_PROMPT = PROMPTS_DIR / "critic_user.md"

# Скільки минулих сесій показувати критику: більше — довгий запит, а користі мало
MAX_HISTORY_SESSIONS = 5
LLM, RULES = "llm", "rules"
CONFIRMED, REJECTED, UNCERTAIN = "confirmed", "rejected", "uncertain"

# Запитання, коли LLM недоступна (human-in-the-loop працює й без неї)
DEFAULT_QUESTIONS = [
    "Чи відповідають знайдені помилки тому, що ти відчував під час підходу?",
    "Де відчувався дискомфорт або найбільша втома?",
    "Наскільки важким був підхід за шкалою від 1 до 10?",
]
NO_LLM_REASON = "Перевірка LLM недоступна — помилку знайшов лише алгоритм."


class ErrorVerdict(BaseModel):
    error_id: str
    verdict: Literal["confirmed", "rejected", "uncertain"]
    reason: str = Field(min_length=1, max_length=400)


class MistakeNote(BaseModel):
    code: str
    text: str = Field(min_length=1, max_length=600)


class CritiqueOut(BaseModel):
    verdicts: list[ErrorVerdict]
    summary: str = Field(min_length=1, max_length=900)
    mistakes: list[MistakeNote] = Field(max_length=6)
    advice: list[str] = Field(min_length=1, max_length=4)
    questions: list[str] = Field(min_length=2, max_length=4)


def error_id(rep_index, code):
    """Ідентифікатор помилки повторення для судді (у БД — пара rep_index + code)."""
    return f"r{rep_index}:{code}"


def critic_input(result, keyframes=None, history=None):
    """Стислий JSON для LLM: помилки з id і номером кадру-зображення, правила, метрики, історія."""
    keyframes = result.get("keyframes", []) if keyframes is None else keyframes
    rules = {rule["code"]: rule for rule in result["rules"]}
    errors = []
    for rep in result["reps"]:
        for mistake in rep["mistakes"]:
            code = mistake["code"]
            errors.append({
                "id": error_id(rep["index"], code),
                "rep": rep["index"],
                "code": code,
                "name": rules[code]["name"],
                "value": mistake.get("value"),
                "limit": mistake["limit"],
                "unit": rules[code].get("unit", "°"),
                "excess": mistake.get("excess"),
                "time_s": mistake["worst_s"],
                "confidence": mistake.get("confidence"),
                "image": _image_of(keyframes, rep["index"], code),
            })
    return {
        "exercise": result["exercise"],
        "rep_count": result["rep_count"],
        "usable": result["usable"],
        "warnings": result["warnings"],
        "metrics": result.get("metrics", {}),
        "rules": [{key: rule[key] for key in ("code", "name", "direction", "limit", "tip")} | {"unit": rule.get("unit", "°")}
                  for rule in result["rules"]],
        "errors": errors,
        "history": list(history or [])[:MAX_HISTORY_SESSIONS],
    }


def check_critique(critique, payload):
    """ValueError, якщо відповідь не узгоджена з помилками алгоритму (тоді — повтор запиту)."""
    expected = {error["id"] for error in payload["errors"]}
    given = [verdict.error_id for verdict in critique.verdicts]
    if len(given) != len(set(given)):
        raise ValueError("у verdicts є повтори error_id")
    if set(given) != expected:
        missing, extra = sorted(expected - set(given)), sorted(set(given) - expected)
        raise ValueError(f"verdicts мають покрити рівно всі error_id; бракує {missing}, зайві {extra}")
    kept = {_code_of(v.error_id) for v in critique.verdicts if v.verdict != REJECTED}
    codes = [note.code for note in critique.mistakes]
    if len(codes) != len(set(codes)):
        raise ValueError("у mistakes код помилки повторюється")
    if set(codes) - kept:
        raise ValueError(f"mistakes описують відхилені або невідомі помилки: {sorted(set(codes) - kept)}")


def critique(result, client, out_dir=None, history=None):
    """Рев'ю сесії: LLM з кадрами, а без LLM (client None чи збій) — відгук з правил."""
    if client is None:
        return rules_critique(result, critic_input(result, history=history))
    # Номери зображень у вхідному JSON — лише з кадрів, що справді йдуть у запит
    images = _load_images(out_dir, result.get("keyframes", []))
    keyframes = [frame for frame, _ in images]
    payload = critic_input(result, keyframes, history)
    try:
        parsed = generate_validated(
            client,
            SYSTEM_PROMPT.read_text(encoding="utf-8"),
            _user_prompt(payload, keyframes, images),
            [image for _, image in images],
            CritiqueOut,
            check=lambda answer: check_critique(answer, payload),
        )
    except LLMError as error:
        logger.warning("LLM-критик не вдався (%s) — відгук з правил", error)
        return rules_critique(result, payload)
    names = {rule["code"]: rule["name"] for rule in result["rules"]}
    return {
        "verdicts": [verdict.model_dump() for verdict in parsed.verdicts],
        "summary": parsed.summary,
        "mistakes": [{"code": note.code, "name": names.get(note.code, note.code), "text": note.text}
                     for note in parsed.mistakes],
        "advice": parsed.advice,
        "questions": parsed.questions,
        "source": LLM,
        "model": client.model,
    }


def rules_critique(result, payload=None):
    """Без LLM: усі вердикти uncertain, опис і поради — з помилок відео та порад правил."""
    payload = payload or critic_input(result)
    mistakes = [{"code": m["code"], "name": m["name"],
                 "text": f"У {len(m['reps'])} з {result['rep_count']} повторень (до {m['max_excess']:.0f} понад норму)."}
                for m in result["mistakes"]]
    if result["rep_count"] == 0:
        summary = "Повторень не знайдено — зніми підхід збоку так, щоб усе тіло було в кадрі."
    elif mistakes:
        summary = f"Повторень: {result['rep_count']} — гарна робота. Над чим ще попрацювати: " + \
            ", ".join(m["name"].lower() for m in mistakes) + "."
    else:
        summary = f"Повторень: {result['rep_count']} — техніка в нормі, так тримати."
    if result["warnings"]:
        summary = "Результат може бути неточним: " + " ".join(result["warnings"]) + " " + summary
    advice = [m["tip"] for m in result["mistakes"]][:4] or ["Тримай ту саму техніку й темп у наступному підході."]
    return {
        "verdicts": [{"error_id": error["id"], "verdict": UNCERTAIN, "reason": NO_LLM_REASON}
                     for error in payload["errors"]],
        "summary": summary,
        "mistakes": mistakes,
        "advice": advice,
        "questions": DEFAULT_QUESTIONS,
        "source": RULES,
        "model": None,
    }


def _user_prompt(payload, keyframes, images):
    described = [f"Зображення {n}: {_describe(frame)}" for n, (frame, _) in enumerate(images, start=1)]
    return Template(USER_PROMPT.read_text(encoding="utf-8")).substitute(
        input_json=json.dumps(payload, ensure_ascii=False, indent=1),
        images="\n".join(described) or "(кадрів немає — оцінюй за числами й частіше обирай uncertain)",
    )


def _describe(frame):
    kinds = {"mistake": "помилка", "bottom": "низ повторення", "normal": "для порівняння"}
    codes = ", ".join(frame["codes"]) or "—"
    return f"{frame['time_s']:.1f} с, повторення {frame['rep']}, {kinds.get(frame['kind'], frame['kind'])}, помилки: {codes}"


def _load_images(out_dir, keyframes):
    """[(кадр маніфесту, JPEG bytes)] для наявних файлів; без out_dir — без зображень."""
    if out_dir is None:
        return []
    loaded = []
    for frame in keyframes:
        path = Path(out_dir) / frame["file"]
        if path.is_file():
            loaded.append((frame, path.read_bytes()))
    return loaded


def _image_of(keyframes, rep_index, code):
    """Номер зображення (з 1), де видно цю помилку цього повторення; None — кадру немає."""
    for number, frame in enumerate(keyframes, start=1):
        if frame["rep"] == rep_index and code in frame["codes"]:
            return number
    return None


def _code_of(identifier):
    return identifier.split(":", 1)[1]
