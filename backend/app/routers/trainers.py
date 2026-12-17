from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models import User, WeeklyPlan
from app.schemas import ClientResponse
from app.auth import get_current_user
from app.routers.plans import approve_plan as approve_plan_impl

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

    client_query = db.query(User).filter(User.id == client_id)
    if current_user.role == "trainer":
        client_query = client_query.filter(User.trainer_id == current_user.id)
    client = client_query.first()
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
            "mesocycle_id": p.mesocycle_id,
            "mesocycle_week": p.mesocycle_week,
            "phase": p.phase,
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
    # Единая реализация с /api/plans/{id}/approve: guard от повторного approve,
    # версия плана, flywheel весов, обогащение каталога и аудит diff.
    result = approve_plan_impl(plan_id, current_user, db)
    return {
        "message": "План успешно утвержден",
        "plan_id": result["plan_id"],
        "status": result["status"],
    }
