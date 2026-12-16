"""
Маршруты для управления библиотекой упражнений.
Позволяет получать список упражнений и создавать новые (каноны или варианты).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Exercise
from app.schemas import ExerciseCreate, ExerciseResponse
from app.auth import get_current_user

router = APIRouter(prefix="/api/exercises", tags=["Exercises"])


@router.get("", response_model=list[ExerciseResponse])
def get_exercises(
    q: str | None = Query(default=None, max_length=100),
    limit: int | None = Query(default=None, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """
    Упражнения из БД.

    Без параметров возвращает весь каталог (обратная совместимость).
    q/limit/offset позволяют UI запрашивать только нужную страницу вместо
    рендера 900+ карточек и передачи ~1 МБ JSON на каждый вход в дашборд.
    """
    query = db.query(Exercise)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        query = query.filter(or_(
            Exercise.name.ilike(pattern),
            Exercise.movement_pattern.ilike(pattern),
        ))
    # order_by ДО limit/offset: SQLAlchemy запрещает добавлять сортировку
    # к запросу, у которого уже выставлены LIMIT/OFFSET.
    query = query.order_by(Exercise.id)
    if offset:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)
    return query.all()


@router.post("", response_model=ExerciseResponse)
def create_exercise(
    exercise: ExerciseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Добавить новое упражнение или вариант (только тренер/админ)."""
    if current_user.role not in ("trainer", "admin"):
        raise HTTPException(status_code=403, detail="Только тренер или админ")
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
