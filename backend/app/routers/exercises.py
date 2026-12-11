"""
Маршруты для управления библиотекой упражнений.
Позволяет получать список упражнений и создавать новые (каноны или варианты).
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Exercise
from app.schemas import ExerciseCreate, ExerciseResponse
from app.auth import get_current_user

router = APIRouter(prefix="/api/exercises", tags=["Exercises"])


@router.get("", response_model=list[ExerciseResponse])
def get_exercises(db: Session = Depends(get_db)):
    """Получить все упражнения из БД"""
    return db.query(Exercise).all()


@router.post("", response_model=ExerciseResponse)
def create_exercise(
    exercise: ExerciseCreate,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Добавить новое упражнение или вариант (только для авторизованных)"""
    db_exercise = Exercise(
        name=exercise.name,
        primary_muscles=exercise.primary_muscles,
        equipment=exercise.equipment,
        description=exercise.description,
        movement_pattern=exercise.movement_pattern,
        difficulty_level=exercise.difficulty_level,
        contraindications=exercise.contraindications,
        variant_context=exercise.variant_context,
        is_canonical=exercise.is_canonical,
        canonical_exercise_id=exercise.canonical_exercise_id
    )
    db.add(db_exercise)
    db.commit()
    db.refresh(db_exercise)
    return db_exercise
