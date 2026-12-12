# app/routers/plans.py
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
import uuid
from datetime import datetime

from app.database import get_db, get_db_session
from app.models import User, WeeklyPlan
from app.auth import get_current_user
from app.services.plan_service import generate_plan_task, generation_tasks
from app.services.weight_updater import on_plan_approved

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
    task = generation_tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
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

    return {
        "message": "План успешно утвержден. Персональные веса обновлены.",
        "plan_id": plan.id,
        "status": plan.status,
    }