"""Редактирование карточки упражнения (тренер и администратор)."""
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Exercise, User
from app.schemas.exercises import ExerciseCreate, ExerciseResponse
from app.services.split_templates import muscle_groups_from_exercise

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/exercises", tags=["Exercises"])


def _require_staff(current_user: User) -> None:
    if current_user.role not in ("trainer", "admin"):
        raise HTTPException(status_code=403, detail="Только тренер или админ")


def _apply_catalog_fields(exercise: Exercise, payload: ExerciseCreate) -> None:
    exercise.name = payload.name
    exercise.primary_muscles = payload.primary_muscles
    exercise.equipment = payload.equipment
    exercise.description = payload.description
    exercise.movement_pattern = payload.movement_pattern
    exercise.difficulty_level = payload.difficulty_level
    exercise.contraindications = payload.contraindications
    exercise.is_canonical = payload.is_canonical
    exercise.canonical_exercise_id = payload.canonical_exercise_id

    context = dict(exercise.variant_context or {})
    context.update(payload.variant_context or {})
    context["muscle_groups"] = muscle_groups_from_exercise(
        payload.primary_muscles, context.get("secondary_muscles"), context
    )
    exercise.variant_context = context


@router.get("/{exercise_id}", response_model=ExerciseResponse)
def get_exercise(exercise_id: int, db: Session = Depends(get_db)):
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Упражнение не найдено")
    return exercise


@router.put("/{exercise_id}", response_model=ExerciseResponse)
def update_exercise(
    exercise_id: int,
    payload: ExerciseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_staff(current_user)
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Упражнение не найдено")

    _apply_catalog_fields(exercise, payload)
    db.commit()
    db.refresh(exercise)
    logger.info("exercise updated id=%s by user_id=%s", exercise.id, current_user.id)
    return exercise
