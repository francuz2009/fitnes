import hashlib
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models import User, WeeklyPlan, PlanGenerationLog
from app.schemas import WeeklyPlanDraft
from app.core.config import settings
from app.services.agent.llm_client import structured_chat
from app.services.agent.prompts import PLAN_SYSTEM_PROMPT, build_plan_prompt
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import run_rule_engine

# In-memory хранилище статусов задач (MVP)
generation_tasks: dict[str, dict] = {}

TASK_TTL_MINUTES = 5


def _compute_prompt_hash(messages: list[dict]) -> str:
    """Вычисляет SHA-256 хэш промпта для воспроизводимости."""
    import json
    prompt_str = json.dumps(messages, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(prompt_str.encode()).hexdigest()


def generate_plan_task(client_id: int, task_id: str, db_session_factory) -> None:
    """
    Фоновая задача: полный цикл генерации плана.
    """
    db = db_session_factory()
    try:
        # Добавляем created_at при создании задачи
        generation_tasks[task_id] = {
            "status": "processing",
            "progress": "Анализ профиля и Retrieval...",
            "created_at": datetime.utcnow().isoformat()
        }

        client = db.query(User).filter(User.id == client_id).first()
        if not client:
            generation_tasks[task_id] = {
                "status": "failed",
                "error": "Клиент не найден",
                "created_at": generation_tasks[task_id]["created_at"]
            }
            return

        # 1. Retrieval (теперь возвращает и ID упражнений)
        allowed_exercises, retrieved_ids = get_best_exercises_for_client(client, db)
        generation_tasks[task_id]["progress"] = "Генерация плана ИИ-агентом..."

        # 2. Формирование промпта
        client_profile = {
            "fitness_level": client.fitness_level,
            "extracted_limitations": client.extracted_limitations,
            "additional_sport": client.additional_sport,
            "additional_sport_intensity": client.additional_sport_intensity,
        }

        messages = [
            {"role": "system", "content": PLAN_SYSTEM_PROMPT},
            {"role": "user", "content": build_plan_prompt(
                client_profile=client_profile,
                allowed_exercises=allowed_exercises,
                weekly_sessions=client.weekly_sessions or 3,
            )}
        ]

        # Вычисляем хэш промпта для аудита
        prompt_hash = _compute_prompt_hash(messages)

        generation_tasks[task_id]["progress"] = "Ожидание ответа от локальной LLM..."

        plan_data = structured_chat(
            model=settings.main_model,
            messages=messages,
            response_format=WeeklyPlanDraft.model_json_schema(),
        )

        draft = WeeklyPlanDraft(**plan_data)

        # 3. Rule Engine
        generation_tasks[task_id]["progress"] = "Проверка Rule Engine..."
        warnings = run_rule_engine(draft, client, db)
        draft.warnings = warnings

        # 4. Сохранение плана в БД
        generation_tasks[task_id]["progress"] = "Сохранение черновика в базу..."

        today = datetime.utcnow()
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
        db.flush()  # Получаем ID плана без коммита

        # 5. СОЗДАЁМ AUDIT-ЛОГ с исходным черновиком
        audit_log = PlanGenerationLog(
            plan_id=new_plan.id,
            model_version=settings.main_model,
            prompt_hash=prompt_hash,
            retrieved_exercise_ids=retrieved_ids,
            warnings=warnings,
            draft_data=draft.model_dump(),
            approved_data=None,
            diff_stats=None,
        )
        db.add(audit_log)

        db.commit()

        generation_tasks[task_id] = {
            "status": "completed",
            "plan_id": new_plan.id,
            "progress": "Готово!",
            "created_at": generation_tasks[task_id]["created_at"]
        }

    except Exception as e:
        import traceback
        print(f"❌ Ошибка генерации плана:\n{traceback.format_exc()}")
        created_at = generation_tasks.get(task_id, {}).get("created_at", datetime.utcnow().isoformat())
        generation_tasks[task_id] = {
            "status": "failed",
            "error": f"{type(e).__name__}: {str(e)}",
            "created_at": created_at
        }
    finally:
        db.close()


def cleanup_old_tasks() -> int:
    """
    Удаляет задачи старше TTL.
    Вызывается периодически или при запросе статуса.
    Возвращает количество удалённых задач.
    """
    now = datetime.utcnow()
    tasks_to_remove = []

    for task_id, task_data in generation_tasks.items():
        created_at_str = task_data.get("created_at")
        if not created_at_str:
            continue

        try:
            created_at = datetime.fromisoformat(created_at_str)
            age_minutes = (now - created_at).total_seconds() / 60

            if age_minutes > TASK_TTL_MINUTES:
                tasks_to_remove.append(task_id)
        except (ValueError, TypeError):
            # Если не можем распарсить дату — помечаем для удаления
            tasks_to_remove.append(task_id)

    for task_id in tasks_to_remove:
        del generation_tasks[task_id]

    return len(tasks_to_remove)