from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import User
from app.schemas.media import (
    ExerciseMediaCreate,
    ExerciseMediaResponse,
    ExerciseMediaUpdate,
)
from app.services import media_service

router = APIRouter(
    prefix="/api/exercises/{exercise_id}/media",
    tags=["Exercise Media"],
)


def _errors_to_http(e: Exception) -> HTTPException:
    if isinstance(e, LookupError):
        return HTTPException(status_code=404, detail=str(e))
    if isinstance(e, PermissionError):
        return HTTPException(status_code=403, detail=str(e))
    if isinstance(e, ValueError):
        return HTTPException(status_code=400, detail=str(e))
    return HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")


def _require_staff(current_user: User) -> None:
    if current_user.role not in ("trainer", "admin"):
        raise HTTPException(status_code=403, detail="Только тренер или админ")


@router.get("", response_model=list[ExerciseMediaResponse])
def list_media(
    exercise_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Список медиа упражнения. Доступно всем авторизованным."""
    try:
        return media_service.list_media(exercise_id, db)
    except Exception as e:
        raise _errors_to_http(e)


@router.post(
    "",
    response_model=ExerciseMediaResponse,
    status_code=201,
)
def create_media(
    exercise_id: int,
    data: ExerciseMediaCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Добавить медиа к упражнению (trainer/admin)."""
    _require_staff(current_user)
    try:
        return media_service.create_media(exercise_id, data, db)
    except Exception as e:
        raise _errors_to_http(e)


@router.put("/{media_id}", response_model=ExerciseMediaResponse)
def update_media(
    exercise_id: int,
    media_id: int,
    data: ExerciseMediaUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Актуализировать медиа (без версионирования — url перезаписывается)."""
    _require_staff(current_user)
    try:
        return media_service.update_media(exercise_id, media_id, data, db)
    except Exception as e:
        raise _errors_to_http(e)


@router.delete("/{media_id}")
def delete_media(
    exercise_id: int,
    media_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Удалить медиа."""
    _require_staff(current_user)
    try:
        return media_service.delete_media(exercise_id, media_id, db)
    except Exception as e:
        raise _errors_to_http(e)


@router.post("/{media_id}/primary", response_model=ExerciseMediaResponse)
def set_primary(
    exercise_id: int,
    media_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Установить медиа как основное (сбрасывает primary у остальных)."""
    _require_staff(current_user)
    try:
        return media_service.set_primary(exercise_id, media_id, db)
    except Exception as e:
        raise _errors_to_http(e)