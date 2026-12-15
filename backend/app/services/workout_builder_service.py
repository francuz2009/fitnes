# app/services/workout_builder_service.py
"""
Оркестратор генерации разовой тренировки.

Флоу:
  1. Retrieval по focus через веса (level/limitation/client).
  2. Fallback: если под focus мало упражнений (< FOCUS_GENERATION_THRESHOLD)
     → LLM генерирует список упражнений, они сохраняются с пометкой
     variant_context={'source': 'ai_generated'}, затем повторный retrieval.
     Retry по количеству: 5 → 3, если первая попытка обрывается (EOF JSON).
  3. LLM собирает тренировку из пула.
     Retry при дублях: одна повторная попытка с фидбеком,
     затем гарантированная дедупликация в коде.
  4. Санитизация reps (math.floor → 8-12) и exercise_name ((ID X) убирается).
  5. Rule engine + warnings.
"""
import hashlib
import logging
import re

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Exercise, User
from app.schemas import SingleWorkoutDraft, SingleWorkoutRequest
from app.schemas.workout import GeneratedExerciseList
from app.services.agent.llm_client import (
    EXERCISE_GENERATION_OPTIONS,
    PLAN_OPTIONS,
    structured_chat,
)
from app.services.agent.prompts import (
    PROMPT_VERSION,
    build_exercise_generation_prompt,
    build_workout_prompt,
)
from app.services.performance_service import get_last_performances_batch
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import run_workout_rule_engine

logger = logging.getLogger(__name__)

# Fallback включается, если в БД меньше этого числа упражнений под focus
FOCUS_GENERATION_THRESHOLD = 4

# Сколько раз LLM может «продублировать» упражнение, прежде чем мы дедуплицируем
MAX_DUP_RETRIES = 1

# Паттерн для отлова math.floor / формул в reps
_REPS_MATH_PATTERN = re.compile(
    r"(math\.|floor\(|ceil\(|round\(|int\(|=|[\*\+])",
    re.IGNORECASE,
)
# Извлечение «10-15» из строки
_REPS_NUM_RANGE = re.compile(r"(\d+)\s*[-–]\s*(\d+)")

# «(ID 4)» в конце названия — LLM иногда добавляет
_NAME_ID_RE = re.compile(r"\s*\(ID\s*\d+\)\s*$", re.IGNORECASE)


def _compute_prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


# ─── Санитизация reps ───────────────────────────────────────────────────────

def _sanitize_reps(reps: str | None) -> str | None:
    """
    Защита от math.floor(10-15) и других формул.
    Если нашли формулу — извлекаем числовой диапазон или ставим дефолт.
    """
    if not reps:
        return reps
    value = reps.strip()
    if not _REPS_MATH_PATTERN.search(value):
        return value

    m = _REPS_NUM_RANGE.search(value)
    if m:
        return f"{m.group(1)}-{m.group(2)}"

    # Не смогли извлечь — дефолт по смыслу
    return "8-12"


# ─── Санитизация exercise_name ──────────────────────────────────────────────

def _sanitize_exercise_name(name: str) -> str:
    """Убирает '(ID X)' из названия упражнения (LLM иногда добавляет)."""
    if not name:
        return name
    cleaned = _NAME_ID_RE.sub("", name).strip()
    return cleaned or name


# ─── Дедупликация и проверка ────────────────────────────────────────────────

def _has_duplicates(exercises: list) -> bool:
    ids = [ex.exercise_variant_id for ex in exercises]
    return len(ids) != len(set(ids))


def _deduplicate(exercises: list) -> list:
    """Удаляет повторные exercise_variant_id, оставляет первое вхождение."""
    seen: set[int] = set()
    out = []
    for ex in exercises:
        if ex.exercise_variant_id in seen:
            continue
        seen.add(ex.exercise_variant_id)
        out.append(ex)
    return out


