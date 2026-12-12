from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
import uuid
from datetime import datetime

from app.database import get_db, get_db_session
from app.models import User, WeeklyPlan, PlanGenerationLog
from app.auth import get_current_user
from app.services.plan_service import (
    generate_plan_task,
    generation_tasks,
    cleanup_old_tasks,
    TASK_TTL_MINUTES
)
from app.services.weight_updater import on_plan_approved
from app.services.audit_service import finalize_plan_audit

router = APIRouter(prefix="/api/plans", tags=["Plans"])


@router.post("/generate_draft")
def trigger_plan_generation(
    client_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Только тренер может генерировать планы")

    task_id = str(uuid.uuid4())
    background_tasks.add_task(generate_plan_task, client_id, task_id, get_db_session)

    return {
        "task_id": task_id,
        "status": "processing",
        "message": "Генерация запущена."
    }


@router.get("/tasks/{task_id}")
def check_generation_status(task_id: str):
    """
    Проверяет статус выполнения фоновой задачи генерации.
    Автоматически помечает старые задачи как failed (TTL).
    """
    # Периодическая очистка старых задач
    cleanup_old_tasks()

    task = generation_tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена или истек срок ожидания")

    # Дополнительная проверка TTL для конкретной задачи
    created_at_str = task.get("created_at")
    if created_at_str:
        try:
            created_at = datetime.fromisoformat(created_at_str)
            age_minutes = (datetime.utcnow() - created_at).total_seconds() / 60

            if age_minutes > TASK_TTL_MINUTES and task["status"] == "processing":
                # Помечаем как failed
                task["status"] = "failed"
                task["error"] = f"Превышено время ожидания ({TASK_TTL_MINUTES} мин). Попробуйте снова."
        except (ValueError, TypeError):
            pass

    return task


@router.get("/{plan_id}")
def get_plan_details(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")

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
    db: Session = Depends(get_db)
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
    db: Session = Depends(get_db)
):
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")

    if plan.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Вы не являетесь тренером этого клиента")

    plan.status = "approved"
    plan.approved_at = datetime.utcnow()
    db.commit()

    # ЗАМЫКАЕМ FLYWHEEL: обновляем персональные веса
    on_plan_approved(plan_id, db)

    # ВЫЧИСЛЯЕМ DIFF для метрики качества
    diff_stats = finalize_plan_audit(plan_id, db)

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
    db: Session = Depends(get_db)
):
    """Получить аудит-лог генерации плана (для анализа качества)."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    logs = db.query(PlanGenerationLog).filter(
        PlanGenerationLog.plan_id == plan_id
    ).order_by(PlanGenerationLog.created_at.desc()).all()

    if not logs:
        raise HTTPException(status_code=404, detail="Логи не найдены")

    return [
        {
            "id": log.id,
            "model_version": log.model_version,
            "prompt_hash": log.prompt_hash,
            "retrieved_exercise_ids": log.retrieved_exercise_ids,
            "warnings": log.warnings,
            "diff_stats": log.diff_stats,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]