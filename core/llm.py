"""LLM за одним інтерфейсом: провайдер, модель і ключ — з налаштувань (.env), не з коду.

LLMClient.complete_json(system, text, images, schema) → текст JSON. generate_validated перевіряє
відповідь Pydantic-моделлю (і додатковою перевіркою check) і, якщо вона невалідна, повторює запит,
дописавши моделі, що саме не так. Новий провайдер = новий клас + рядок у PROVIDERS.
"""
import base64
import copy
import logging
from abc import ABC, abstractmethod

from pydantic import ValidationError

logger = logging.getLogger(__name__)

# Скільки разів просити модель, якщо відповідь не проходить схему чи перевірку
MAX_ATTEMPTS = 3
REQUEST_TIMEOUT_S = 90
# Скільки тексту помилки валідації показати моделі при повторі
MAX_ERROR_CHARS = 800
RETRY_NOTE = (
    "\n\nПопередня відповідь не пройшла перевірку: {error}\n"
    "Виправ це й поверни лише JSON за схемою."
)


class LLMError(Exception):
    """LLM не дала валідної відповіді (мережа, ліміт, схема) — викликач переходить на запасний варіант."""


class LLMClient(ABC):
    provider = "base"

    def __init__(self, model):
        self.model = model

    @abstractmethod
    def complete_json(self, system, text, images, schema):
        """Один запит: системний промпт, текст, JPEG-кадри (bytes) і JSON-схема → текст відповіді."""


class GeminiClient(LLMClient):
    """Google Gemini через google-genai (Interactions API), зі структурованою відповіддю за схемою."""

    provider = "gemini"

    def __init__(self, model, api_key, timeout_s=REQUEST_TIMEOUT_S):
        super().__init__(model)
        from google import genai  # SDK потрібен лише цьому провайдеру

        self._client = genai.Client(api_key=api_key)
        self._timeout_s = timeout_s

    def complete_json(self, system, text, images, schema):
        parts = [{"type": "text", "text": text}]
        parts += [
            {"type": "image", "data": base64.b64encode(image).decode("ascii"), "mime_type": "image/jpeg"}
            for image in images
        ]
        interaction = self._client.interactions.create(
            model=self.model,
            system_instruction=system,
            input=parts,
            response_format={"type": "text", "mime_type": "application/json", "schema": schema},
            timeout=self._timeout_s,
        )
        if not interaction.output_text:
            raise LLMError("Порожня відповідь моделі")
        return interaction.output_text


PROVIDERS = {GeminiClient.provider: GeminiClient}
DEFAULT_MODELS = {GeminiClient.provider: "gemini-3.5-flash-lite"}
NO_LLM = ("", "none")


def make_llm_client(provider, model=None, api_key=None):
    """Клієнт з налаштувань; None, якщо LLM вимкнено (provider none/порожній) або ключа немає."""
    provider = (provider or "").strip().lower()
    if provider in NO_LLM or not api_key:
        return None
    if provider not in PROVIDERS:
        raise ValueError(f"Невідомий LLM_PROVIDER «{provider}». Можливі: {', '.join(PROVIDERS)}, none.")
    return PROVIDERS[provider](model or DEFAULT_MODELS[provider], api_key)


def generate_validated(client, system, text, images, model_cls, check=None, attempts=MAX_ATTEMPTS):
    """Відповідь моделі як model_cls; check(obj) кидає ValueError, якщо зміст не підходить.

    LLMError, якщо за attempts спроб валідної відповіді немає або провайдер недоступний.
    """
    schema = inline_refs(model_cls.model_json_schema())
    prompt = text
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            raw = client.complete_json(system, prompt, images, schema)
        except LLMError:
            raise
        except Exception as error:  # межа зовнішнього сервісу: мережа, ліміти, ключ
            raise LLMError(f"{type(error).__name__}: {error}") from error
        try:
            parsed = model_cls.model_validate_json(raw)
            if check is not None:
                check(parsed)
            return parsed
        except (ValidationError, ValueError) as error:
            last_error = str(error)[:MAX_ERROR_CHARS]
            logger.warning("Невалідна відповідь LLM (спроба %d/%d): %s", attempt, attempts, last_error)
            prompt = text + RETRY_NOTE.format(error=last_error)
    raise LLMError(f"Модель не дала валідної відповіді за {attempts} спроби: {last_error}")


def inline_refs(schema):
    """JSON-схема Pydantic без $defs/$ref: вкладені моделі підставлені на місце (не всі провайдери знають $ref)."""
    defs = schema.get("$defs", {})

    def resolve(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(copy.deepcopy(defs[node["$ref"].split("/")[-1]]))
            return {key: resolve(value) for key, value in node.items() if key != "$defs"}
        if isinstance(node, list):
            return [resolve(item) for item in node]
        return node

    return resolve(schema)
