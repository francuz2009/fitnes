"""
Сервис комментариев клиента/тренера к утверждённым планам.
"""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import PlanComment, User, WeeklyPlan
from app.schemas.plans import PlanCommentCreate

logger = logging.getLogger(__name__)

# Сколько последних утверждённых планов клиента использовать для контекста
RECENT_PLANS_LIMIT = 2
# Fallback: если планов меньше — берём комментарии за N дней
RECENT_DAYS_LIMIT = 30


def _plan_contains_exercise(plan: WeeklyPlan, variant_id: int) -> bool:
    """Проверяет, что variant_id действительно есть в плане (защита от левых id)."""
    for day in plan.plan_data.get("days", []):
        for ex in day.get("exercises", []):
            if ex.get("exercise_variant_id") == variant_id:
                return True
    return False


def create_comment(
    plan_id: int,
    author: User,
    data: PlanCommentCreate,
    db: Session,
) -> PlanComment:
    """
    Создаёт комментарий. Валидирует:
    - план существует и утверждён;
    - автор — владелец плана (клиент) или его тренер;
    - exercise_variant_id (если задан) реально присутствует в плане.
    """
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise LookupError("План не найден")
    if plan.status != "approved":
        raise ValueError("Комментировать можно только утверждённый план")

    if author.role == "client" and plan.client_id != author.id:
        raise PermissionError("Не ваш план")
    if author.role == "trainer" and plan.trainer_id != author.id:
        raise PermissionError("Вы не тренер этого клиента")
    if author.role not in ("client", "trainer"):
        raise PermissionError("Недопустимая роль")

    if data.exercise_variant_id is not None:
        if not _plan_contains_exercise(plan, data.exercise_variant_id):
            raise ValueError(
                f"exercise_variant_id={data.exercise_variant_id} отсутствует в плане"
            )

    comment = PlanComment(
        plan_id=plan_id,
        exercise_variant_id=data.exercise_variant_id,
        day_index=data.day_index,
        author_role=author.role,
        author_id=author.id,
        comment_text=data.comment_text.strip(),
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    logger.info(
        "comment created: plan_id=%s author_role=%s author_id=%s "
        "variant_id=%s day_index=%s",
        plan_id, author.role, author.id, data.exercise_variant_id, data.day_index,
    )
    return comment


def get_plan_comments(
    plan_id: int,
    requester: User,
    db: Session,
) -> list[dict]:
    """Возвращает комментарии плана. Тренер/админ — все, клиент — только свои."""
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise LookupError("План не найден")

    if requester.role == "client" and plan.client_id != requester.id:
        raise PermissionError("Не ваш план")
    if requester.role == "trainer" and plan.trainer_id != requester.id:
        raise PermissionError("Вы не тренер этого клиента")

    rows = (
        db.query(PlanComment, User)
        .join(User, User.id == PlanComment.author_id)
        .filter(PlanComment.plan_id == plan_id)
        .order_by(PlanComment.created_at.asc())
        .all()
    )
    return [
        {
            "id": c.id,
            "plan_id": c.plan_id,
            "exercise_variant_id": c.exercise_variant_id,
            "day_index": c.day_index,
            "author_role": c.author_role,
            "author_id": c.author_id,
            "author_name": u.full_name,
            "comment_text": c.comment_text,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c, u in rows
    ]


def get_recent_client_comments_for_prompt(
    client_id: int,
    db: Session,
) -> list[dict]:
    """
    Комментарии клиента к последним N утверждённым планам —
    для передачи в промпт следующей генерации (ТЗ 3.5).

    Возвращает список dict:
      {"variant_id": int | None, "day_index": int | None,
       "text": str, "weeks_ago": int}
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=RECENT_DAYS_LIMIT)

    # Последние N утверждённых планов этого клиента
    recent_plans = (
        db.query(WeeklyPlan)
        .filter(
            WeeklyPlan.client_id == client_id,
            WeeklyPlan.status == "approved",
            WeeklyPlan.approved_at >= cutoff,
        )
        .order_by(desc(WeeklyPlan.approved_at))
        .limit(RECENT_PLANS_LIMIT)
        .all()
    )
    if not recent_plans:
        return []

    plan_ids = [p.id for p in recent_plans]
    approved_at_by_plan = {p.id: p.approved_at for p in recent_plans}

    comments = (
        db.query(PlanComment)
        .filter(
            PlanComment.plan_id.in_(plan_ids),
            PlanComment.author_role == "client",
        )
        .order_by(PlanComment.created_at.desc())
        .all()
    )

    now = datetime.now(timezone.utc)
    out: list[dict] = []
    for c in comments:
        # Сколько недель назад был план (грубо, для контекста в промпте)
        approved_at = approved_at_by_plan.get(c.plan_id)
        if approved_at:
            if approved_at.tzinfo is None:
                approved_at = approved_at.replace(tzinfo=timezone.utc)
            weeks_ago = max(0, int((now - approved_at).days / 7))
        else:
            weeks_ago = 0

        out.append({
            "variant_id": c.exercise_variant_id,
            "day_index": c.day_index,
            "text": c.comment_text,
            "weeks_ago": weeks_ago,
        })

    logger.info(
        "recent_comments: client_id=%s plans=%d comments=%d",
        client_id, len(recent_plans), len(out),
    )
    return out