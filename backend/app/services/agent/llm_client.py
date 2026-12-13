"""
Единая точка вызова локальной LLM через Ollama.

Ключевые решения:
- Structured output через format=<JSON Schema> (constrained decoding).
  НЕ вклеиваем схему в промпт — иначе модель не ограничена, и валидность не гарантирована.
- Retry с обратной связью по тексту ValidationError (до 2 попыток).
- Сетевые ретраи через tenacity (отдельно от валидационных).
- Промпт НЕ мутируется (фикс messages[-1]["content"] += ...).
- Разные options для extraction (короткий ответ) и plan (длинный).
"""
import logging
from typing import Type, TypeVar

from ollama import chat
from pydantic import BaseModel, ValidationError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Extraction: короткий ответ, минимум токенов
EXTRACTION_OPTIONS = {
    "temperature": 0.1,
    "num_ctx": 2048,
    "num_predict": 256,
}

# Plan: длинный ответ, чуть выше temperature для разнообразия планов
PLAN_OPTIONS = {
    "temperature": 0.3,
    "num_ctx": settings.plan_num_ctx,       # 4096
    "num_predict": settings.plan_num_predict,  # 1500
}


def _flatten_schema(schema: dict) -> dict:
    """
    Инлайнит $ref/$defs — некоторые версии Ollama не поддерживают их
    в format=<JSON Schema> и молча возвращают невалидный JSON.
    Для наших схем циклов нет, поэтому безопасно.
    """
    defs = schema.get("$defs", {})

    def _resolve(node):
        if isinstance(node, dict):
            if "$ref" in node:
                ref_name = node["$ref"].split("/")[-1]
                resolved = _resolve(dict(defs.get(ref_name, {})))
                # Сохраняем siblings (например, description)
                for k, v in node.items():
                    if k != "$ref":
                        resolved[k] = v
                return resolved
            return {k: _resolve(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [_resolve(item) for item in node]
        return node

    return _resolve(schema)


@retry(
    retry=retry_if_exception_type((ConnectionError, TimeoutError, OSError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    reraise=True,
)
def _ollama_call(model: str, prompt: str, schema: dict | None, options: dict) -> str:
    """
    Один вызов Ollama. Сетевые ошибки ретраятся tenacity.
    ValidationError НЕ ретраится здесь — обрабатывается в structured_chat.
    """
    kwargs = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],  # новый список, не мутация
        "options": options,
    }
    if schema is not None:
        kwargs["format"] = schema
    response = chat(**kwargs)
    return response["message"]["content"]


def structured_chat(
    prompt: str,
    model_cls: Type[T],
    model: str | None = None,
    options: dict | None = None,
    max_attempts: int = 2,
) -> T:
    """
    Вызов LLM с constrained decoding по JSON Schema класса model_cls.
    Возвращает валидированный Pydantic-объект.

    ВНИМАНИЕ: это НЕ тот structured_chat, что был раньше.
    Старая версия принимала (model, messages, response_format) и возвращала dict.
    Новая — принимает (prompt, model_cls, ...) и возвращает model_cls instance.
    Все call-sites нужно обновить (см. plan_service.py ниже).
    """
    target_model = model or settings.main_model
    opts = options or PLAN_OPTIONS
    schema = _flatten_schema(model_cls.model_json_schema())

    last_error: str | None = None
    current_prompt = prompt

    for attempt in range(max_attempts):
        try:
            content = _ollama_call(
                model=target_model,
                prompt=current_prompt,
                schema=schema,
                options=opts,
            )
            return model_cls.model_validate_json(content)

        except ValidationError as e:
            last_error = str(e)
            logger.warning(
                "LLM вернула невалидный %s (attempt %d/%d): %s",
                model_cls.__name__, attempt + 1, max_attempts, last_error,
            )
            current_prompt = (
                f"{prompt}\n\n"
                f"ПРЕДЫДУЩИЙ ОТВЕТ БЫЛ НЕВАЛИДЕН:\n{last_error}\n"
                f"Исправь ТОЛЬКО это, остальные поля не меняй."
            )

    raise RuntimeError(
        f"LLM не вернула валидный {model_cls.__name__} "
        f"за {max_attempts} попыток: {last_error}"
    )