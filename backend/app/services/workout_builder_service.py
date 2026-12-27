"""Генерация разовой тренировки из каталога по правилам."""
import hashlib
import logging
import re

from sqlalchemy.orm import Session

from app.models import User
from app.schemas import SingleWorkoutDraft, SingleWorkoutRequest
from app.schemas.plans import SingleWorkoutExercise
from app.services.performance_service import get_last_performances_batch
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import has_limitation_conflict, run_workout_rule_engine
from app.services.slot_planner import RULES_ENGINE_VERSION, is_level_allowed
from app.services.split_templates import volume_for

logger = logging.getLogger(__name__)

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

def _select_offline_candidates(
    pool: list[dict], client_level: str | None, count: int,
) -> list[dict]:
    """Выбирает упражнения из каталога, сохраняя приоритеты retrieval."""
    candidates = [
        (index, ex) for index, ex in enumerate(pool)
        if is_level_allowed(ex, client_level)
    ]
    selected: list[dict] = []
    used_ids: set[int] = set()
    used_groups: set[str] = set()
    used_patterns: set[str] = set()
    while candidates and len(selected) < count:
        candidates = [(i, ex) for i, ex in candidates if ex["id"] not in used_ids]
        if not candidates:
            break
        _, best = min(candidates, key=lambda pair: (
            0 if set(pair[1].get("muscle_groups") or []) - used_groups else 1,
            0 if pair[1].get("movement_pattern") not in used_patterns else 1,
            pair[0],
        ))
        selected.append(best)
        used_ids.add(best["id"])
        used_groups.update(best.get("muscle_groups") or [])
        if best.get("movement_pattern"):
            used_patterns.add(best["movement_pattern"])
    return selected


def generate_single_workout(
    client_id: int,
    request: SingleWorkoutRequest,
    db: Session,
    *,
    excluded_ids: set[int] | None = None,
) -> tuple[SingleWorkoutDraft, dict]:
    """Создаёт тренировку из каталога без обращения к языковой модели."""
    client = db.query(User).filter(User.id == client_id).first()
    if not client:
        raise LookupError(f"client_id={client_id} not found")

    pool, retrieved_ids = get_best_exercises_for_client(
        client, db, focus=request.focus, limit=60,
    )
    pool = [
        ex for ex in pool
        if ex["id"] not in (excluded_ids or set())
        and not has_limitation_conflict(ex, client.extracted_limitations or [])
    ]
    selected = _select_offline_candidates(pool, client.fitness_level, request.exercise_count)
    if not selected:
        raise ValueError(f"No exercises match focus='{request.focus}' and client level")

    performances = get_last_performances_batch(client.id, [ex["id"] for ex in selected], db)
    exercises = []
    duration_seconds = 300
    for index, ex in enumerate(selected):
        kind = "main" if index < 2 else "secondary"
        rule = volume_for(client.fitness_level, kind)
        performance = performances.get(ex["id"]) or {}
        exercises.append(SingleWorkoutExercise(
            exercise_variant_id=ex["id"],
            exercise_name=ex["name"],
            sets=rule.sets,
            reps=rule.reps,
            rest_sec=rule.rest_sec,
            intensity_note=rule.intensity_note,
            rationale="Подобрано из каталога по фокусу, уровню и разнообразию.",
            weight_kg=performance.get("weight_kg"),
        ))
        duration_seconds += rule.sets * (45 + rule.rest_sec)

    draft = SingleWorkoutDraft(
        focus=request.focus,
        estimated_duration_min=(duration_seconds + 59) // 60,
        exercises=exercises,
        agent_notes="Подбор по правилам из каталога. План требует проверки тренером.",
    )
    warnings = run_workout_rule_engine(draft, request, db)
    draft.warnings = warnings
    return draft, {
        "prompt_hash": _compute_prompt_hash(draft.model_dump_json()),
        "prompt_version": RULES_ENGINE_VERSION,
        "retrieved_ids": retrieved_ids,
        "model": RULES_ENGINE_VERSION,
        "warnings": warnings,
        "is_fallback": False,
    }
