import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db, get_db_session
from app.models import (
    PlanComment, PlanGenerationLog, PlanReview, PlanVersion, TrainingTemplate, User, WeeklyPlan,
)
from app.schemas.plans import (
    ExerciseAddRequest,
    ExerciseReplaceRequest,
    ExerciseUpdateRequest,
    GeneratePlanRequest,
    PlanCommentCreate,
    PlanCommentResponse,
    PlanPeriod,
    PlanVersionDetail,
    PlanVersionSummary,
    RevertResponse,
    WeeklyPlanDraft,
    RegenerateDayRequest,
)
from app.services.plan_day_service import regenerate_day_in_plan
from app.services import plan_edit_service, plan_version_service
from app.services.audit_service import finalize_plan_audit
from app.services.comment_service import create_comment, get_plan_comments
from app.services.exercise_enricher import enrich_catalog_on_approve   # ← NEW
from app.services.plan_service import (
    TASK_TTL_MINUTES,
    cleanup_old_tasks,
    generate_month_plan_task,
    generate_plan_task,
    generate_single_plan_task,
    generation_tasks,
)
from app.services.weight_updater import on_plan_approved
from app.services.rule_engine import blocking_plan_issues

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/plans", tags=["Plans"])


# ─── Генерация ────────────────────────────────────────────────────────────────

