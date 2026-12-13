"""
Retrieval лучших вариантов упражнений для клиента.
Поддерживает опциональный фильтр по фокусу (для разовых тренировок).

"""
import logging
from sqlalchemy.orm import Session

from app.models import Exercise, ExerciseVariantWeight, User

logger = logging.getLogger(__name__)

CLIENT_CONTEXT_WEIGHT = 0.5


def _matches_focus(exercise: Exercise, focus: str) -> bool:
    """True, если упражнение попадает в фокус (по мышцам или паттерну)."""
    f = focus.lower().strip()
    if f in {"full_body", "all", "все"}:
        return True

    for m in (exercise.primary_muscles or []):
        m_l = m.lower()
        if f in m_l or m_l in f:
            return True

    mp = (exercise.movement_pattern or "").lower()
    if mp and (f in mp or mp in f):
        return True

    return False


def get_best_exercises_for_client(
    client: User,
    db: Session,
    focus: str | None = None,
) -> tuple[list[dict], list[int]]:
    limitations = client.extracted_limitations or []

    # 1. Один запрос — все упражнения
    all_exercises: list[Exercise] = db.query(Exercise).order_by(Exercise.id).all()

    # 2. Контексты
    context_keys: list[str] = []
    if client.fitness_level:
        context_keys.append(f"level:{client.fitness_level}")
    for lim in limitations:
        context_keys.append(f"limitation:{lim}")
    context_keys.append(f"client:{client.id}")

    # 3. Один запрос — все веса нужных контекстов
    variant_ids = [e.id for e in all_exercises]
    weights_by_variant: dict[int, dict[str, float]] = {}
    if variant_ids and context_keys:
        rows = (
            db.query(ExerciseVariantWeight)
            .filter(
                ExerciseVariantWeight.variant_id.in_(variant_ids),
                ExerciseVariantWeight.context_key.in_(context_keys),
            )
            .all()
        )
        for row in rows:
            weights_by_variant.setdefault(row.variant_id, {})[row.context_key] = row.weight

    # 4. Группировка canonical → [варианты + canonical]
    canonicals = [e for e in all_exercises if e.is_canonical]
    variants_by_canonical: dict[int, list[Exercise]] = {c.id: [c] for c in canonicals}
    for e in all_exercises:
        if not e.is_canonical and e.canonical_exercise_id:
            variants_by_canonical.setdefault(e.canonical_exercise_id, []).append(e)

    # 5. Скоринг
    allowed: list[dict] = []
    retrieved_ids: list[int] = []
    skipped_contraindicated = 0
    skipped_no_variants = 0
    skipped_focus = 0

    for canon in canonicals:
        candidates: list[tuple[float, int, Exercise]] = []

        for variant in variants_by_canonical.get(canon.id, []):
            # filter focus (по самому варианту или канонике)
            if focus and not (
                _matches_focus(variant, focus) or _matches_focus(canon, focus)
            ):
                skipped_focus += 1
                continue

            # противопоказания
            if variant.contraindications and any(
                lim in variant.contraindications for lim in limitations
            ):
                skipped_contraindicated += 1
                continue

            ctx = weights_by_variant.get(variant.id, {})
            score = 0.0
            if client.fitness_level:
                score += ctx.get(f"level:{client.fitness_level}", 0.0)
            for lim in limitations:
                score += ctx.get(f"limitation:{lim}", 0.0)
            score += ctx.get(f"client:{client.id}", 0.0) * CLIENT_CONTEXT_WEIGHT

            is_canonical = 1 if variant.id == canon.id else 0
            candidates.append((score, is_canonical, variant))

        if not candidates:
            skipped_no_variants += 1
            continue

        _, _, best = max(candidates, key=lambda t: (t[0], t[1], -t[2].id))
        allowed.append({
            "id": best.id,
            "name": best.name,
            "primary_muscles": best.primary_muscles,
            "equipment": best.equipment or [],
            "movement_pattern": best.movement_pattern,
            "difficulty_level": best.difficulty_level,
        })
        retrieved_ids.append(best.id)

    logger.info(
        "retrieval: client_id=%s focus=%s canonicals=%d allowed=%d "
        "skipped_focus=%d skipped_contra=%d skipped_empty=%d",
        client.id, focus, len(canonicals), len(allowed),
        skipped_focus, skipped_contraindicated, skipped_no_variants,
    )
    return allowed, retrieved_ids