def _sanitize_draft(draft: SingleWorkoutDraft) -> None:
    """Санитизация: reps (math.floor → 8-12), (ID X) в названиях."""
    for ex in draft.exercises:
        # 1. reps
        cleaned = _sanitize_reps(ex.reps)
        if cleaned != ex.reps:
            logger.info(
                "sanitize_reps: '%s' → '%s' (ex='%s')",
                ex.reps, cleaned, ex.exercise_name,
            )
            ex.reps = cleaned

        # 2. exercise_name
        cleaned_name = _sanitize_exercise_name(ex.exercise_name)
        if cleaned_name != ex.exercise_name:
            logger.info(
                "sanitize_name: '%s' → '%s'",
                ex.exercise_name, cleaned_name,
            )
            ex.exercise_name = cleaned_name


# ─── AI-генерация упражнений (fallback) ─────────────────────────────────────

def _ai_generate_exercises_for_focus(
    focus: str, db: Session, max_attempts: int = 2,
) -> list[Exercise]:
    """
    LLM генерирует упражнения под focus и сохраняет их как канонические
    с пометкой variant_context={'source': 'ai_generated', 'focus': focus}.

    Двойной retry по количеству:
      - попытка 1: 5 упражнений (основной запрос);
      - попытка 2 (при провале): 3 упражнения (короче → меньше шансов EOF).

    Идемпотентно: пропускает существующие по name (case-insensitive).
    Возвращает список СОЗДАННЫХ записей.
    """
    created: list[Exercise] = []

    for count in (5, 3):
        prompt = build_exercise_generation_prompt(focus, count=count)

        try:
            result: GeneratedExerciseList = structured_chat(
                prompt=prompt,
                model_cls=GeneratedExerciseList,
                model=settings.main_model,
                options=EXERCISE_GENERATION_OPTIONS,
                max_attempts=max_attempts,
            )
        except Exception as e:
            logger.warning(
                "ai_generate_exercises: focus=%s count=%d LLM failed: %s",
                focus, count, e,
            )
            continue

        if not result.exercises:
            logger.warning(
                "ai_generate_exercises: LLM вернула пустой список focus=%s count=%d",
                focus, count,
            )
            continue

        for gen in result.exercises:
            name_clean = _sanitize_exercise_name(gen.name.strip())
            existing = (
                db.query(Exercise)
                .filter(Exercise.name.ilike(name_clean))
                .first()
            )
            if existing:
                continue

            ex = Exercise(
                name=name_clean[:200],
                description=f"Сгенерировано ИИ для фокуса '{focus}'",
                primary_muscles=[m.lower()[:30] for m in gen.primary_muscles],
                movement_pattern=gen.movement_pattern,
                equipment=[e.lower()[:30] for e in gen.equipment],
                difficulty_level=gen.difficulty,
                contraindications=[],
                is_canonical=True,
                variant_context={
                    "source": "ai_generated",
                    "focus": focus,
                    "ai_model": settings.main_model,
                    "prompt_version": PROMPT_VERSION,
                },
            )
            db.add(ex)
            created.append(ex)

        if created:
            db.flush()
            logger.info(
                "ai_generate_exercises: focus=%s count=%d llm_returned=%d created=%d",
                focus, count, len(result.exercises), len(created),
            )
            return created

    logger.warning(
        "ai_generate_exercises: все попытки провалились focus=%s", focus,
    )
    return []

def _ensure_focus_coverage(
    client: User,
    focus: str,
    db: Session,
) -> tuple[list[dict], list[int], bool]:
    """
    Возвращает (allowed_exercises, retrieved_ids, is_fallback).

    is_fallback=True, если пришлось догенерировать упражнения через LLM.
    """
    # limit=60: даже для chest (~90 упражнений) — 60 * 25 = 1500 токенов + промпт.
    # LLM выбирает 5 из 60 — этого достаточно для разнообразия.
    allowed, retrieved = get_best_exercises_for_client(
        client, db, focus=focus, limit=60,
    )
    if len(allowed) >= FOCUS_GENERATION_THRESHOLD:
        return allowed, retrieved, False

    logger.info(
        "workout_builder: focus=%s has %d exercises (< threshold %d) — fallback to AI",
        focus, len(allowed), FOCUS_GENERATION_THRESHOLD,
    )

    created = _ai_generate_exercises_for_focus(focus, db)
    if not created:
        return allowed, retrieved, bool(allowed)

    db.commit()

    allowed2, retrieved2 = get_best_exercises_for_client(
        client, db, focus=focus, limit=60,
    )
    return allowed2, retrieved2, True

