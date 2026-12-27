from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import PublicTrainerResponse

router = APIRouter(prefix="/api", tags=["Public"])


@router.get("/trainers", response_model=list[PublicTrainerResponse])
def get_all_trainers(db: Session = Depends(get_db)):
    """Тренеры для выбора при регистрации клиента.

    Публичный эндпоинт: отдаём только id и имя, без email и профиля.
    """
    return (
        db.query(User.id, User.full_name)
        .filter(User.role == "trainer", User.email_verified.is_(True))
        .order_by(User.full_name)
        .all()
    )
