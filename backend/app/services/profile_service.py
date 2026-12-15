import hashlib
import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import PlanGenerationLog, User, WeeklyPlan
from app.schemas.plans import (
    PlannedExercise,
    SingleWorkoutDraft,
    SingleWorkoutRequest,
    TrainingDay,
    WeeklyPlanDraft,
)
from app.services.agent.llm_client import PLAN_OPTIONS, structured_chat
from app.services.agent.prompts import PROMPT_VERSION, build_plan_prompt
from app.services.comment_service import get_recent_client_comments_for_prompt
from app.services.performance_service import get_last_performances_batch
from app.services.plan_version_service import snapshot as snapshot_version
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import run_rule_engine
from app.services.workout_builder_service import (
    _deduplicate,
    _has_duplicates,
    _sanitize_exercise_name,   # ← NEW: импорт из workout_builder_service
    _sanitize_reps,
    generate_single_workout,
)

logger = logging.getLogger(__name__)

generation_tasks: dict[str, dict] = {}
_tasks_lock = threading.RLock()
TASK_TTL_MINUTES = 5

# Ограничение пула упражнений для week/month плана.
# 880 упражнений * ~25 токенов = 22000 токенов → exceeds 4096.
# 80 упражнений * 25 = 2000 + промпт ≈ 2500 → влезает в num_ctx=6144.
WEEK_PLAN_RETRIEVAL_LIMIT = 80


# ─── Хелперы ──────────────────────────────────────────────────────────────────

def _compute_prompt_hash(prompt: str) -> str:
    """SHA-256 финального промпта — для воспроизводимости."""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def _set_task(task_id: str, payload: dict) -> None:
    with _tasks_lock:
        generation_tasks[task_id] = payload


def _patch_task(task_id: str, **fields) -> None:
    with _tasks_lock:
        task = generation_tasks.get(task_id)
        if task is not None:
            task.update(fields)


def _build_client_profile(client: User) -> dict:
    return {
        "fitness_level": client.fitness_level,
        "extracted_limitations": client.extracted_limitations,
        "additional_sport": client.additional_sport,
        "additional_sport_intensity": client.additional_sport_intensity,
        "free_text_notes": client.free_text_notes,
    }


def _enrich_with_last_weights(
    allowed: list[dict], client: User, db: Session,
) -> None:
    """Batch-обогащение последними весами клиента (без N+1)."""
    exercise_ids = [ex["id"] for ex in allowed]
    perf_map = get_last_performances_batch(client.id, exercise_ids, db)
    for ex in allowed:
        p = perf_map.get(ex["id"])
        if p and p.get("weight_kg"):
            ex["last_weight_kg"] = p["weight_kg"]
            ex["last_reps"] = p.get("reps_done")


def _single_to_weekly(single: SingleWorkoutDraft, focus: str) -> WeeklyPlanDraft:
    """Конвертирует SingleWorkoutDraft в WeeklyPlanDraft с одним днём."""
    return WeeklyPlanDraft(
        week_number=1,
        days=[
            TrainingDay(
                day_of_week=1,
                focus=focus,
                exercises=[
                    PlannedExercise(
                        exercise_variant_id=ex.exercise_variant_id,
                        exercise_name=ex.exercise_name,
                        sets=ex.sets,
                        reps=ex.reps,
                        rest_sec=ex.rest_sec,
                        intensity_note=ex.intensity_note,
                        rationale=ex.rationale,
                        weight_kg=ex.weight_kg,
                    )
                    for ex in single.exercises
                ],
            )
        ],
        agent_notes=single.agent_notes,
        warnings=list(single.warnings or []),
    )


def _sanitize_weekly_draft(draft: WeeklyPlanDraft) -> None:
    """Санитизация черновика: reps, дубли, (ID X) в названиях."""
    for day in draft.days:
        for ex in day.exercises:
            # 1. (ID X) в названии
            cleaned_name = _sanitize_exercise_name(ex.exercise_name)
            if cleaned_name != ex.exercise_name:
                logger.info(
                    "sanitize_name: '%s' → '%s'", ex.exercise_name, cleaned_name,
                )
                ex.exercise_name = cleaned_name

            # 2. reps: math.floor → 8-12
            cleaned_reps = _sanitize_reps(ex.reps)
            if cleaned_reps != ex.reps:
                logger.info(
                    "sanitize_reps: '%s' → '%s' (ex='%s', day=%s)",
                    ex.reps, cleaned_reps, ex.exercise_name, day.day_of_week,
                )
                ex.reps = cleaned_reps

        # 3. дедупликация внутри дня
        if _has_duplicates(day.exercises):
            before = len(day.exercises)
            day.exercises = _deduplicate(day.exercises)
            logger.warning(
                "plan_service: day_of_week=%s дедуплицирован %d → %d",
                day.day_of_week, before, len(day.exercises),
            )


