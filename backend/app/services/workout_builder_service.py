"""
Оркестратор генерации разовой тренировки.
Retrieval(focus) → LLM (structured) → lightweight rule check → возврат черновика.
"""
import hashlib
import logging

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import User
from app.schemas import SingleWorkoutDraft, SingleWorkoutRequest
from app.services.agent.llm_client import structured_chat, PLAN_OPTIONS
from app.services.agent.prompts import PROMPT_VERSION, build_workout_prompt
from app.services.performance_service import get_last_performances_batch
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import run_workout_rule_engine

logger = logging.getLogger(__name__)


def _compute_prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def generate_single_workout(
    client_id: int,
    request: SingleWorkoutRequest,
    db: Session,
) -> tuple[SingleWorkoutDraft, dict]:
    """
    Возвращает (draft, metadata).
    metadata: {prompt_hash, prompt_version, retrieved_ids, model, warnings}
    Каллер (роутер) сохраняет draft и пишет audit-лог.
    """
    client = db.query(User).filter(User.id == client_id).first()
    if not client:
        raise LookupError(f"client_id={client_id} not found")

    # 1. Retrieval с фокусом
    allowed, retrieved_ids = get_best_exercises_for_client(
        client, db, focus=request.focus,
    )
    if not allowed:
        raise ValueError(f"No exercises match focus='{request.focus}'")

    # 2. Обогащение последними весами (batch)
    ids = [e["id"] for e in allowed]
    perf = get_last_performances_batch(client.id, ids, db)
    for ex in allowed:
        p = perf.get(ex["id"])
        if p and p.get("weight_kg"):
            ex["last_weight_kg"] = p["weight_kg"]
            ex["last_reps"] = p.get("reps_done")

    # 3. Ограничиваем пул: LLM выбирает лучшее из ~2x
    pool_size = max(request.exercise_count * 2, request.exercise_count + 3)
    prompt_exercises = allowed[:pool_size]

    client_profile = {
        "fitness_level": client.fitness_level,
        "extracted_limitations": client.extracted_limitations or [],
        "additional_sport": client.additional_sport,
        "additional_sport_intensity": client.additional_sport_intensity,
    }

    prompt = build_workout_prompt(
        client_profile=client_profile,
        allowed_exercises=prompt_exercises,
        request=request,
    )
    prompt_hash = _compute_prompt_hash(prompt)

    # 4. LLM (structured output)
    logger.info(
        "single_workout: client_id=%s focus=%s pool=%d",
        client.id, request.focus, len(prompt_exercises),
    )
    draft: SingleWorkoutDraft = structured_chat(
        prompt=prompt,
        model_cls=SingleWorkoutDraft,
        model=settings.main_model,
        options=PLAN_OPTIONS,
        max_attempts=2,
    )

    # 5. Lightweight rules
    warnings = run_workout_rule_engine(draft, request, db)
    if warnings:
        draft.warnings = list(draft.warnings or []) + warnings

    metadata = {
        "prompt_hash": prompt_hash,
        "prompt_version": PROMPT_VERSION,
        "retrieved_ids": retrieved_ids,
        "model": settings.main_model,
        "warnings": warnings,
    }
    return draft, metadata