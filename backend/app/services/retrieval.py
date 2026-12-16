"""
Retrieval лучших вариантов упражнений для клиента.

Поддерживает:
- фильтр по фокусу (single workout);
- ограничение пула `limit` (week/month plan — иначе 880 упражнений в промпт);
- диверсификацию по мышцам (чтобы week plan видел push/pull/legs, а не 80 abs).

FOCUS_SYNONYMS — маппинг фокус → синонимы мышц (русские, английские
разговорные, анатомические из free-exercise-db).
"""
import logging
from collections import defaultdict

from sqlalchemy.orm import Session

from app.models import Exercise, ExerciseVariantWeight, User
from app.services.split_templates import DayFocus, muscle_groups_from_exercise

logger = logging.getLogger(__name__)

CLIENT_CONTEXT_WEIGHT = 0.5

# Максимум упражнений одного типа мышц в пуле для week/month плана.
# Иначе 880 упражнений → 24K токенов → exceeds context size.
DEFAULT_MAX_PER_MUSCLE = 8

# Срез пула под фокус дня: день «Грудь + трицепс» не должен
# видеть упражнения на ноги — иначе модель кладёт их в день по ошибке).
FOCUS_GROUPS_WEIGHT = 1.6
OTHER_GROUP_WEIGHT = 0.35


def _group_of(exercise: Exercise) -> list[str]:
    """
    Gross-группы упражнения. Первая группа — главная мышца (1 сет в объёме).

    primary_muscles содержит gross-группу первым элементом (см. group_exercises.py):
    оно всегда доминирует, а secondary_muscles из контекста добавляют
    0.5-группы для объёма.
    """
    context = exercise.variant_context or {}
    groups = muscle_groups_from_exercise(
        exercise.primary_muscles, context.get("secondary_muscles")
    )
    return groups or list(context.get("muscle_groups") or [])


def _group_index(exercises: list[Exercise]) -> dict[int, list[str]]:
    """Кэш главной группы: при 800+ упражнениях пересчёт на каждое сравнение
    тормозит сортировку и диверсификацию."""
    return {exercise.id: _group_of(exercise) for exercise in exercises}


def _primary_group(cache: dict[int, list[str]], exercise: Exercise) -> str:
    groups = cache.get(exercise.id)
    if groups is None:
        groups = _group_of(exercise)
        cache[exercise.id] = groups
    return groups[0] if groups else "_unknown"


def _matches_day_focus(exercise: Exercise, focus: DayFocus) -> bool:
    groups = set(_group_of(exercise))
    return bool(groups & set(focus.required_groups))


def _is_compound(exercise: Exercise) -> bool:
    return str(exercise.movement_pattern or "").lower() in (
        "squat", "hinge", "horizontal_push", "vertical_push",
        "horizontal_pull", "vertical_pull", "lunge", "carry",
    ) or str(exercise.movement_pattern or "").lower() == "compound"


def _slot_kinds(day_focus: DayFocus) -> set[str]:
    """Какие типы слотов (main/secondary/isolation) есть в дне.
    Базовые упражнения в такой день получают бонус при равном скоре."""
    return {slot.kind for slot in day_focus.slots}

# ─── Синонимы фокусов → мышцы ────────────────────────────────────────────────

FOCUS_SYNONYMS: dict[str, list[str]] = {
    "chest": [
        "chest", "грудь", "грудные",
        "pectorals", "pecs",
    ],
    "back": [
        "back", "спина", "спинные",
        "lats", "traps", "rhomboids",
        "middle back", "lower back",
        "широчайшие", "середина спины", "поясница",
    ],
    "legs": [
        "legs", "ноги",
        "quadriceps", "quads",
        "hamstrings", "glutes", "calves",
        "adductors", "abductors",
        "квадрицепс", "бицепс бедра",
        "ягодицы", "голень",
        "бедра", "приводящие", "отводящие",
    ],
    "shoulders": [
        "shoulders", "плечи",
        "delts", "deltoids",
        "дельты",
    ],
    "arms": [
        "arms", "руки",
        "biceps", "triceps", "forearms",
        "бицепс", "трицепс", "предплечье",
    ],
    "core": [
        "core", "пресс", "кор",
        "abs", "abdominals", "abdominal",
        "obliques", "косые",
        "lower back", "поясница",
    ],
    "full_body": ["full_body", "all", "все", "всё тело"],
}


