import logging
from pydantic import BaseModel, Field

from app.services.agent.llm_client import (
    structured_chat,
    EXTRACTION_OPTIONS,
)
from app.services.agent.prompts import build_extraction_prompt
from app.core.config import settings

logger = logging.getLogger(__name__)


class LimitationsOutput(BaseModel):
    """Обёртка для structured output: constrained decoding требует объект, не массив."""
    limitations: list[str] = Field(default_factory=list)


def extract_limitations_from_text(notes: str) -> list[str]:
    if not notes or not notes.strip():
        return []

    prompt = build_extraction_prompt(notes)

    try:
        result: LimitationsOutput = structured_chat(
            prompt=prompt,
            model_cls=LimitationsOutput,
            model=settings.fast_model,
            options=EXTRACTION_OPTIONS,
            max_attempts=2,
        )
        return [s.strip() for s in result.limitations if s and s.strip()]
    except Exception as e:
        logger.warning("Ошибка LLM при извлечении ограничений: %s", e)
        return []