@router.post("/generate")
def generate_plan_endpoint(
    request: GeneratePlanRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Единая точка генерации:
      - period=single: focus + exercise_count (+ duration_minutes)
      - period=week: недельный план (weekly_sessions опционален)
      - period=month: 4 недели последовательно (weekly_sessions опционален)
    """
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Только тренер может генерировать планы")

    client = db.query(User).filter(User.id == request.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    if current_user.role == "trainer" and client.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Клиент не привязан к вам")

    task_id = str(uuid.uuid4())

    if request.period == PlanPeriod.single:
        background_tasks.add_task(
            generate_single_plan_task,
            request.client_id,
            task_id,
            request.focus,
            request.exercise_count,
            request.duration_minutes,
            get_db_session,
            initiated_by_user_id=current_user.id,
        )
    elif request.period == PlanPeriod.week:
        background_tasks.add_task(
            generate_plan_task,
            request.client_id,
            task_id,
            get_db_session,
            request.weekly_sessions,
            initiated_by_user_id=current_user.id,
        )
    elif request.period == PlanPeriod.month:
        background_tasks.add_task(
            generate_month_plan_task,
            request.client_id,
            task_id,
            request.weekly_sessions,
            get_db_session,
            initiated_by_user_id=current_user.id,
        )

    return {
        "task_id": task_id,
        "period": request.period,
        "status": "processing",
        "message": f"Генерация ({request.period}) запущена.",
    }


@router.post("/generate_draft")
def trigger_plan_generation(
    client_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Legacy-эндпоинт недельной генерации (для обратной совместимости с UI)."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Только тренер может генерировать планы")

    client = db.query(User).filter(User.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    if current_user.role == "trainer" and client.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Клиент не привязан к вам")

    task_id = str(uuid.uuid4())
    background_tasks.add_task(
        generate_plan_task,
        client_id,
        task_id,
        get_db_session,
        None,
        current_user.id,
    )

    return {
        "task_id": task_id,
        "status": "processing",
        "message": "Генерация запущена.",
    }


@router.get("/tasks/{task_id}")
def check_generation_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
):
    """Статус фоновой задачи. Помечает старые задачи как failed (TTL)."""
    cleanup_old_tasks()

    task = generation_tasks.get(task_id)
    if not task:
        raise HTTPException(
            status_code=404,
            detail="Задача не найдена или истек срок ожидания",
        )

    # Статус генерации содержит данные клиента — не отдаём его чужим пользователям.
    owner_id = task.get("owner_id")
    if owner_id is not None and owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    created_at_str = task.get("created_at")
    if created_at_str:
        try:
            created_at = datetime.fromisoformat(created_at_str)
            age_minutes = (
                datetime.now(timezone.utc) - created_at
            ).total_seconds() / 60

            if age_minutes > TASK_TTL_MINUTES and task.get("status") == "processing":
                task["status"] = "failed"
                task["error"] = (
                    f"Превышено время ожидания ({TASK_TTL_MINUTES} мин). Попробуйте снова."
                )
        except (ValueError, TypeError):
            pass

    return task


# ─── Чтение и approve ─────────────────────────────────────────────────────────

def _get_plan_or_404(plan_id: int, db: Session, lock: bool = False) -> WeeklyPlan:
    query = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id)
    if lock:
        query = query.with_for_update()
    plan = query.first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")
    return plan


@router.get("/my")
def get_my_plans(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Утверждённые планы текущего клиента.

    Раньше ClientDashboard ходил в /api/trainer/clients/{id}/plans и получал 403
    (эндпоинт только для тренера), из-за чего список планов у клиента всегда был пуст.
    """
    if current_user.role != "client":
        raise HTTPException(status_code=403, detail="Доступно только клиентам")
    plans = db.query(WeeklyPlan).filter(
        WeeklyPlan.client_id == current_user.id,
        WeeklyPlan.status == "approved",
    ).order_by(WeeklyPlan.week_start_date.desc()).all()
    return [
        {
            "id": p.id,
            "week_start_date": p.week_start_date,
            "status": p.status,
            "ai_model_version": p.ai_model_version,
            "created_at": p.created_at,
            "approved_at": p.approved_at,
            # NEW:
            "mesocycle_id": p.mesocycle_id,
            "mesocycle_week": p.mesocycle_week,
            "phase": p.phase,
        }
        for p in plans
    ]


@router.get("/{plan_id}")
def get_plan_details(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = _get_plan_or_404(plan_id, db)

    # ТЗ 3.3: черновик не виден клиенту до утверждения тренером.
    if current_user.role == "client":
        if plan.client_id != current_user.id:
            raise HTTPException(status_code=403, detail="Не ваш план")
        if plan.status != "approved":
            raise HTTPException(status_code=404, detail="План ещё не утверждён")
    elif current_user.role == "trainer" and plan.trainer_id != current_user.id:
        # Раньше любой тренер мог прочитать любой план по id (IDOR).
        raise HTTPException(status_code=403, detail="План не принадлежит вам")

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
        "mesocycle_id": plan.mesocycle_id,
        "mesocycle_week": plan.mesocycle_week,
        "phase": plan.phase,
    }


@router.put("/{plan_id}")
def update_plan(
    plan_id: int,
    plan_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Полная замена plan_data (bulk). Для точечных правок — /days/.../exercises."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")
    if plan.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Вы не являетесь тренером этого клиента")
    if plan.status == "approved":
        raise HTTPException(
            status_code=400,
            detail="Утверждённый план нельзя редактировать. Создайте новый.",
        )

    plan.plan_data = plan_data
    plan.status = "edited"
    plan_version_service.snapshot(
        plan=plan,
        changed_by_user_id=current_user.id,
        change_source="edited",
        db=db,
    )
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

    plan = _get_plan_or_404(plan_id, db)
    if plan.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Вы не являетесь тренером этого клиента")
    # Повторный approve запускал flywheel-обновление весов ещё раз.
    if plan.status == "approved":
        raise HTTPException(status_code=409, detail="План уже утверждён")

    try:
        draft = WeeklyPlanDraft.model_validate(plan.plan_data)
    except ValidationError:
        raise HTTPException(status_code=422, detail="Некорректная структура плана") from None
    if plan.client is None:
        raise HTTPException(status_code=422, detail="Клиент плана не найден")
    issues = blocking_plan_issues(draft, plan.client, db)
    if issues:
        raise HTTPException(status_code=422, detail="; ".join(issues))

    plan.status = "approved"
    plan.approved_at = datetime.now(timezone.utc)
    plan_version_service.snapshot(
        plan=plan,
        changed_by_user_id=current_user.id,
        change_source="approved",
        db=db,
    )
    db.commit()

    # Flywheel: не блокирует approve при падении
    try:
        on_plan_approved(plan_id, db)
    except Exception:
        logger.exception("approve_plan: on_plan_approved failed plan_id=%s", plan_id)

    # ОБОГАЩЕНИЕ КАТАЛОГА: AI-упражнения → trainer_approved
    # (тренер утвердил план — упражнения прошли человеческую валидацию)
    enrich_stats = {"promoted": 0, "created": 0, "already_manual": 0}
    try:
        enrich_stats = enrich_catalog_on_approve(plan_id, db)
        db.commit()
    except Exception:
        logger.exception("approve_plan: enrich_catalog failed plan_id=%s", plan_id)
        db.rollback()

    diff_stats = None
    try:
        diff_stats = finalize_plan_audit(plan_id, db)
    except Exception:
        logger.exception("approve_plan: finalize_plan_audit failed plan_id=%s", plan_id)

    return {
        "message": "План успешно утвержден. Персональные веса и каталог обновлены.",
        "plan_id": plan.id,
        "status": plan.status,
        "diff_stats": diff_stats,
        "enrich_stats": enrich_stats,   # ← NEW: {promoted, created, already_manual}
    }


@router.get("/{plan_id}/audit-log")
def get_plan_audit_log(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Аудит-лог генерации плана: кто, когда, версия модели/промпта."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    plan = _get_plan_or_404(plan_id, db)
    if current_user.role == "trainer" and plan.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="План не принадлежит вам")

    rows = (
        db.query(PlanGenerationLog, User)
        .outerjoin(User, User.id == PlanGenerationLog.initiated_by_user_id)
        .filter(PlanGenerationLog.plan_id == plan_id)
        .order_by(PlanGenerationLog.created_at.desc())
        .all()
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Логи не найдены")

    return [
        {
            "id": log.id,
            "model_version": log.model_version,
            "prompt_version": log.prompt_version,
            "prompt_hash": log.prompt_hash,
            "initiated_by_user_id": log.initiated_by_user_id,
            "initiated_by_name": user.full_name if user else None,
            "retrieved_exercise_ids": log.retrieved_exercise_ids,
            "warnings": log.warnings,
            "diff_stats": log.diff_stats,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log, user in rows
    ]


# ─── Атомарное редактирование упражнений ─────────────────────────────────────

def _edit_errors_to_http(e: Exception) -> HTTPException:
    if isinstance(e, LookupError):
        return HTTPException(status_code=404, detail=str(e))
    if isinstance(e, PermissionError):
        return HTTPException(status_code=403, detail=str(e))
    if isinstance(e, ValueError):
        return HTTPException(status_code=400, detail=str(e))
    return HTTPException(
        status_code=500, detail=f"{type(e).__name__}: {e}",
    )


@router.patch("/{plan_id}/days/{day_index}/exercises/{ex_index}")
def update_exercise_endpoint(
    plan_id: int,
    day_index: int,
    ex_index: int,
    data: ExerciseUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Изменить sets/reps/rest/intensity/weight/rationale одного упражнения."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    try:
        return plan_edit_service.update_exercise(
            plan_id, day_index, ex_index, data, current_user.id, db,
        )
    except Exception as e:
        raise _edit_errors_to_http(e)


@router.delete("/{plan_id}/days/{day_index}/exercises/{ex_index}")
def delete_exercise_endpoint(
    plan_id: int,
    day_index: int,
    ex_index: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Удалить упражнение из дня."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    try:
        return plan_edit_service.delete_exercise(
            plan_id, day_index, ex_index, current_user.id, db,
        )
    except Exception as e:
        raise _edit_errors_to_http(e)


@router.post("/{plan_id}/days/{day_index}/exercises/{ex_index}/replace")
def replace_exercise_endpoint(
    plan_id: int,
    day_index: int,
    ex_index: int,
    data: ExerciseReplaceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Заменить упражнение на другой variant из БД."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    try:
        return plan_edit_service.replace_exercise(
            plan_id, day_index, ex_index, data, current_user.id, db,
        )
    except Exception as e:
        raise _edit_errors_to_http(e)


@router.post("/{plan_id}/days/{day_index}/exercises")
def add_exercise_endpoint(
    plan_id: int,
    day_index: int,
    data: ExerciseAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Добавить упражнение в день.
    Либо exercise_variant_id (из БД), либо new_exercise (создать и добавить).
    """
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    try:
        return plan_edit_service.add_exercise(
            plan_id, day_index, data, current_user.id, db,
        )
    except Exception as e:
        raise _edit_errors_to_http(e)


# ─── Комментарии ──────────────────────────────────────────────────────────────

@router.post(
    "/{plan_id}/comments",
    response_model=PlanCommentResponse,
    status_code=201,
)
def post_plan_comment(
    plan_id: int,
    data: PlanCommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Оставить комментарий к утверждённому плану (клиент или тренер)."""
    try:
        comment = create_comment(plan_id, current_user, data, db)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "id": comment.id,
        "plan_id": comment.plan_id,
        "exercise_variant_id": comment.exercise_variant_id,
        "day_index": comment.day_index,
        "author_role": comment.author_role,
        "author_id": comment.author_id,
        "author_name": current_user.full_name,
        "comment_text": comment.comment_text,
        "created_at": comment.created_at.isoformat() if comment.created_at else None,
    }


@router.get("/{plan_id}/comments", response_model=list[PlanCommentResponse])
def list_plan_comments(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return get_plan_comments(plan_id, current_user, db)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


# ─── История версий (ТЗ 3.4) ──────────────────────────────────────────────────

@router.get("/{plan_id}/versions", response_model=list[PlanVersionSummary])
def list_plan_versions(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Список версий плана (без plan_data — для UI списка)."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")
    if current_user.role == "trainer" and plan.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Вы не тренер этого клиента")

    return plan_version_service.list_versions(plan_id, db)


@router.get("/{plan_id}/versions/{version_id}", response_model=PlanVersionDetail)
def get_plan_version(
    plan_id: int,
    version_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Детали версии с plan_data (для просмотра и diff)."""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")
    if current_user.role == "trainer" and plan.trainer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Вы не тренер этого клиента")

    try:
        return plan_version_service.get_version_detail(plan_id, version_id, db)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{plan_id}/revert/{version_id}", response_model=RevertResponse)
def revert_plan_to_version(
    plan_id: int,
    version_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Откатить план к указанной версии.
    Создаёт новую версию (change_source='reverted'), не удаляя последующие.
    """
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")

    try:
        plan, new_version = plan_version_service.revert_to(
            plan_id, version_id, current_user.id, db,
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "message": f"План откачен к версии v{version_id}. Создана версия v{new_version.version_number}.",
        "plan_id": plan.id,
        "new_version_id": new_version.id,
        "new_version_number": new_version.version_number,
        "reverted_to_version_number": new_version.version_number,
    }


@router.post("/{plan_id}/days/{day_index}/regenerate")
def regenerate_day_endpoint(
    plan_id: int,
    day_index: int,
    data: RegenerateDayRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Перегенерировать ОДИН день плана через LLM.
    Синхронно — ждёт 15–30 сек. Возвращает обновлённый plan_data.
    """
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    try:
        return regenerate_day_in_plan(
            plan_id, day_index, data.feedback, current_user.id, db,
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("regenerate_day failed plan_id=%s", plan_id)
        raise HTTPException(
            status_code=500, detail=f"{type(e).__name__}: {e}",
        )


@router.delete("/{plan_id}", status_code=204)
def delete_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    if current_user.role not in ("trainer", "admin"):
        raise HTTPException(403, "Доступ запрещён")
    plan = _get_plan_or_404(plan_id, db, True)
    if current_user.role == "trainer" and plan.trainer_id != current_user.id:
        raise HTTPException(403, "Вы не являетесь тренером этого клиента")
    if (plan.plan_data or {}).get("completed_days"):
        raise HTTPException(409, "Нельзя удалить план с выполненными тренировками")

    # Снимки шаблонов и журнал результатов сохраняются.
    try:
        db.query(TrainingTemplate).filter(TrainingTemplate.source_plan_id == plan_id).update(
            {TrainingTemplate.source_plan_id: None}, synchronize_session=False,
        )
        for model in (PlanComment, PlanGenerationLog, PlanReview, PlanVersion):
            db.query(model).filter(model.plan_id == plan_id).delete(synchronize_session=False)
        db.delete(plan)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
