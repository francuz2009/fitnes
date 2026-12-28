import logging

from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db, get_db_session
from app.models import User
from app.schemas import UserProfileUpdate
from app.auth import get_current_user
from app.services.profile_service import extract_limitations_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.put("/profile")
def update_user_profile(
    profile_update: UserProfileUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Обновление профиля пользователя.

    Если передан free_text_notes, запускает фоновую задачу извлечения ограничений.
    Если additional_sport установлен в None — автоматически очищает зависимые поля
    (intensity/sessions), чтобы не остались «висячие» значения от прошлой конфигурации.
    """
    # 1. Сохраняем все переданные поля
    update_data = profile_update.model_dump(exclude_unset=True)
    previous_notes = current_user.free_text_notes

    for field, value in update_data.items():
        setattr(current_user, field, value)

    # 2. Если клиент явно убрал вид спорта — чистим зависимые поля.
    #    Без этого rule engine правило 4 (перетренированность) может
    #    некорректно сработать на устаревших intensity/sessions.
    if "additional_sport" in update_data and update_data["additional_sport"] is None:
        current_user.additional_sport_intensity = None
        current_user.additional_sport_sessions = None
    if previous_notes and "free_text_notes" in update_data and not update_data["free_text_notes"]:
        current_user.extracted_limitations = []

    db.commit()
    db.refresh(current_user)

    # 3. Если есть новый свободный текст — запускаем извлечение ограничений в фоне
    # LLM-извлечение запускаем только при реальном изменении текста:
    # повторное сохранение профиля не должно порождать лишний вызов модели.
    notes_changed = (
        profile_update.free_text_notes is not None
        and profile_update.free_text_notes != previous_notes
    )
    if notes_changed:
        background_tasks.add_task(
            extract_limitations_task,
            current_user.id,
            profile_update.free_text_notes,
            get_db_session,
        )
        logger.info(
            "update_user_profile: queued limitations extraction user_id=%s",
            current_user.id,
        )

    return {
        "message": "Профиль успешно обновлен. Ограничения извлекаются в фоне.",
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "age": current_user.age,
            "sex": current_user.sex,
            "training_goal": current_user.training_goal,
            "fitness_level": current_user.fitness_level,
            "weekly_sessions": current_user.weekly_sessions,
            "free_text_notes": current_user.free_text_notes,
            "extracted_limitations": current_user.extracted_limitations,  # обновятся в фоне
            "additional_sport": current_user.additional_sport,
            "additional_sport_intensity": current_user.additional_sport_intensity,
            "additional_sport_sessions": current_user.additional_sport_sessions,
        },
    }


@router.get("/profile")
def get_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Получить текущий профиль пользователя."""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "age": current_user.age,
        "sex": current_user.sex,
        "training_goal": current_user.training_goal,
        "fitness_level": current_user.fitness_level,
        "weekly_sessions": current_user.weekly_sessions,
        "free_text_notes": current_user.free_text_notes,
        "extracted_limitations": current_user.extracted_limitations,
        "additional_sport": current_user.additional_sport,
        "additional_sport_intensity": current_user.additional_sport_intensity,
        "additional_sport_sessions": current_user.additional_sport_sessions,
        "created_at": current_user.created_at,
    }
