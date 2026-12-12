from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.schemas import UserProfileUpdate
from app.auth import get_current_user
from app.services.agent.parse_notes import extract_limitations_from_text

router = APIRouter(prefix="/api/users", tags=["Users"])

@router.put("/profile")
def update_user_profile(
    profile_update: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if profile_update.free_text_notes is not None:
        limitations = extract_limitations_from_text(profile_update.free_text_notes)
        current_user.extracted_limitations = limitations
        print(f"✅ LLM извлекла ограничения: {limitations}")

    update_data = profile_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    return {
        "message": "Профиль успешно обновлен",
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "fitness_level": current_user.fitness_level,
            "free_text_notes": current_user.free_text_notes,
            "extracted_limitations": current_user.extracted_limitations,
        }
    }