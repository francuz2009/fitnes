from app.services.agent.llm_client import structured_chat
from app.services.agent.prompts import LIMITATIONS_EXTRACTION_PROMPT
from app.core.config import settings

def extract_limitations_from_text(notes: str) -> list[str]:
    if not notes or not notes.strip():
        return []

    prompt = LIMITATIONS_EXTRACTION_PROMPT.format(text=notes)

    try:
        result = structured_chat(
            model=settings.fast_model,
            messages=[{"role": "user", "content": prompt}],
        )

        if isinstance(result, list):
            return [str(item).strip() for item in result if item]
        return []
    except Exception as e:
        print(f"[WARN] Ошибка LLM при извлечении ограничений: {e}")
        return []