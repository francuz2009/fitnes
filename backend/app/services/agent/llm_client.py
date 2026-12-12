import json
import re
from ollama import chat
from app.core.config import settings

def structured_chat(model: str | None = None, messages: list[dict] = None, response_format: dict | None = None) -> dict:
    target_model = model or settings.main_model

    options = {
        "temperature": 0.1,
        "num_ctx": settings.plan_num_ctx,
        "num_predict": settings.plan_num_predict
    }

    if response_format:
        schema_str = json.dumps(response_format, ensure_ascii=False)
        messages[-1]["content"] += f"\n\nОТВЕТЬ СТРОГО В ФОРМАТЕ JSON, СООТВЕТСТВУЮЩЕМ ЭТОЙ СХЕМЕ, БЕЗ MARKDOWN-ОБЕРТОК:\n{schema_str}"

    try:
        response = chat(model=target_model, messages=messages, options=options)
        content = response["message"]["content"]

        content = re.sub(r'^```json\s*', '', content, flags=re.MULTILINE)
        content = re.sub(r'\s*```$', '', content, flags=re.MULTILINE).strip()

        return json.loads(content)
    except Exception as e:
        raise ValueError(f"Ошибка LLM или парсинга JSON: {e}")