"""История выполнения упражнений клиентом."""
import logging
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import ClientPerformanceLog

logger = logging.getLogger(__name__)


def _row_to_dict(log: ClientPerformanceLog) -> dict:
    return {
        "weight_kg": log.weight_kg,
        "reps_done": log.reps_done,
        "sets_done": log.sets_done,
        "notes": log.notes,
        "performed_at": log.performed_at.isoformat() if log.performed_at else None,
    }


def get_last_performance(
    client_id: int, exercise_variant_id: int, db: Session
) -> dict | None:
    log = (
        db.query(ClientPerformanceLog)
        .filter(
            ClientPerformanceLog.client_id == client_id,
            ClientPerformanceLog.exercise_variant_id == exercise_variant_id,
        )
        .order_by(desc(ClientPerformanceLog.performed_at))
        .first()
    )
    return _row_to_dict(log) if log else None


def get_last_performances_batch(
    client_id: int, variant_ids: list[int], db: Session
) -> dict[int, dict]:
    """
    Один SQL-запрос: последнее выполнение для каждого variant_id.
    Возвращает {variant_id: perf_dict}.
    """
    if not variant_ids:
        return {}

    # DISTINCT ON (variant_id) в PostgreSQL: БД отдаёт только последнюю запись
    # на вариант вместо всей истории (раньше в Python тянулись все выполнения).
    logs = (
        db.query(ClientPerformanceLog)
        .filter(
            ClientPerformanceLog.client_id == client_id,
            ClientPerformanceLog.exercise_variant_id.in_(variant_ids),
        )
        .order_by(
            ClientPerformanceLog.exercise_variant_id,
            desc(ClientPerformanceLog.performed_at),
            desc(ClientPerformanceLog.id),
        )
        .distinct(ClientPerformanceLog.exercise_variant_id)
        .all()
    )

    out: dict[int, dict] = {}
    for log in logs:
        if log.exercise_variant_id not in out:  # первая = самая свежая
            out[log.exercise_variant_id] = _row_to_dict(log)
    return out


def save_performance(
    client_id: int,
    exercise_variant_id: int,
    data: dict,
    db: Session,
    commit: bool = True,
):
    """
    Сохраняет факт выполнения. `commit=False` — если вызывается внутри транзакции.
    """
    new_log = ClientPerformanceLog(
        client_id=client_id,
        exercise_variant_id=exercise_variant_id,
        weight_kg=data.get("weight_kg"),
        reps_done=data.get("reps_done"),
        sets_done=data.get("sets_done"),
        notes=data.get("notes"),
    )
    db.add(new_log)
    if commit:
        db.commit()
        db.refresh(new_log)
    else:
        db.flush()
    return new_log


def get_performance_history(
    client_id: int, exercise_variant_id: int, db: Session, limit: int = 5
) -> list[dict]:
    logs = (
        db.query(ClientPerformanceLog)
        .filter(
            ClientPerformanceLog.client_id == client_id,
            ClientPerformanceLog.exercise_variant_id == exercise_variant_id,
        )
        .order_by(desc(ClientPerformanceLog.performed_at))
        .limit(limit)
        .all()
    )
    return [_row_to_dict(log) for log in logs]
