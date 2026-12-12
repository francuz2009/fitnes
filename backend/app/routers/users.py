from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db, get_db_session
from app.models import User
from app.schemas import UserProfileUpdate
from app.auth import get_current_user
from app.services.profile_service import extract_limitations_task

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.put("/profile")
def update_user_profile(
    profile_update: UserProfileUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Обновление профиля пользователя.
    Если передан free_text_notes, запускает асинхронную задачу извлечения ограничений.
    """
    # 1. Мгновенно сохраняем все текстовые поля профиля
    update_data = profile_update.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    # 2. Если есть новый свободный текст, запускаем фоновую задачу
    if profile_update.free_text_notes is not None:
        background_tasks.add_task(
            extract_limitations_task,
            current_user.id,
            profile_update.free_text_notes,
            get_db_session
        )
        print(f"🚀 Запущена фоновая задача извлечения ограничений для пользователя {current_user.id}")

    return {
        "message": "Профиль успешно обновлен. Ограничения извлекаются в фоне.",
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "fitness_level": current_user.fitness_level,
            "free_text_notes": current_user.free_text_notes,
            "extracted_limitations": current_user.extracted_limitations,  # Пока старые, обновятся в фоне
        }
    }


@router.get("/profile")
def get_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить текущий профиль пользователя."""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "age": current_user.age,
        "fitness_level": current_user.fitness_level,
        "weekly_sessions": current_user.weekly_sessions,
        "free_text_notes": current_user.free_text_notes,
        "extracted_limitations": current_user.extracted_limitations,
        "additional_sport": current_user.additional_sport,
        "additional_sport_intensity": current_user.additional_sport_intensity,
        "additional_sport_sessions": current_user.additional_sport_sessions,
        "created_at": current_user.created_at,
    }