def _check_duplicate_rationales(draft: WeeklyPlanDraft) -> list[str]:
    """Если rationale повторяются — предупреждение тренеру."""
    rationales = [ex.rationale for day in draft.days for ex in day.exercises]
    if len(rationales) != len(set(rationales)):
        return [
            "⚠️ В плане есть одинаковые обоснования (rationale). "
            "Проверьте, что каждое упражнение объяснено отдельно."
        ]
    return []


# ─── Генерация недельного плана ───────────────────────────────────────────────

def generate_plan_task(
    client_id: int,
    task_id: str,
    db_session_factory: Callable[[], Session],
    weekly_sessions_override: int | None = None,
    initiated_by_user_id: int | None = None,
) -> None:
    """Фоновая задача: недельный план (Retrieval → LLM → Rule Engine → Save)."""
    created_at = datetime.now(timezone.utc).isoformat()
    _set_task(
        task_id,
        {
            "status": "processing",
            "progress": "Анализ профиля и Retrieval...",
            "created_at": created_at,
            "period": "week",
        },
    )

    db = db_session_factory()
    try:
        client: User | None = db.query(User).filter(User.id == client_id).first()
        if not client:
            logger.warning(
                "plan_task: client not found, task_id=%s client_id=%s",
                task_id, client_id,
            )
            _patch_task(task_id, status="failed", error="CLIENT_NOT_FOUND", progress=None)
            return

        # 1. Retrieval (limit=80 + диверсификация по мышцам)
        allowed, retrieved_ids = get_best_exercises_for_client(
            client, db, limit=WEEK_PLAN_RETRIEVAL_LIMIT,
        )
        logger.info(
            "plan_task: task_id=%s client_id=%s retrieved=%d",
            task_id, client_id, len(allowed),
        )
        if not allowed:
            _patch_task(task_id, status="failed", error="NO_ALLOWED_EXERCISES", progress=None)
            logger.warning(
                "plan_task: no allowed exercises, task_id=%s client_id=%s",
                task_id, client_id,
            )
            return

        # 2. Обогащение весами (batch)
        _enrich_with_last_weights(allowed, client, db)

        _patch_task(task_id, progress="Генерация плана ИИ-агентом...")

        # 3. Промпт
        previous_comments = get_recent_client_comments_for_prompt(client.id, db)
        weekly_sessions = (
            weekly_sessions_override
            or client.weekly_sessions
            or 3
        )
        prompt = build_plan_prompt(
            client_profile=_build_client_profile(client),
            allowed_exercises=allowed,
            weekly_sessions=weekly_sessions,
            previous_comments=previous_comments,
        )
        prompt_hash = _compute_prompt_hash(prompt)

        # 4. LLM
        draft: WeeklyPlanDraft = structured_chat(
            prompt=prompt,
            model_cls=WeeklyPlanDraft,
            model=settings.main_model,
            options=PLAN_OPTIONS,
            max_attempts=2,
        )

        # 4.5. Санитизация reps + дедупликация внутри дней
        _sanitize_weekly_draft(draft)

        # 5. Rule Engine
        _patch_task(task_id, progress="Проверка Rule Engine...")
        warnings = run_rule_engine(draft, client, db)
        warnings.extend(_check_duplicate_rationales(draft))
        draft.warnings = warnings
        logger.info(
            "plan_task: task_id=%s client_id=%s warnings=%d",
            task_id, client_id, len(warnings or []),
        )

        # 6. Сохранение
        _patch_task(task_id, progress="Сохранение черновика в базу...")
        today = datetime.now(timezone.utc)
        start_of_week = today - timedelta(days=today.weekday())

        new_plan = WeeklyPlan(
            client_id=client.id,
            trainer_id=client.trainer_id,
            week_start_date=start_of_week,
            status="draft_ai",
            plan_data=draft.model_dump(),
            ai_model_version=settings.main_model,
        )
        db.add(new_plan)
        db.flush()

        db.add(PlanGenerationLog(
            plan_id=new_plan.id,
            initiated_by_user_id=initiated_by_user_id,
            model_version=settings.main_model,
            prompt_version=PROMPT_VERSION,
            prompt_hash=prompt_hash,
            retrieved_exercise_ids=list(retrieved_ids),
            warnings=warnings,
            draft_data=draft.model_dump(),
            approved_data=None,
            diff_stats=None,
        ))
        snapshot_version(
            plan=new_plan,
            changed_by_user_id=initiated_by_user_id,
            change_source="generated",
            db=db,
        )
        db.commit()

        _patch_task(
            task_id,
            status="completed",
            plan_id=new_plan.id,
            period="week",
            progress="Готово!",
        )
        logger.info(
            "plan_task: done task_id=%s plan_id=%s", task_id, new_plan.id,
        )

    except Exception:
        logger.exception("plan_task: failed task_id=%s client_id=%s", task_id, client_id)
        _patch_task(task_id, status="failed", error="GENERATION_ERROR", progress=None)
    finally:
        db.close()


