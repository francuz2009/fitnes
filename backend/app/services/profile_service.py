# app/services/profile_service.py
"""Фоновая обработка профиля: извлечение ограничений из свободного текста."""
import logging

from sqlalchemy.orm import Session

from app.models import User
from app.services.agent.parse_notes import extract_limitations_from_text

logger = logging.getLogger(__name__)


def extract_limitations_task(user_id: int, notes: str, db_session_factory) -> None:
    """
    Извлекает ограничения через LLM и сохраняет в User.extracted_limitations.
    При ошибке LLM — БРОСАЕТ наверх, чтобы вызвавший мог записать extraction_failed
    (например, в лог профиля или в PlanGenerationLog.warnings).
    """
    db = db_session_factory()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            logger.warning("extract_limitations: user_id=%s not found", user_id)
            return

        limitations = extract_limitations_from_text(notes)

        user.extracted_limitations = limitations
        db.commit()

        logger.info(
            "extract_limitations: user_id=%s count=%d limitations=%s",
            user_id, len(limitations), limitations,
        )
    except Exception:
        logger.exception("extract_limitations: failed user_id=%s", user_id)
        db.rollback()
        # signal наверх — вызывающий код решает, блокировать генерацию или нет
        raise
    finally:
        db.close()