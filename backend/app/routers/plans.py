from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, status
from sqlalchemy.orm import Session
import uuid
from datetime import datetime, timezone

from app.database import get_db, get_db_session
from app.models import User, WeeklyPlan, PlanGenerationLog
from app.auth import get_current_user
from app.services.plan_service import (
    generate_plan_task,
    generation_tasks,
    cleanup_old_tasks,
    TASK_TTL_MINUTES,
)
from app.services.weight_updater import on_plan_approved
from app.services.audit_service import finalize_plan_audit

router = APIRouter(prefix="/api/plans", tags=["Plans"])


@router.post("/generate_draft")
def trigger_plan_generation(
    client_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Только тренер может генерировать планы")

    # Проверяем, что клиент существует и принадлежит тренеру
    client = db.query(User).filter(User.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    if current_user.role == "trainer" and client.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Клиент не привязан к вам")

    task_id = str(uuid.uuid4())
    background_tasks.add_task(generate_plan_task, client_id, task_id, get_db_session)

    return {
        "task_id": task_id,
        "status": "processing",
        "message": "Генерация запущена.",
    }


@router.get("/tasks/{task_id}")
def check_generation_status(task_id: str):
    """Проверяет статус фоновой задачи. Помечает старые задачи как failed (TTL)."""
    cleanup_old_tasks()

    task = generation_tasks.get(task_id)
    if not task:
        raise HTTPException(
            status_code=404,
            detail="Задача не найдена или истек срок ожидания",
        )

    created_at_str = task.get("created_at")
    if created_at_str:
        try:
            created_at = datetime.fromisoformat(created_at_str)
            # created_at — aware (пишется как datetime.now(timezone.utc).isoformat())
            age_minutes = (
                datetime.now(timezone.utc) - created_at
            ).total_seconds() / 60

            if age_minutes > TASK_TTL_MINUTES and task.get("status") == "processing":
                task["status"] = "failed"
                task["error"] = (
                    f"Превышено время ожидания ({TASK_TTL_MINUTES} мин). Попробуйте снова."
                )
        except (ValueError, TypeError):
            # Если формат created_at битый — не ломаем ответ, просто отдаём как есть
            pass

    return task


@router.get("/{plan_id}")
def get_plan_details(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")

    if current_user.role == "client":
        if plan.client_id != current_user.id:
            raise HTTPException(status_code=403, detail="Не ваш план")
        if plan.status != "approved":

            raise HTTPException(status_code=404, detail="План ещё не утверждён")

    return {
        "id": plan.id,
        "client_id": plan.client_id,
        "trainer_id": plan.trainer_id,
        "week_start_date": plan.week_start_date,
        "status": plan.status,
        "ai_model_version": plan.ai_model_version,
        "plan_data": plan.plan_data,
        "created_at": plan.created_at,
        "approved_at": plan.approved_at,
    }

@router.put("/{plan_id}")
def update_plan(
    plan_id: int,
    plan_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")

    if plan.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Вы не являетесь тренером этого клиента")

    plan.plan_data = plan_data
    plan.status = "edited"

    db.commit()
    db.refresh(plan)

    return {"message": "План успешно обновлен", "status": plan.status}


@router.post("/{plan_id}/approve")
def approve_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")

    if plan.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Вы не являетесь тренером этого клиента")

    plan.status = "approved"
    plan.approved_at = datetime.now(timezone.utc)  # ← aware, как approved_data
    db.commit()

    # ЗАМЫКАЕМ FLYWHEEL: инкремент client:<id> весов
    try:
        on_plan_approved(plan_id, db)
    except Exception as e:
        # Flywheel не должен блокировать approve — логируем и продолжаем
        # (тренер уже утвердил план, откатывать бессмысленно).
        import logging
        logging.getLogger(__name__).exception(
            "approve_plan: on_plan_approved failed plan_id=%s", plan_id
        )

    # DIFF для метрики качества
    diff_stats = None
    try:
        diff_stats = finalize_plan_audit(plan_id, db)
    except Exception as e:
        import logging
        logging.getLogger(__name__).exception(
            "approve_plan: finalize_plan_audit failed plan_id=%s", plan_id
        )

    return {
        "message": "План успешно утвержден. Персональные веса обновлены.",
        "plan_id": plan.id,
        "status": plan.status,
        "diff_stats": diff_stats,
    }


@router.get("/{plan_id}/audit-log")
def get_plan_audit_log(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Аудит-лог генерации плана (для анализа качества)."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    logs = (
        db.query(PlanGenerationLog)
        .filter(PlanGenerationLog.plan_id == plan_id)
        .order_by(PlanGenerationLog.created_at.desc())
        .all()
    )
    if not logs:
        raise HTTPException(status_code=404, detail="Логи не найдены")

    return [
        {
            "id": log.id,
            "model_version": log.model_version,
            "prompt_version": log.prompt_version,       # ← NEW (по ТЗ, раздел 4)
            "prompt_hash": log.prompt_hash,
            "retrieved_exercise_ids": log.retrieved_exercise_ids,
            "warnings": log.warnings,
            "diff_stats": log.diff_stats,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]