# ─── Генерация одиночной тренировки ──────────────────────────────────────────

def generate_single_plan_task(
    client_id: int,
    task_id: str,
    focus: str,
    exercise_count: int,
    duration_minutes: int | None,
    db_session_factory: Callable[[], Session],
    initiated_by_user_id: int | None = None,
) -> None:
    """Генерация одной тренировки, сохраняемой как WeeklyPlan с одним днём."""
    created_at = datetime.now(timezone.utc).isoformat()
    _set_task(task_id, {
        "status": "processing",
        "progress": "Генерация одиночной тренировки...",
        "created_at": created_at,
        "period": "single",
    })

    db = db_session_factory()
    try:
        client = db.query(User).filter(User.id == client_id).first()
        if not client:
            _patch_task(task_id, status="failed", error="CLIENT_NOT_FOUND", progress=None)
            return

        request = SingleWorkoutRequest(
            focus=focus,
            exercise_count=exercise_count,
            duration_minutes=duration_minutes,
            comments="",
        )

        try:
            single, metadata = generate_single_workout(client_id, request, db)
        except LookupError:
            _patch_task(task_id, status="failed", error="CLIENT_NOT_FOUND", progress=None)
            return
        except ValueError as e:
            _patch_task(task_id, status="failed", error=f"NO_EXERCISES:{e}", progress=None)
            return

        draft = _single_to_weekly(single, focus)

        today = datetime.now(timezone.utc)
        start_of_week = today - timedelta(days=today.weekday())

        new_plan = WeeklyPlan(
            client_id=client.id,
            trainer_id=client.trainer_id,
            week_start_date=start_of_week,
            status="draft_ai",
            plan_data=draft.model_dump(),
            ai_model_version=settings.main_model,
        )
        db.add(new_plan)
        db.flush()

        db.add(PlanGenerationLog(
            plan_id=new_plan.id,
            initiated_by_user_id=initiated_by_user_id,
            model_version=settings.main_model,
            prompt_version=PROMPT_VERSION,
            prompt_hash=metadata["prompt_hash"],
            retrieved_exercise_ids=metadata["retrieved_ids"],
            warnings=draft.warnings,
            draft_data=draft.model_dump(),
            approved_data=None,
            diff_stats=None,
        ))
        snapshot_version(
            plan=new_plan,
            changed_by_user_id=initiated_by_user_id,
            change_source="generated",
            db=db,
        )
        db.commit()

        _patch_task(
            task_id,
            status="completed",
            plan_id=new_plan.id,
            period="single",
            progress="Готово!",
        )
        logger.info(
            "single_plan_task: done task_id=%s plan_id=%s", task_id, new_plan.id,
        )
    except Exception:
        logger.exception("single_plan_task: failed task_id=%s", task_id)
        _patch_task(task_id, status="failed", error="GENERATION_ERROR", progress=None)
    finally:
        db.close()


# ─── Генерация месячного плана (4 недели) ────────────────────────────────────

