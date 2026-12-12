# app/services/plan_service.py
"""
Оркестратор генерации плана: Retrieval → LLM → Rule Engine → Save.
"""
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models import User, WeeklyPlan
from app.schemas import WeeklyPlanDraft
from app.core.config import settings
from app.services.agent.llm_client import structured_chat
from app.services.agent.prompts import PLAN_SYSTEM_PROMPT, build_plan_prompt
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import run_rule_engine

# In-memory хранилище статусов задач (MVP)
generation_tasks: dict[str, dict] = {}

def generate_plan_task(client_id: int, task_id: str, db_session_factory) -> None:
    db = db_session_factory()
    try:
        generation_tasks[task_id] = {
            "status": "processing",
            "progress": "Анализ профиля и Retrieval..."
        }

        client = db.query(User).filter(User.id == client_id).first()
        if not client:
            generation_tasks[task_id] = {"status": "failed", "error": "Клиент не найден"}
            return

        # 1. Retrieval
        allowed_exercises = get_best_exercises_for_client(client, db)
        generation_tasks[task_id] = {"progress": "Генерация плана ИИ-агентом..."}

        # 2. Формирование промпта и вызов LLM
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

        generation_tasks[task_id] = {"progress": "Ожидание ответа от локальной LLM..."}

        plan_data = structured_chat(
            model=settings.main_model,
            messages=messages,
            response_format=WeeklyPlanDraft.model_json_schema(),
        )

        draft = WeeklyPlanDraft(**plan_data)

        # 3. Rule Engine
        generation_tasks[task_id] = {"progress": "Проверка Rule Engine..."}
        warnings = run_rule_engine(draft, client, db)
        draft.warnings = warnings

        # 4. Сохранение в БД
        generation_tasks[task_id] = {"progress": "Сохранение черновика в базу..."}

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
        db.commit()

        generation_tasks[task_id] = {
            "status": "completed",
            "plan_id": new_plan.id,
            "progress": "Готово!"
        }

    except Exception as e:
        import traceback
        print(f"❌ Ошибка генерации плана:\n{traceback.format_exc()}")
        generation_tasks[task_id] = {
            "status": "failed",
            "error": f"{type(e).__name__}: {str(e)}"
        }
    finally:
        db.close()