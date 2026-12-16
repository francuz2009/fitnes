from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from app.database import get_db
from app.models import User
from app.auth import get_current_user
from app.schemas import SingleWorkoutRequest, SingleWorkoutDraft
from app.services.workout_builder_service import generate_single_workout
from app.services.weight_updater import update_weight_for_client
from app.services.performance_service import save_performance

router = APIRouter(prefix="/api/workouts", tags=["Workouts"])


def _authorize_client(client_id: int, current_user: User, db: Session):
    """Тренер/админ может работать только со своими клиентами."""
    client = db.query(User).filter(User.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    if current_user.role == "trainer" and client.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Клиент не привязан к вам")
    if client.role != "client":
        raise HTTPException(status_code=400, detail="Пользователь не является клиентом")
    return client


class PerformanceData(BaseModel):
    exercise_variant_id: int
    weight_kg: Optional[float] = None
    reps_done: Optional[str] = None
    sets_done: Optional[int] = None
    notes: Optional[str] = None


@router.post("/generate_single", response_model=SingleWorkoutDraft)
def generate_single_workout_endpoint(
    request: SingleWorkoutRequest,
    client_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Только тренер может генерировать тренировки")

    _authorize_client(client_id, current_user, db)

    try:
        # generate_single_workout теперь возвращает (draft, metadata)
        draft, metadata = generate_single_workout(client_id, request, db)
        # metadata содержит prompt_hash, prompt_version, retrieved_ids, model, warnings —
        # можно использовать для audit-лога разовых тренировок (если появится таблица).
        # Сейчас просто возвращаем draft.
        return draft
    except LookupError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        # например, "No exercises match focus='legs'"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        # Не светим внутренние ошибки LLM/БД — общий 500.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка генерации: {type(e).__name__}",
        )


@router.post("/sessions/{session_id}/approve")
def approve_session(
    session_id: int,
    client_id: int,
    exercises: list[PerformanceData],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Утверждает разовую тренировку и сохраняет рабочие веса.
    """
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Только тренер может утверждать тренировки")

    _authorize_client(client_id, current_user, db)

    try:
        saved = 0
        for ex in exercises:
            # Вес варианта обновляется в транзакции, коммит — в конце.
            update_weight_for_client(
                ex.exercise_variant_id, client_id, db, increment=1.0
            )

            if ex.weight_kg is not None:
                # commit=False, потому что коммитим один раз в конце
                save_performance(
                    client_id=client_id,
                    exercise_variant_id=ex.exercise_variant_id,
                    data={
                        "weight_kg": ex.weight_kg,
                        "reps_done": ex.reps_done,
                        "sets_done": ex.sets_done,
                        "notes": ex.notes,
                    },
                    db=db,
                    commit=False,
                )
                saved += 1

        db.commit()  # ← фиксируем и веса (update_weight_for_client), и выполнения

        return {
            "message": "Training session approved and weights updated",
            "exercises_count": len(exercises),
            "performances_saved": saved,
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"{type(e).__name__}: {e}",
        )