def generate_month_plan_task(
    client_id: int,
    task_id: str,
    weekly_sessions_override: int | None,
    db_session_factory: Callable[[], Session],
    initiated_by_user_id: int | None = None,
) -> None:
    """4 недели последовательно. Каждая — отдельный WeeklyPlan с offset по дате."""
    created_at = datetime.now(timezone.utc).isoformat()
    _set_task(task_id, {
        "status": "processing",
        "progress": "Месячный план: неделя 1/4...",
        "created_at": created_at,
        "period": "month",
        "plan_ids": [],
    })

    db = db_session_factory()
    try:
        client = db.query(User).filter(User.id == client_id).first()
        if not client:
            _patch_task(task_id, status="failed", error="CLIENT_NOT_FOUND", progress=None)
            return

        weekly_sessions = weekly_sessions_override or client.weekly_sessions or 3
        plan_ids: list[int] = []
        today = datetime.now(timezone.utc)

        for week_offset in range(4):
            _patch_task(task_id, progress=f"Месячный план: неделя {week_offset + 1}/4...")

            # 1. Retrieval (limit=80 + диверсификация)
            allowed, retrieved_ids = get_best_exercises_for_client(
                client, db, limit=WEEK_PLAN_RETRIEVAL_LIMIT,
            )
            if not allowed:
                _patch_task(task_id, status="failed", error="NO_ALLOWED_EXERCISES", progress=None)
                return

            # 2. Обогащение весами
            _enrich_with_last_weights(allowed, client, db)

            # 3. Промпт
            previous_comments = get_recent_client_comments_for_prompt(client.id, db)
            prompt = build_plan_prompt(
                client_profile=_build_client_profile(client),
                allowed_exercises=allowed,
                weekly_sessions=weekly_sessions,
                previous_comments=previous_comments,
            )
            prompt_hash = _compute_prompt_hash(prompt)

            # 4. LLM
            draft: WeeklyPlanDraft = structured_chat(
                prompt=prompt,
                model_cls=WeeklyPlanDraft,
                model=settings.main_model,
                options=PLAN_OPTIONS,
                max_attempts=2,
            )

            # 4.5. Санитизация reps + дедупликация
            _sanitize_weekly_draft(draft)

            # 5. Rule Engine
            warnings = run_rule_engine(draft, client, db)
            warnings.extend(_check_duplicate_rationales(draft))
            draft.warnings = warnings

            # 6. Сохранение (week_start_date + offset*7)
            start_of_week = (
                today - timedelta(days=today.weekday()) + timedelta(weeks=week_offset)
            )
            new_plan = WeeklyPlan(
                client_id=client.id,
                trainer_id=client.trainer_id,
                week_start_date=start_of_week,
                status="draft_ai",
                plan_data=draft.model_dump(),
                ai_model_version=settings.main_model,
            )
            db.add(new_plan)
            db.flush()

            db.add(PlanGenerationLog(
                plan_id=new_plan.id,
                initiated_by_user_id=initiated_by_user_id,
                model_version=settings.main_model,
                prompt_version=PROMPT_VERSION,
                prompt_hash=prompt_hash,
                retrieved_exercise_ids=list(retrieved_ids),
                warnings=warnings,
                draft_data=draft.model_dump(),
                approved_data=None,
                diff_stats=None,
            ))
            snapshot_version(
                plan=new_plan,
                changed_by_user_id=initiated_by_user_id,
                change_source="generated",
                db=db,
            )
            db.commit()

            plan_ids.append(new_plan.id)
            _patch_task(task_id, plan_ids=list(plan_ids))

        _patch_task(
            task_id,
            status="completed",
            period="month",
            plan_ids=plan_ids,
            plan_id=plan_ids[0] if plan_ids else None,
            progress="Готово!",
        )
        logger.info(
            "month_plan_task: done task_id=%s plan_ids=%s", task_id, plan_ids,
        )
    except Exception:
        logger.exception("month_plan_task: failed task_id=%s", task_id)
        _patch_task(task_id, status="failed", error="GENERATION_ERROR", progress=None)
    finally:
        db.close()


# ─── TTL-очистка ─────────────────────────────────────────────────────────────

def cleanup_old_tasks() -> int:
    """Удаляет задачи старше TASK_TTL_MINUTES. Вызывается при каждом GET /tasks/{id}."""
    now = datetime.now(timezone.utc)
    to_remove: list[str] = []

    with _tasks_lock:
        for task_id, task in generation_tasks.items():
            created_at_str = task.get("created_at")
            if not created_at_str:
                to_remove.append(task_id)
                continue
            try:
                created_at = datetime.fromisoformat(created_at_str)
                age_min = (now - created_at).total_seconds() / 60
                if age_min > TASK_TTL_MINUTES:
                    to_remove.append(task_id)
            except (ValueError, TypeError):
                to_remove.append(task_id)

        for task_id in to_remove:
            generation_tasks.pop(task_id, None)

    if to_remove:
        logger.info("cleanup_old_tasks: removed %d tasks", len(to_remove))
    return len(to_remove)