from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models import User, WeeklyPlan
from app.schemas import ClientResponse
from app.auth import get_current_user
from app.services.weight_updater import on_plan_approved

router = APIRouter(prefix="/api/trainer", tags=["Trainer"])


@router.get("/clients", response_model=list[ClientResponse])
def get_my_clients(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    return db.query(User).filter(
        User.trainer_id == current_user.id,
        User.role == "client"
    ).all()


@router.get("/clients/{client_id}/plans")
def get_client_plans(
    client_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    client = db.query(User).filter(
        User.id == client_id,
        User.trainer_id == current_user.id
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден или не принадлежит вам")

    plans = db.query(WeeklyPlan).filter(
        WeeklyPlan.client_id == client_id
    ).order_by(WeeklyPlan.week_start_date.desc()).all()

    return [
        {
            "id": p.id,
            "week_start_date": p.week_start_date.isoformat() if p.week_start_date else None,
            "status": p.status,
            "ai_model_version": p.ai_model_version,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "approved_at": p.approved_at.isoformat() if p.approved_at else None,
        }
        for p in plans
    ]


@router.post("/plans/{plan_id}/approve")
def approve_plan_legacy(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Альтернативный эндпоинт утверждения (для совместимости).
    Также запускает flywheel обновления весов.
    """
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

    on_plan_approved(plan_id, db)

    return {
        "message": "План успешно утвержден",
        "plan_id": plan.id,
        "status": plan.status,
    }