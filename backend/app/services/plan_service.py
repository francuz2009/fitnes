import hashlib
import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import PlanGenerationLog, User, WeeklyPlan
from app.schemas import WeeklyPlanDraft
from app.services.agent.llm_client import structured_chat, PLAN_OPTIONS
from app.services.agent.prompts import PROMPT_VERSION, build_plan_prompt
from app.services.performance_service import get_last_performances_batch
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import run_rule_engine

logger = logging.getLogger(__name__)


generation_tasks: dict[str, dict] = {}
_tasks_lock = threading.RLock()
TASK_TTL_MINUTES = 5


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


def generate_plan_task(
    client_id: int,
    task_id: str,
    db_session_factory: Callable[[], Session],
) -> None:
    """Фоновая задача: полный цикл генерации черновика плана."""
    created_at = datetime.now(timezone.utc).isoformat()
    _set_task(
        task_id,
        {
            "status": "processing",
            "progress": "Анализ профиля и Retrieval...",
            "created_at": created_at,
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
            _patch_task(
                task_id,
                status="failed",
                error="CLIENT_NOT_FOUND",
                progress=None,
            )
            return

        # 1. Retrieval ─────────────────────────────────────────────────────────
        allowed_exercises, retrieved_ids = get_best_exercises_for_client(client, db)
        logger.info(
            "plan_task: task_id=%s client_id=%s retrieved=%d",
            task_id, client_id, len(allowed_exercises),
        )

        if not allowed_exercises:
            _patch_task(
                task_id,
                status="failed",
                error="NO_ALLOWED_EXERCISES",
                progress=None,
            )
            logger.warning(
                "plan_task: no allowed exercises after retrieval, "
                "task_id=%s client_id=%s", task_id, client_id,
            )
            return

        # 2. Обогащение последними весами клиента (batch, без N+1) ─────────────
        exercise_ids = [ex["id"] for ex in allowed_exercises]
        perf_map = get_last_performances_batch(client.id, exercise_ids, db)
        for ex in allowed_exercises:
            last_perf = perf_map.get(ex["id"])
            if last_perf and last_perf.get("weight_kg"):
                ex["last_weight_kg"] = last_perf["weight_kg"]
                ex["last_reps"] = last_perf.get("reps_done")

        _patch_task(task_id, progress="Генерация плана ИИ-агентом...")

        # 3. Промпт ────────────────────────────────────────────────────────────
        client_profile = {
            "fitness_level": client.fitness_level,
            "extracted_limitations": client.extracted_limitations,
            "additional_sport": client.additional_sport,
            "additional_sport_intensity": client.additional_sport_intensity,
            "free_text_notes": client.free_text_notes,
        }
        prompt = build_plan_prompt(
            client_profile=client_profile,
            allowed_exercises=allowed_exercises,
            weekly_sessions=client.weekly_sessions or 3,
        )
        prompt_hash = _compute_prompt_hash(prompt)

        _patch_task(task_id, progress="Ожидание ответа от локальной LLM...")

        # 4. LLM (structured output) ───────────────────────────────────────────
        draft: WeeklyPlanDraft = structured_chat(
            prompt=prompt,
            model_cls=WeeklyPlanDraft,
            model=settings.main_model,
            options=PLAN_OPTIONS,
            max_attempts=2,
        )

        # 5. Rule Engine ───────────────────────────────────────────────────────
        _patch_task(task_id, progress="Проверка Rule Engine...")
        warnings = run_rule_engine(draft, client, db)
        draft.warnings = warnings
        logger.info(
            "plan_task: task_id=%s client_id=%s rule_engine_warnings=%d",
            task_id, client_id, len(warnings or []),
        )

        # 6. Сохранение ────────────────────────────────────────────────────────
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

        audit_log = PlanGenerationLog(
            plan_id=new_plan.id,
            model_version=settings.main_model,
            prompt_version=PROMPT_VERSION,          # ← NEW
            prompt_hash=prompt_hash,
            retrieved_exercise_ids=list(retrieved_ids),
            warnings=warnings,
            draft_data=draft.model_dump(),
            approved_data=None,
            diff_stats=None,
        )
        db.add(audit_log)
        db.commit()

        _patch_task(
            task_id,
            status="completed",
            plan_id=new_plan.id,
            progress="Готово!",
        )
        logger.info(
            "plan_task: done task_id=%s client_id=%s plan_id=%s",
            task_id, client_id, new_plan.id,
        )

    except Exception as e:
        logger.exception(
            "plan_task: failed task_id=%s client_id=%s", task_id, client_id,
        )
        _patch_task(
            task_id,
            status="failed",
            error=f"{type(e).__name__}",
            progress=None,
        )
    finally:
        db.close()


def cleanup_old_tasks() -> int:
    """Удаляет задачи старше TASK_TTL_MINUTES. Должна вызываться по расписанию."""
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