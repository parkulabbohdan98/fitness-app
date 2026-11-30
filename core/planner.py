"""Новий план (крок 4): план наступного тренування за рев'ю критика, відповідями людини й прогресом.

Вхід: результат аналізу, рев'ю критика (core/critic.py: verdicts, mistakes, advice), відповіді
користувача, порівняння з попередньою сесією (core/progress.py) та історія. Вихід — dict:
  {summary, focus: [{title, cue, code}], drills: [{name, dosage, why}],
   load: {weight, sets, reps, note}, filming: [...], source: "llm" | "rules", model}
Відхилені суддею помилки в план не йдуть. Без LLM — план з правил (DRILLS нижче).

Промпти — prompts/plan_system.md і prompts/plan_user.md.
"""
import json
import logging
from pathlib import Path
from string import Template

from pydantic import BaseModel, Field

from core.critic import REJECTED
from core.llm import LLMError, generate_validated

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
SYSTEM_PROMPT = PROMPTS_DIR / "plan_system.md"
USER_PROMPT = PROMPTS_DIR / "plan_user.md"
LLM, RULES = "llm", "rules"
MAX_HISTORY_SESSIONS = 5

# Допоміжні вправи для плану без LLM — за критеріями техніки (kryterii_tekhniky.xlsx)
DRILLS = {
    "shallow_depth": ("Присідання на лаву або бокс", "3 × 8", "відчути потрібну глибину й контроль унизу"),
    "forward_lean": ("Гоблет-присідання з гантеллю біля грудей", "3 × 8", "тримати корпус вертикальніше"),
    "head_position": ("Присідання з поглядом у точку на підлозі за 1–2 м", "2 × 8", "нейтральна шия"),
    "heel_lift": ("Розтяжка литок і вправа «коліно до стіни»", "2 × 30 с на ногу", "рухливість гомілковостопу"),
    "tempo_uneven": ("Присідання в темпі 3–1–1 (3 с вниз)", "3 × 6", "рівний підконтрольний темп"),
    "shallow_bottom": ("Віджимання від лави з повною амплітудою", "3 × 8", "опускатись до 90° у ліктях"),
    "no_lockout": ("Віджимання з паузою вгорі на прямих руках", "3 × 8", "повне випрямлення рук"),
    "hip_sag": ("Планка на прямих руках", "3 × 30 с", "тримати таз на одній лінії з тілом"),
    "hip_pike": ("Планка з контролем таза (дзеркало або відео)", "3 × 30 с", "не задирати таз"),
}
DEFAULT_REPS = 8
MAX_REPS = 12
FILMING_TIP = "Постав камеру збоку на рівні стегна так, щоб усе тіло від голови до стоп було в кадрі."


class Focus(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    cue: str = Field(min_length=1, max_length=80)
    code: str | None = None


class Drill(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    dosage: str = Field(min_length=1, max_length=80)
    why: str = Field(min_length=1, max_length=300)


class Load(BaseModel):
    weight: str = Field(min_length=1, max_length=120)
    sets: int = Field(ge=1, le=10)
    reps: int = Field(ge=1, le=50)
    note: str = Field(min_length=1, max_length=300)


class PlanOut(BaseModel):
    summary: str = Field(min_length=1, max_length=600)
    focus: list[Focus] = Field(min_length=1, max_length=3)
    drills: list[Drill] = Field(max_length=4)
    load: Load
    filming: list[str] = Field(min_length=1, max_length=3)


def kept_mistakes(review):
    """Помилки рев'ю, які суддя не відхилив, з вердиктом і кількістю повторень."""
    verdicts = {}
    for verdict in review.get("verdicts", []):
        code = verdict["error_id"].split(":", 1)[1]
        verdicts.setdefault(code, []).append(verdict["verdict"])
    kept = []
    for mistake in review.get("mistakes", []):
        votes = verdicts.get(mistake["code"], [])
        if votes and all(vote == REJECTED for vote in votes):
            continue
        kept.append({**mistake, "verdict": "confirmed" if "confirmed" in votes else "uncertain",
                     "reps": sum(vote != REJECTED for vote in votes)})
    return kept


def plan_input(result, review, answers=None, progress=None, history=None):
    return {
        "exercise": result["exercise"],
        "rep_count": result["rep_count"],
        "warnings": result.get("warnings", []),
        "mistakes": kept_mistakes(review),
        "advice": review.get("advice", []),
        "answers": list(answers or []),
        "progress": progress,
        "history": list(history or [])[:MAX_HISTORY_SESSIONS],
    }


def check_plan(plan, payload):
    allowed = {mistake["code"] for mistake in payload["mistakes"]}
    unknown = {focus.code for focus in plan.focus if focus.code is not None} - allowed
    if unknown:
        raise ValueError(f"focus.code має бути з mistakes або null; невідомі: {sorted(unknown)}")


def make_plan(result, review, client, answers=None, progress=None, history=None):
    """План наступного тренування: LLM, а без неї (None чи збій) — з правил."""
    payload = plan_input(result, review, answers, progress, history)
    if client is None:
        return rules_plan(result, payload)
    try:
        parsed = generate_validated(
            client,
            SYSTEM_PROMPT.read_text(encoding="utf-8"),
            Template(USER_PROMPT.read_text(encoding="utf-8")).substitute(
                input_json=json.dumps(payload, ensure_ascii=False, indent=1)),
            [],
            PlanOut,
            check=lambda answer: check_plan(answer, payload),
        )
    except LLMError as error:
        logger.warning("LLM-план не вдався (%s) — план з правил", error)
        return rules_plan(result, payload)
    return {**parsed.model_dump(), "source": LLM, "model": client.model}


def rules_plan(result, payload):
    """План без LLM: фокуси з невідхилених помилок, вправи з DRILLS, обережне навантаження."""
    mistakes = payload["mistakes"][:3]
    cues = {rule["code"]: rule.get("cue", "") for rule in result.get("rules", [])}
    focus = [{"title": m["name"], "cue": cues.get(m["code"]) or m["name"], "code": m["code"]} for m in mistakes]
    if not focus:
        focus = [{"title": "Тримати ту саму техніку", "cue": "Рівно й підконтрольно", "code": None}]
    drills = [{"name": name, "dosage": dosage, "why": why}
              for name, dosage, why in (DRILLS[m["code"]] for m in mistakes if m["code"] in DRILLS)]
    pain = any("біль" in str(a.get("answer", "")).lower() or "болить" in str(a.get("answer", "")).lower()
               for a in payload["answers"])
    reps = min(max(result["rep_count"], 1), MAX_REPS) if result["rep_count"] else DEFAULT_REPS
    if pain:
        load = {"weight": "менша вага або без ваги", "sets": 2, "reps": reps,
                "note": "Ти згадав біль — зменш навантаження; якщо біль не минає, порадься з лікарем чи тренером."}
    elif len(mistakes) >= 2:
        load = {"weight": "−10–20% від нинішньої", "sets": 3, "reps": reps,
                "note": "Кілька помилок — легша вага, щоб зосередитись на техніці."}
    else:
        load = {"weight": "та сама вага", "sets": 3, "reps": reps, "note": "Закріпи техніку з тим самим навантаженням."}
    filming = [FILMING_TIP] + (["Попереднє відео було не зовсім вдалим: " + result["warnings"][0]]
                               if result.get("warnings") else [])
    names = ", ".join(f["title"].lower() for f in focus)
    return {
        "summary": f"Наступного разу головне — {names}.",
        "focus": focus,
        "drills": drills,
        "load": load,
        "filming": filming[:3],
        "source": RULES,
        "model": None,
    }