def _matches_focus(exercise: Exercise, focus: str) -> bool:
    f = (focus or "").lower().strip()
    if not f:
        return True
    if f in {"full_body", "all", "все", "всё тело"}:
        return True

    synonyms = FOCUS_SYNONYMS.get(f, [f])
    muscles = [m.lower() for m in (exercise.primary_muscles or [])]
    pattern = (exercise.movement_pattern or "").lower()

    for syn in synonyms:
        for m in muscles:
            if syn in m or m in syn:
                return True
        if pattern and (syn in pattern or pattern in syn):
            return True
    return False


def _diversify_by_muscle(
    scored: list[tuple[float, int, Exercise]],
    max_per_muscle: int = DEFAULT_MAX_PER_MUSCLE,
    group_cache: dict[int, list[str]] | None = None,
) -> list[tuple[float, int, Exercise]]:
    """
    Оставляет не более max_per_muscle упражнений на каждый первичный тип мышц.
    Порядок (score DESC) сохраняется.

    Ключ группировки — primary_muscles[0] (lower). Если пусто — "_unknown".
    """
    if not scored:
        return scored

    cache = group_cache if group_cache is not None else _group_index([item[2] for item in scored])
    by_muscle: dict[str, list[tuple[float, int, Exercise]]] = defaultdict(list)
    for item in scored:
        _, _, ex = item
        by_muscle[_primary_group(cache, ex)].append(item)

    keep_ids: set[int] = set()
    for items in by_muscle.values():
        for _, _, ex in items[:max_per_muscle]:
            keep_ids.add(ex.id)

    return [item for item in scored if item[2].id in keep_ids]


