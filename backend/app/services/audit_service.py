"""
Сервис аудита: вычисляет diff между черновиком ИИ и финальной версией тренера.
"""
from sqlalchemy.orm import Session
from app.models import WeeklyPlan, PlanGenerationLog
from app.services.plan_diff import compute_plan_diff


def finalize_plan_audit(plan_id: int, db: Session) -> dict | None:
    """
    Вызывается при утверждении плана.
    Вычисляет diff между исходным черновиком ИИ и текущей версией плана.
    Возвращает статистику изменений.
    """
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        return None

    # Находим последний лог генерации для этого плана
    log = db.query(PlanGenerationLog).filter(
        PlanGenerationLog.plan_id == plan_id
    ).order_by(PlanGenerationLog.created_at.desc()).first()

    if not log:
        return None

    # Вычисляем diff между исходным черновиком и текущим состоянием
    diff_stats = compute_plan_diff(log.draft_data, plan.plan_data)

    # Обновляем лог
    log.approved_data = plan.plan_data
    log.diff_stats = diff_stats
    db.commit()

    return diff_stats