def generate_single_workout(
    client_id: int,
    request: SingleWorkoutRequest,
    db: Session,
) -> tuple[SingleWorkoutDraft, dict]:
    """
    Возвращает (draft, metadata).
    metadata: {prompt_hash, prompt_version, retrieved_ids, model, warnings, is_fallback}
    """
    client = db.query(User).filter(User.id == client_id).first()
    if not client:
        raise LookupError(f"client_id={client_id} not found")

    # 1. Retrieval с fallback на AI-генерацию
    allowed, retrieved_ids, is_fallback = _ensure_focus_coverage(
        client, request.focus, db,
    )
    if not allowed:
        raise ValueError(f"No exercises match focus='{request.focus}'")

    # 2. Последние веса (batch)
    ids = [e["id"] for e in allowed]
    perf = get_last_performances_batch(client.id, ids, db)
    for ex in allowed:
        p = perf.get(ex["id"])
        if p and p.get("weight_kg"):
            ex["last_weight_kg"] = p["weight_kg"]
            ex["last_reps"] = p.get("reps_done")

    # 3. Ограничиваем пул (LLM выбирает лучшее из ~2x)
    pool_size = max(request.exercise_count * 2, request.exercise_count + 3)
    prompt_exercises = allowed[:pool_size]

    client_profile = {
        "fitness_level": client.fitness_level,
        "extracted_limitations": client.extracted_limitations or [],
        "additional_sport": client.additional_sport,
        "additional_sport_intensity": client.additional_sport_intensity,
    }

    # 4. Промпт
    prompt = build_workout_prompt(
        client_profile=client_profile,
        allowed_exercises=prompt_exercises,
        request=request,
    )

    if is_fallback:
        prompt += (
            "\n\nПРИМЕЧАНИЕ: часть упражнений в списке только что сгенерирована "
            "как современные стандарты для этого фокуса. Используй их как обычно."
        )

    prompt_hash = _compute_prompt_hash(prompt)

    # 5. LLM с retry при дублях
    logger.info(
        "single_workout: client_id=%s focus=%s pool=%d fallback=%s",
        client.id, request.focus, len(prompt_exercises), is_fallback,
    )

    draft: SingleWorkoutDraft | None = None

    for dup_attempt in range(MAX_DUP_RETRIES + 1):
        current_prompt = prompt
        if dup_attempt > 0:
            current_prompt = (
                f"{prompt}\n\n"
                f"ВНИМАНИЕ: в прошлом ответе были ДУБЛИ упражнений. "
                f"Каждый exercise_variant_id — РОВНО ОДИН РАЗ. "
                f"Если упражнений не хватает — сократи количество, но не дублируй."
            )

        draft = structured_chat(
            prompt=current_prompt,
            model_cls=SingleWorkoutDraft,
            model=settings.main_model,
            options=PLAN_OPTIONS,
            max_attempts=2,
        )

        if not _has_duplicates(draft.exercises):
            break

        logger.warning(
            "single_workout: дубли после попытки %d: %s",
            dup_attempt + 1,
            [e.exercise_variant_id for e in draft.exercises],
        )

    # Гарантированная дедупликация, если retry не помог
    if _has_duplicates(draft.exercises):
        before = len(draft.exercises)
        draft.exercises = _deduplicate(draft.exercises)
        logger.warning(
            "single_workout: дедупликация %d → %d упражнений",
            before, len(draft.exercises),
        )

    # Санитизация reps и exercise_name
    _sanitize_draft(draft)

    # 6. Rule engine
    warnings = run_workout_rule_engine(draft, request, db)

    # 7. Дополнительные предупреждения от fallback
    if is_fallback:
        warnings.append(
            "⚠️ Часть упражнений была сгенерирована ИИ (в БД не хватало "
            f"упражнений для фокуса '{request.focus}'). Проверьте план "
            "перед утверждением — у новых упражнений нет данных о противопоказаниях."
        )
    if warnings:
        draft.warnings = list(draft.warnings or []) + warnings

    metadata = {
        "prompt_hash": prompt_hash,
        "prompt_version": PROMPT_VERSION,
        "retrieved_ids": retrieved_ids,
        "model": settings.main_model,
        "warnings": warnings,
        "is_fallback": is_fallback,
    }
    return draft, metadata