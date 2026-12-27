from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional
import uuid as _uuid
from datetime import datetime, timezone

from app.database import get_db
from app.models import User, WeeklyPlan, ClientPerformanceLog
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
        draft, metadata = generate_single_workout(client_id, request, db)
        return draft
    except LookupError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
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
    """Утверждает разовую тренировку и сохраняет рабочие веса."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Только тренер может утверждать тренировки")

    _authorize_client(client_id, current_user, db)

    try:
        saved = 0
        for ex in exercises:
            update_weight_for_client(
                ex.exercise_variant_id, client_id, db, increment=1.0
            )
            if ex.weight_kg is not None:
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

        db.commit()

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


# ─── Клиентский журнал тренировок ─────────────────────────────────────────────

class WorkoutLogEntry(BaseModel):
    exercise_variant_id: int
    sets_done: int | None = Field(default=None, ge=0, le=30)
    reps_done: str | None = Field(default=None, max_length=100)
    weight_kg: float | None = Field(default=None, ge=0, le=500)
    notes: str | None = Field(default=None, max_length=500)


class WorkoutLogRequest(BaseModel):
    plan_id: int
    day_index: int = Field(ge=0)
    entries: list[WorkoutLogEntry] = Field(min_length=1)


@router.post("/log")
def log_client_workout(
    payload: WorkoutLogRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Клиент логирует выполненную тренировку (день из утверждённого плана).

    Побочные эффекты:
      1) client_performance_logs — по строке на упражнение, общий session_id
      2) weekly_plans.plan_data.completed_days[day_index] — отметка о завершении
         (читается фронтом для отображения статуса «Выполнено»)
    """
    if current_user.role != "client":
        raise HTTPException(status_code=403, detail="Только клиент может логировать тренировку")

    plan = (
        db.query(WeeklyPlan)
        .filter(WeeklyPlan.id == payload.plan_id)
        .with_for_update()
        .first()
    )
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")
    if plan.client_id != current_user.id:
        raise HTTPException(status_code=403, detail="Не ваш план")
    if plan.status != "approved":
        raise HTTPException(status_code=400, detail="План ещё не утверждён")

    days = (plan.plan_data or {}).get("days", [])
    if payload.day_index >= len(days):
        raise HTTPException(status_code=400, detail="day_index вне диапазона")
    day = days[payload.day_index]

    completed = (plan.plan_data or {}).get("completed_days") or {}
    previous = completed.get(str(payload.day_index))
    if previous:
        return {
            "session_id": previous["session_id"],
            "saved": previous["exercise_count"],
            "plan_id": plan.id,
            "day_index": payload.day_index,
            "message": "Тренировка уже записана",
            "completed_days": completed,
        }

    day_variant_ids = {ex["exercise_variant_id"] for ex in day.get("exercises", [])}
    invalid = [
        e.exercise_variant_id for e in payload.entries
        if e.exercise_variant_id not in day_variant_ids
    ]
    if invalid:
        raise HTTPException(
            status_code=400,
            detail=f"Упражнения {invalid} отсутствуют в дне {payload.day_index}",
        )

    session_id = str(_uuid.uuid4())
    now = datetime.now(timezone.utc)
    saved = 0

    for entry in payload.entries:
        db.add(ClientPerformanceLog(
            client_id=current_user.id,
            exercise_variant_id=entry.exercise_variant_id,
            weight_kg=entry.weight_kg,
            reps_done=entry.reps_done,
            sets_done=entry.sets_done,
            notes=entry.notes,
            session_id=session_id,
            performed_at=now,
        ))
        saved += 1

    # ОТМЕТКА О ЗАВЕРШЕНИИ ДНЯ в plan_data.completed_days.
    # Пересобираем dict целиком — SQLAlchemy не отслеживает мутацию JSONB
    # in-place. Перезапись plan.plan_data гарантирует commit в БД.
    plan_data = dict(plan.plan_data or {})
    completed = dict(plan_data.get("completed_days") or {})
    completed[str(payload.day_index)] = {
        "session_id": session_id,
        "performed_at": now.isoformat(),
        "exercise_count": saved,
        "day_of_week": day.get("day_of_week"),
        "focus": day.get("focus"),
    }
    plan_data["completed_days"] = completed
    plan.plan_data = plan_data

    db.commit()

    return {
        "session_id": session_id,
        "saved": saved,
        "plan_id": plan.id,
        "day_index": payload.day_index,
        "message": f"Тренировка записана: {saved} упражнений",
        "completed_days": completed,
    }


@router.get("/sessions")
def list_my_sessions(
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """История сессий клиента (сгруппировано по session_id)."""
    if current_user.role != "client":
        raise HTTPException(status_code=403, detail="Только для клиента")

    rows = (
        db.query(ClientPerformanceLog)
        .filter(
            ClientPerformanceLog.client_id == current_user.id,
            ClientPerformanceLog.session_id.isnot(None),
        )
        .order_by(ClientPerformanceLog.performed_at.desc())
        .limit(limit * 10)
        .all()
    )

    sessions: dict[str, dict] = {}
    for r in rows:
        sid = r.session_id
        if sid not in sessions:
            sessions[sid] = {
                "session_id": sid,
                "performed_at": r.performed_at.isoformat() if r.performed_at else None,
                "exercise_count": 0,
            }
        sessions[sid]["exercise_count"] += 1

    return sorted(sessions.values(), key=lambda s: s["performed_at"] or "", reverse=True)[:limit]