def get_best_exercises_for_client(
    client: User,
    db: Session,
    focus: str | None = None,
    limit: int | None = None,
    max_per_muscle: int = DEFAULT_MAX_PER_MUSCLE,
    day_focus: DayFocus | None = None,
) -> tuple[list[dict], list[int]]:
    """
    Retrieval: выбирает лучший вариант упражнения для каждого канона.

    Параметры:
      - focus: фильтр по фокусу (chest/back/legs/...). None — все упражнения.
      - limit: максимум упражнений в пуле. Для week/month плана — ОБЯЗАТЕЛЬНО
        указывать (иначе 880 упражнений разорвут контекст LLM).
      - max_per_muscle: при отсутствии focus — не более N упражнений
        на каждый тип мышц (диверсификация пула).

    Возвращает (allowed, retrieved_ids).
    """
    limitations = client.extracted_limitations or []

    # 1. Один запрос — все упражнения
    # Исключаем карантинные записи (битые названия / непроверенный AI-импорт):
    # их смысл нельзя проверить, а разметка групп бывает ложной.
    all_exercises: list[Exercise] = (
        db.query(Exercise)
        .filter(Exercise.plan_eligible.isnot(False))
        .order_by(Exercise.id)
        .all()
    )

    # 2. Контексты
    context_keys: list[str] = []
    if client.fitness_level:
        context_keys.append(f"level:{client.fitness_level}")
    for lim in limitations:
        context_keys.append(f"limitation:{lim}")
    context_keys.append(f"client:{client.id}")

    # 3. Один запрос — веса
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

    # 4. canonical → [варианты + canonical]
    canonicals = [e for e in all_exercises if e.is_canonical]
    variants_by_canonical: dict[int, list[Exercise]] = {c.id: [c] for c in canonicals}
    for e in all_exercises:
        if not e.is_canonical and e.canonical_exercise_id:
            variants_by_canonical.setdefault(e.canonical_exercise_id, []).append(e)

    # 5. Скоринг
    scored: list[tuple[float, int, Exercise]] = []
    skipped_contraindicated = 0
    skipped_no_variants = 0
    skipped_focus = 0

    for canon in canonicals:
        candidates: list[tuple[float, int, Exercise]] = []

        for variant in variants_by_canonical.get(canon.id, []):
            if focus and not (
                _matches_focus(variant, focus) or _matches_focus(canon, focus)
            ):
                skipped_focus += 1
                continue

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
        # score берём из best (он уже вычислен)
        best_score = next(
            (s for s, _, v in candidates if v.id == best.id), 0.0
        )
        scored.append((best_score, canon.id, best))

    # 6. Сортировка по score DESC (детерминированный tie-break: id ASC)
    scored.sort(key=lambda t: (-t[0], t[1]))

    # 7. Диверсификация — только для focus-less запросов (week/month plan)
    if not focus and limit is not None:
        before = len(scored)
        scored = _diversify_by_muscle(scored, max_per_muscle=max_per_muscle)
        logger.info(
            "retrieval: diversified %d → %d (max_per_muscle=%d)",
            before, len(scored), max_per_muscle,
        )

    # 7.5. Срез под фокус дня: упражнения нужных групп получают приоритет,
    # остальные остаются в пуле внизу (для разнообразия и замены тренером),
    # но не вытесняют профильные и не уходят в обрезку по limit.
    if day_focus is not None:
        required = set(day_focus.required_groups)
        optional = set(day_focus.optional_groups)
        wants_compound = "main" in _slot_kinds(day_focus)
        rescored: list[tuple[float, int, Exercise]] = []
        matching = 0
        for score, canon_id, exercise in scored:
            groups = set(_group_of(exercise))
            if groups & required:
                factor = FOCUS_GROUPS_WEIGHT
                matching += 1
            elif groups & optional:
                factor = 1.0
            else:
                factor = OTHER_GROUP_WEIGHT
            if wants_compound and _is_compound(exercise):
                factor *= 1.1
            rescored.append((score * factor, canon_id, exercise))
        rescored.sort(key=lambda t: (-t[0], t[1]))
        scored = rescored
        logger.info(
            "retrieval: day_focus=%s required=%s matching=%d pool=%d",
            day_focus.key, sorted(required), matching, len(scored),
        )

    # 8. Обрезка по limit
    if limit is not None and len(scored) > limit:
        logger.info(
            "retrieval: capping %d → %d (limit=%d)",
            len(scored), limit, limit,
        )
        scored = scored[:limit]

    # 9. В dict для промпта
    allowed: list[dict] = []
    retrieved_ids: list[int] = []
    for _, _, best in scored:
        allowed.append({
            "id": best.id,
            "name": best.name,
            "primary_muscles": best.primary_muscles,
            "equipment": best.equipment or [],
            "movement_pattern": best.movement_pattern,
            "difficulty_level": best.difficulty_level,
            "contraindications": best.contraindications or [],
            # Gross-группы: нужны промпту (подпись группы) и rule engine.
            "muscle_groups": _group_of(best),
            # Провенанс упражнения: планёр отдаёт приоритет проверенным записям.
            "source": (best.variant_context or {}).get("source"),
            "original_name_en": (best.variant_context or {}).get("original_name_en"),
        })
        retrieved_ids.append(best.id)

    # 10. Гарантированное покрытие дня: даже если limit мал, в пуле должны быть
    # упражнения на КАЖДУЮ обязательную группу дня — иначе агент не сможет
    # выполнить скелет сплита (ТЗ 9: покрытие retrieval ≥ 90% профилей).
    if day_focus is not None:
        required = set(day_focus.required_groups)
        present = set()
        for item in allowed:
            present.update(item["muscle_groups"])
        missing = required - present
        if missing:
            covered = list(allowed)
            covered_ids = set(retrieved_ids)
            for group in missing:
                candidate = next(
                    (
                        best for _, _, best in scored
                        if best.id not in covered_ids and group in _group_of(best)
                    ),
                    None,
                )
                if candidate is not None:
                    covered.append({
                        "id": candidate.id,
                        "name": candidate.name,
                        "primary_muscles": candidate.primary_muscles,
                        "equipment": candidate.equipment or [],
                        "movement_pattern": candidate.movement_pattern,
                        "difficulty_level": candidate.difficulty_level,
                        "contraindications": candidate.contraindications or [],
                        "muscle_groups": _group_of(candidate),
                        "source": (candidate.variant_context or {}).get("source"),
                        "original_name_en": (candidate.variant_context or {}).get("original_name_en"),
                    })
                    retrieved_ids.append(candidate.id)
                    covered_ids.add(candidate.id)
            allowed = covered
            logger.warning(
                "retrieval: day_focus=%s без покрытия групп %s — добавлены упражнения из пула",
                day_focus.key, sorted(missing),
            )

    logger.info(
        "retrieval: client_id=%s focus=%s canonicals=%d allowed=%d "
        "skipped_focus=%d skipped_contra=%d skipped_empty=%d",
        client.id, focus, len(canonicals), len(allowed),
        skipped_focus, skipped_contraindicated, skipped_no_variants,
    )
    return allowed, retrieved_ids
