"""История, прогресс и инструменты тренера."""
from copy import deepcopy
from datetime import date, datetime, timedelta
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, func, literal
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import (
    ClientPerformanceLog, Exercise, PlanReview, TrainingTemplate, User, WeeklyPlan,
)
from app.schemas.plans import WeeklyPlanDraft
from app.services.performance_service import get_last_performances_batch
from app.services.plan_quality import build_quality_report
from app.services.plan_version_service import snapshot
from app.services.rule_engine import blocking_plan_issues, has_limitation_conflict, run_rule_engine
from app.services.slot_planner import is_level_allowed

router = APIRouter(prefix="/api/training-tools", tags=["Training tools"])


class TemplateCreate(BaseModel):
    plan_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    include_mesocycle: bool = False


class TemplateApply(BaseModel):
    client_id: int = Field(gt=0)
    week_start_date: date


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    edits: Literal["none", "minor", "major"]
    notes: str = Field(default="", max_length=2000)


def _client_id(requested: int | None, user: User, db: Session) -> int:
    if user.role == "client":
        if requested is not None and requested != user.id:
            raise HTTPException(403, "Доступ запрещён")
        return user.id
    if user.role not in ("trainer", "admin") or requested is None:
        raise HTTPException(403, "Укажите доступного клиента")
    client = db.query(User).filter(User.id == requested).first()
    if not client or client.role != "client":
        raise HTTPException(404, "Клиент не найден")
    if user.role == "trainer" and client.trainer_id != user.id:
        raise HTTPException(403, "Клиент не привязан к вам")
    return client.id


def _trainer(user: User) -> None:
    if user.role not in ("trainer", "admin"):
        raise HTTPException(403, "Доступ только для тренера")


def _plan(plan_id: int, user: User, db: Session) -> WeeklyPlan:
    _trainer(user)
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(404, "План не найден")
    _client_id(plan.client_id, user, db)
    if user.role == "trainer" and plan.trainer_id != user.id:
        raise HTTPException(403, "План недоступен")
    return plan


def _template(template_id: int, user: User, db: Session) -> TrainingTemplate:
    _trainer(user)
    item = db.query(TrainingTemplate).filter(TrainingTemplate.id == template_id).first()
    if not item:
        raise HTTPException(404, "Шаблон не найден")
    if item.trainer_id != user.id:
        raise HTTPException(403, "Шаблон недоступен")
    return item


def _template_data(item: TrainingTemplate) -> dict:
    weeks = (item.plan_data or {}).get("weeks")
    return {
        "id": item.id, "source_plan_id": item.source_plan_id, "name": item.name,
        "description": item.description, "created_at": item.created_at.isoformat(),
        "weeks_count": len(weeks) if isinstance(weeks, list) else 1,
    }


def _review_data(item: PlanReview) -> dict:
    return {
        "id": item.id, "plan_id": item.plan_id, "trainer_id": item.trainer_id,
        "rating": item.rating, "edits": item.edits, "notes": item.notes,
        "created_at": item.created_at.isoformat(),
    }


