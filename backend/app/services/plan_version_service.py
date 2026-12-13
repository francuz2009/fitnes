"""
Принципы:
  - Версия создаётся при ЛЮБОМ изменении plan_data:
      generated (при создании плана), edited (при PUT),
      approved (при approve), reverted (при откате).
  - Ни одна версия не удаляется и не перезаписывается.
  - Откат = восстановление plan_data из старой версии + создание НОВОЙ версии
    (change_source='reverted'), а не удаление последующих.
  - Если plan_data не изменился — новая версия не создаётся (кроме revert).
"""
import logging

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import PlanVersion, User, WeeklyPlan

logger = logging.getLogger(__name__)


def _next_version_number(plan_id: int, db: Session) -> int:
    max_n = (
        db.query(func.max(PlanVersion.version_number))
        .filter(PlanVersion.plan_id == plan_id)
        .scalar()
    )
    return (max_n or 0) + 1


def _last_version(plan_id: int, db: Session) -> PlanVersion | None:
    return (
        db.query(PlanVersion)
        .filter(PlanVersion.plan_id == plan_id)
        .order_by(PlanVersion.version_number.desc())
        .first()
    )


def snapshot(
    plan: WeeklyPlan,
    changed_by_user_id: int | None,
    change_source: str,
    db: Session,
    reason: str | None = None,
    skip_if_unchanged: bool = True,
) -> PlanVersion | None:
    """
    Создаёт новую версию плана. Не коммитит — caller отвечает за commit.

    skip_if_unchanged=True — если plan_data идентичен последней версии и
    change_source тоже совпадает, вернуть существующую без создания новой.
    Для revert всегда передавайте False.
    """
    if skip_if_unchanged:
        last = _last_version(plan.id, db)
        if last and last.plan_data == plan.plan_data and last.change_source == change_source:
            logger.debug(
                "snapshot: skip unchanged plan_id=%s version=%s",
                plan.id, last.version_number,
            )
            return last

    version = PlanVersion(
        plan_id=plan.id,
        version_number=_next_version_number(plan.id, db),
        status_snapshot=plan.status,
        plan_data=plan.plan_data,
        change_source=change_source,
        changed_by_user_id=changed_by_user_id,
        reason=reason,
    )
    db.add(version)
    db.flush()

    logger.info(
        "snapshot: plan_id=%s version=%s source=%s status=%s",
        plan.id, version.version_number, change_source, plan.status,
    )
    return version


def list_versions(plan_id: int, db: Session) -> list[dict]:
    """Список версий (без plan_data — для UI)."""
    rows = (
        db.query(PlanVersion, User)
        .outerjoin(User, User.id == PlanVersion.changed_by_user_id)
        .filter(PlanVersion.plan_id == plan_id)
        .order_by(PlanVersion.version_number.desc())
        .all()
    )
    return [
        {
            "id": v.id,
            "plan_id": v.plan_id,
            "version_number": v.version_number,
            "status_snapshot": v.status_snapshot,
            "change_source": v.change_source,
            "changed_by_user_id": v.changed_by_user_id,
            "changed_by_name": u.full_name if u else None,
            "reason": v.reason,
            "created_at": v.created_at.isoformat() if v.created_at else None,
        }
        for v, u in rows
    ]


def get_version_detail(plan_id: int, version_id: int, db: Session) -> dict:
    row = (
        db.query(PlanVersion, User)
        .outerjoin(User, User.id == PlanVersion.changed_by_user_id)
        .filter(
            PlanVersion.id == version_id,
            PlanVersion.plan_id == plan_id,
        )
        .first()
    )
    if not row:
        raise LookupError(f"Версия {version_id} не найдена в плане {plan_id}")

    v, u = row
    return {
        "id": v.id,
        "plan_id": v.plan_id,
        "version_number": v.version_number,
        "status_snapshot": v.status_snapshot,
        "change_source": v.change_source,
        "changed_by_user_id": v.changed_by_user_id,
        "changed_by_name": u.full_name if u else None,
        "reason": v.reason,
        "created_at": v.created_at.isoformat() if v.created_at else None,
        "plan_data": v.plan_data,
    }


def revert_to(
    plan_id: int,
    version_id: int,
    trainer_id: int,
    db: Session,
) -> tuple[WeeklyPlan, PlanVersion]:
    """
    Откат плана к указанной версии.
    Создаёт НОВУЮ версию (change_source='reverted'), не удаляя последующие.
    Approved-план откатить нельзя (ТЗ 3.4: approved не редактируется).
    """
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise LookupError("План не найден")
    if plan.trainer_id != trainer_id:
        raise PermissionError("Вы не тренер этого клиента")
    if plan.status == "approved":
        raise ValueError(
            "Утверждённый план нельзя откатить. Создайте новый план."
        )

    target = (
        db.query(PlanVersion)
        .filter(PlanVersion.id == version_id, PlanVersion.plan_id == plan_id)
        .first()
    )
    if not target:
        raise LookupError(f"Версия {version_id} не найдена в плане {plan_id}")

    if plan.plan_data == target.plan_data:
        raise ValueError(
            f"Текущее состояние плана уже совпадает с версией v{target.version_number}"
        )

    plan.plan_data = target.plan_data
    plan.status = "edited"

    new_version = snapshot(
        plan=plan,
        changed_by_user_id=trainer_id,
        change_source="reverted",
        db=db,
        reason=f"Reverted to v{target.version_number}",
        skip_if_unchanged=False,
    )
    db.commit()
    db.refresh(plan)
    db.refresh(new_version)

    logger.info(
        "revert: plan_id=%s from_v=%s to_v=%s new_v=%s",
        plan_id, new_version.version_number, target.version_number,
        new_version.version_number,
    )
    return plan, new_version