@router.get("/history")
def history(
    client_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    cid = _client_id(client_id, current_user, db)
    log = ClientPerformanceLog
    # Старые записи без session_id представляют отдельные сессии.
    key = func.coalesce(log.session_id, literal("legacy-") + cast(log.id, String))
    latest = func.max(log.performed_at)
    groups = (
        db.query(key.label("session_key"), latest.label("performed"))
        .filter(log.client_id == cid)
        .group_by(key)
        .order_by(latest.desc(), key.desc())
        .offset(offset).limit(limit + 1).all()
    )
    selected = groups[:limit]
    if not selected:
        return {"sessions": [], "has_more": False}
    rows = (
        db.query(log, Exercise.name, key.label("session_key"))
        .outerjoin(Exercise, Exercise.id == log.exercise_variant_id)
        .filter(log.client_id == cid, key.in_([g.session_key for g in selected]))
        .order_by(log.id).all()
    )
    sessions = {
        g.session_key: {
            "session_id": g.session_key,
            "performed_at": g.performed.isoformat() if g.performed else None,
            "entries": [],
        }
        for g in selected
    }
    for row, name, session_key in rows:
        sessions[session_key]["entries"].append({
            "exercise_variant_id": row.exercise_variant_id,
            "exercise_name": name or f"Упражнение {row.exercise_variant_id}",
            "sets_done": row.sets_done, "reps_done": row.reps_done,
            "weight_kg": row.weight_kg, "notes": row.notes,
        })
    return {"sessions": list(sessions.values()), "has_more": len(groups) > limit}


@router.get("/progress")
def progress(
    client_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    cid = _client_id(client_id, current_user, db)
    log = ClientPerformanceLog
    rows = (
        db.query(log, Exercise.name)
        .outerjoin(Exercise, Exercise.id == log.exercise_variant_id)
        .filter(log.client_id == cid)
        .order_by(log.performed_at, log.id).all()
    )
    series: dict[int, dict] = {}
    for row, name in rows:
        item = series.setdefault(row.exercise_variant_id, {
            "exercise_variant_id": row.exercise_variant_id,
            "exercise_name": name or f"Упражнение {row.exercise_variant_id}",
            "points": [],
        })
        item["points"].append({
            "performed_at": row.performed_at.isoformat() if row.performed_at else None,
            "weight_kg": row.weight_kg, "sets_done": row.sets_done,
            "reps_done": row.reps_done,
        })
    return {"series": list(series.values())}


@router.get("/templates")
def list_templates(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> list[dict]:
    _trainer(current_user)
    rows = (
        db.query(TrainingTemplate).filter(TrainingTemplate.trainer_id == current_user.id)
        .order_by(TrainingTemplate.created_at.desc(), TrainingTemplate.id.desc()).all()
    )
    return [_template_data(row) for row in rows]


@router.post("/templates", status_code=201)
def create_template(
    payload: TemplateCreate,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> dict:
    plan = _plan(payload.plan_id, current_user, db)
    name = payload.name.strip()
    if not name:
        raise HTTPException(422, "Название не должно быть пустым")
    try:
        WeeklyPlanDraft.model_validate(plan.plan_data)
    except ValueError:
        raise HTTPException(422, "Некорректная структура плана") from None
    data = deepcopy(plan.plan_data)
    data.pop("completed_days", None)
    if payload.include_mesocycle:
        if not plan.mesocycle_id:
            raise HTTPException(422, "План не входит в мезоцикл")
        weeks = (
            db.query(WeeklyPlan)
            .filter(
                WeeklyPlan.mesocycle_id == plan.mesocycle_id,
                WeeklyPlan.client_id == plan.client_id,
                WeeklyPlan.trainer_id == plan.trainer_id,
            )
            .order_by(WeeklyPlan.mesocycle_week).all()
        )
        if not weeks or any(not week.mesocycle_week for week in weeks):
            raise HTTPException(422, "Не удалось собрать недели мезоцикла")
        snapshots = []
        for week in weeks:
            week_data = deepcopy(week.plan_data)
            week_data.pop("completed_days", None)
            try:
                WeeklyPlanDraft.model_validate(week_data)
            except ValueError:
                raise HTTPException(422, "Некорректная структура недели") from None
            snapshots.append({"plan_data": week_data, "phase": week.phase, "tempo": week.tempo})
        data = {"weeks": snapshots}
    item = TrainingTemplate(
        trainer_id=current_user.id, source_plan_id=plan.id, name=name,
        description=payload.description, plan_data=data,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _template_data(item)


@router.delete("/templates/{template_id}", status_code=204)
def delete_template(
    template_id: int,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> Response:
    item = _template(template_id, current_user, db)
    db.delete(item)
    db.commit()
    return Response(status_code=204)


def _prepare_template_week(
    source: dict, client: User, db: Session, name: str, week_number: int,
) -> WeeklyPlanDraft:
    data = deepcopy(source)
    data.pop("completed_days", None)
    data["week_number"] = week_number
    try:
        draft = WeeklyPlanDraft.model_validate(data)
    except ValueError:
        raise HTTPException(422, "Некорректная структура шаблона") from None
    issues = blocking_plan_issues(draft, client, db)
    ids = {ex.exercise_variant_id for day in draft.days for ex in day.exercises}
    catalog = db.query(Exercise).filter(Exercise.id.in_(ids)).all()
    level = getattr(client.fitness_level, "value", client.fitness_level)
    for ex in catalog:
        if ex.plan_eligible is False:
            issues.append(f"«{ex.name}» недоступно для плана.")
        if not is_level_allowed({"difficulty_level": ex.difficulty_level}, level):
            issues.append(f"«{ex.name}» превышает уровень клиента.")
        if has_limitation_conflict(
            {"contraindications": ex.contraindications}, client.extracted_limitations or [],
        ):
            issues.append(f"«{ex.name}» конфликтует с ограничениями клиента.")
    if issues:
        raise HTTPException(422, "; ".join(dict.fromkeys(issues)))
    performances = get_last_performances_batch(client.id, list(ids), db)
    for day in draft.days:
        for exercise in day.exercises:
            exercise.weight_kg = (performances.get(exercise.exercise_variant_id) or {}).get("weight_kg")
            exercise.rationale = f"Упражнение из шаблона «{name}»."
    draft.agent_notes = f"Создано из шаблона «{name}»."
    expected = client.weekly_sessions or sum(bool(day.exercises) for day in draft.days)
    draft.warnings = run_rule_engine(draft, client, db, expected_sessions=expected)
    draft.quality_report = build_quality_report(draft, expected)
    return draft


@router.post("/templates/{template_id}/apply", status_code=201)
def apply_template(
    template_id: int, payload: TemplateApply,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> dict:
    item = _template(template_id, current_user, db)
    cid = _client_id(payload.client_id, current_user, db)
    client = db.query(User).filter(User.id == cid).first()
    source = item.plan_data
    weeks = source.get("weeks") if isinstance(source, dict) else None
    if weeks is None:
        weeks = [{"plan_data": source, "phase": "calibration", "tempo": "3-0-1-0"}]
    if not isinstance(weeks, list) or not weeks:
        raise HTTPException(422, "Шаблон не содержит недель")
    prepared = [
        _prepare_template_week(week["plan_data"], client, db, item.name, index + 1)
        for index, week in enumerate(weeks)
    ]
    mesocycle_id = str(uuid4()) if len(weeks) > 1 else None
    plan_ids = []
    for index, (week, draft) in enumerate(zip(weeks, prepared)):
        plan = WeeklyPlan(
            client_id=cid, trainer_id=client.trainer_id or current_user.id,
            week_start_date=datetime.combine(
                payload.week_start_date + timedelta(weeks=index), datetime.min.time(),
            ),
            status="draft_ai", plan_data=draft.model_dump(), ai_model_version="template",
            mesocycle_id=mesocycle_id, mesocycle_week=index + 1,
            phase=week.get("phase") or "calibration", tempo=week.get("tempo") or "3-0-1-0",
        )
        db.add(plan)
        db.flush()
        snapshot(plan=plan, changed_by_user_id=current_user.id, change_source="generated", db=db)
        plan_ids.append(plan.id)
    db.commit()
    if len(plan_ids) == 1:
        return {"plan_id": plan_ids[0]}
    return {"plan_id": plan_ids[0], "plan_ids": plan_ids}


@router.get("/plans/{plan_id}/reviews")
def list_reviews(
    plan_id: int,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> list[dict]:
    _plan(plan_id, current_user, db)
    rows = (
        db.query(PlanReview).filter(PlanReview.plan_id == plan_id)
        .order_by(PlanReview.created_at.desc(), PlanReview.id.desc()).all()
    )
    return [_review_data(row) for row in rows]


@router.get("/reviews/summary")
def review_summary(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> dict:
    _trainer(current_user)
    ranked = (
        db.query(
            PlanReview.rating.label("rating"),
            PlanReview.edits.label("edits"),
            func.row_number().over(
                partition_by=PlanReview.plan_id,
                order_by=(PlanReview.created_at.desc(), PlanReview.id.desc()),
            ).label("position"),
        )
        .filter(PlanReview.trainer_id == current_user.id)
        .subquery()
    )
    rows = db.query(ranked.c.rating, ranked.c.edits).filter(ranked.c.position == 1).all()
    count = len(rows)
    return {
        "reviewed_plans": count,
        "average_rating": sum(row.rating for row in rows) / count if count else None,
        "minor_share": sum(row.edits in ("none", "minor") for row in rows) / count if count else None,
    }


@router.post("/plans/{plan_id}/reviews", status_code=201)
def create_review(
    plan_id: int, payload: ReviewCreate,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> dict:
    _plan(plan_id, current_user, db)
    item = PlanReview(
        plan_id=plan_id, trainer_id=current_user.id, rating=payload.rating,
        edits=payload.edits, notes=payload.notes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _review_data(item)
