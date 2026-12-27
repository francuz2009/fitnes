"""Модуль раскладки скелета по упражнениям (SLOT-планер).

Без LLM: детерминированный выбор упражнений под слоты дней сплита.

Почему так: локальная qwen2.5:3b на контексте 4–6K токенов не держит
индексацию id в пуле и возвращает одно и то же упражнение во всех днях.
Планирование раскладки — детерминированная задача (группа/паттерн/уровень),
её решает Python; LLM остаётся генерация текстовых полей (rationale,
intensity_note), что для 3B модели решается стабильно.

ТЗ 3.3: число дней <= weekly_sessions, ff rule engine проверяет результат.
"""

from __future__ import annotations

import logging
import random
from typing import Iterable

logger = logging.getLogger(__name__)

# Поттерны, допустимые для «главного» слота группы: база движения.
_MAIN_PATTERN_BY_GROUP: dict[str, tuple[str, ...]] = {
    "legs": ("squat", "hinge", "lunge", "squat", "calf_raise"),
    "glutes": ("hinge", "squat", "lunge", "isolation"),
    "chest": ("horizontal_push", "fly", "horizontal_push"),
    "back": ("vertical_pull", "horizontal_pull", "vertical_pull"),
    "shoulders": ("vertical_push", "horizontal_push", "fly", "isolation"),
    "biceps": ("curl", "horizontal_pull", "vertical_pull"),
    "triceps": ("extension", "horizontal_push", "vertical_push"),
    "abs": ("crunch", "plank", "isolation", "rotation"),
    "forearms": ("curl", "isolation", "carry"),
}

_ISOLATION_PATTERNS = {"fly", "curl", "extension", "leg_raise", "calf_raise", "crunch", "plank", "rotation", "isolation"}

# Паттерны, которые в одном дне не повторяются (иначе это дубль нагрузки).
_CATEGORY_BY_PATTERN: dict[str, str] = {
    "squat": "squat", "leg_raise": "isolation", "calf_raise": "calf",
    "hinge": "hinge", "lunge": "lunge",
    "horizontal_push": "push", "vertical_push": "push", "fly": "fly",
    "horizontal_pull": "pull", "vertical_pull": "pull",
    "curl": "curl", "extension": "extension",
    "crunch": "core", "plank": "core", "rotation": "core",
    "shrug": "shrug", "carry": "carry",
}

_LEVEL_RANK = {"beginner": 0, "intermediate": 1, "advanced": 2}
RULES_ENGINE_VERSION = "rules-v1"


def _category(pattern: str | None) -> str:
    return _CATEGORY_BY_PATTERN.get(str(pattern or "").lower(), "isolation")


def _rank(level: str | None) -> int:
    return _LEVEL_RANK.get(str(level or "intermediate").lower(), 1)


def is_level_allowed(ex: dict, client_level: str | None, max_rank: int | None = None) -> bool:
    """Проверяет допустимый уровень упражнения с учётом лимита программы."""
    if max_rank is None:
        max_rank = min(_rank(client_level) + 1, 2)
    level = str(ex.get("difficulty_level") or "intermediate").lower()
    return _rank(level) <= max_rank


def _signature(ex: dict) -> str:
    return " ".join(str(ex.get("name") or "").lower().split())


class _SlotView:
    """Слот для параметров объёма: группа + роль (main/secondary/isolation)."""

    def __init__(self, muscle: str, kind: str):
        self.muscle = muscle
        self.kind = kind


def _isolation_schedule(day, groups: list[str], iso_count: int) -> list[tuple[str, str]]:
    """
    Добивка дня изоляцией: группы optional/отстающие, потом повтор обязательной
    группы (второе упражнение на неё — например, трицепс после жима).
    """
    candidates: list[str] = list(day.optional_groups) + list(groups)
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for group in candidates:
        if len(out) >= iso_count:
            break
        if group in seen and len(out) < iso_count:
            # повтор группы допустим только как второе упражнение на неё
            out.append((group, "isolation"))
            continue
        seen.add(group)
        out.append((group, "isolation"))
    return out


def plan_week(
    days: list,
    pool: list[dict],
    client_level: str | None = None,
    settings: object | None = None,
    base_count: int = 3,
    iso_count: int = 2,
    seed: int | None = None,
) -> tuple[list[dict], list[str]] | None:
    """
    Раскладывает пул упражнений по слотам дней.

    Возвращает (days_plan, warnings) где days_plan — список словарей:
        {"day_of_week": int, "focus": str, "items": [{"exercise": dict, "slot": ExerciseSlot}]}
    Возвращает None, если раскладка невозможна (недостаточно упражнений).
    """
    # Флаги поведения (tox static analysis: без импорта Settings).
    allow_cross_day_same_group = getattr(settings, "allow_same_group_across_days", False)
    max_level = getattr(settings, "max_level_rank", None)

    weeks = _weekdays(len(days))
    available = [ex for ex in pool if is_level_allowed(ex, client_level, max_level)]
    if not available:
        return None
    # Стабильная сортировка с перемешиванием: разнообразие недель.
    rng = random.Random(seed if seed is not None else getattr(settings, "seed", 0) or 0)
    available.sort(key=lambda ex: ex["id"])
    available = list(available)
    rng.shuffle(available)

    warnings: list[str] = []
    used_ids: set[int] = set()
    used_signatures: set[str] = set()
    used_per_group: dict[str, int] = {}
    # Роли (группа + паттерн) уже использованные за неделю: одно и то же
    # упражнение не должно повторяться в другой день «другой единицей».
    week_roles: set[tuple[str, str]] = set()
    week_plan: list[dict] = []

    for index, day in enumerate(days):
        weekday = weeks[index]
        entries: list[dict] = []
        used_categories = set()
        groups_this_day: set[str] = set()
        day_ids: set[int] = set()
        day_signatures: set[str] = set()

        groups = list(day.required_groups)
        if not groups:
            groups = []
            for slot in day.slots:
                if slot.muscle not in groups:
                    groups.append(slot.muscle)
        if day.slots:
            schedule = [(slot.muscle, slot.kind) for slot in day.slots]
        else:
            main_count = min(len(groups), base_count)
            schedule = [(groups[i], "main") for i in range(main_count)]
            schedule += [(groups[i], "secondary") for i in range(main_count, len(groups))]
            schedule += _isolation_schedule(day, groups, iso_count)

        for group, kind in schedule:
            candidate = _pick(
                available, group, kind, used_ids, used_signatures,
                used_categories, used_per_group,
                allow_repeat_in_day=allow_cross_day_same_group,
                chosen=[entry["exercise"] for entry in entries],
                week_roles=week_roles,
            )
            if candidate is None:
                # Повтор упражнения в другой день допустим, если каталог ограничен.
                candidate = _pick(
                    available, group, kind, day_ids, day_signatures,
                    used_categories, used_per_group, allow_cross_day_same_group,
                    chosen=[entry["exercise"] for entry in entries], week_roles=week_roles,
                )
            if candidate is None:
                warnings.append(
                    f"«{day.label}»: нет подходящего упражнения на "
                    f"{GROUP_LABELS.get(group, group)} — добавит тренер."
                )
                continue
            used_ids.add(candidate["id"])
            used_signatures.add(_signature(candidate))
            day_ids.add(candidate["id"])
            day_signatures.add(_signature(candidate))
            used_per_group[group] = used_per_group.get(group, 0) + 1
            from app.services.similarity import fine_role_key
            week_roles.add(fine_role_key(candidate))
            groups_this_day.add(group)
            used_categories.add(_category(candidate.get("movement_pattern")))
            entries.append({
                "exercise": candidate,
                "slot": _SlotView(group, kind),
                "group": group,
                "kind": kind,
            })

        week_plan.append({
            "day_of_week": weekday,
            "day_index": index,
            "focus": day.label,
            "label": day.label,
            "required_groups": list(day.required_groups),
            "items": entries,
        })
        if not entries:
            warnings.append(f"День «{day.label}» остался пуст: нет упражнений.")
    if not week_plan or not any(day["items"] for day in week_plan):
        return None
    return week_plan, warnings


def _pick(
    available: list[dict],
    group: str,
    kind: str,
    used_ids: set[int],
    used_signatures: set[str],
    used_categories: set[str],
    used_per_group: dict[str, int],
    allow_repeat_in_day: bool,
    chosen: list[dict] | None = None,
    week_roles: set[tuple[str, str]] | None = None,
) -> dict | None:
    """Лучший свободный кандидат под слот: группа + «роль» без дублей.

    Три уровня отбора, от строгого к мягкому:
      1) не используется и НЕ дублирует роль упражнения дня;
      2) не используется и не повторяет паттерн в дне;
      3) любой свободный из группы (повтор паттерна допустим).
    """
    from app.services.similarity import fine_role_key, same_role

    chosen = chosen or []
    week_roles = week_roles or set()

    def score(ex: dict) -> tuple:
        pattern = str(ex.get("movement_pattern") or "").lower()
        category = _category(pattern)
        preferred = _MAIN_PATTERN_BY_GROUP.get(group, ()) if kind == "main" else ()
        pattern_rank = preferred.index(pattern) if pattern in preferred else len(preferred)
        return (
            0 if kind != "isolation" or pattern in _ISOLATION_PATTERNS else 1,
            pattern_rank,
            1 if category in used_categories else 0,   # сначала новый паттерн
            0 if (ex.get("source") or "") != "ai_generated" else 1,  # проверенные раньше
            0 if ex.get("equipment") else 1,           # с известным инвентарём
            _rank(ex.get("difficulty_level")),         # сначала проще
            _signature(ex),                            # стабильность
            ex["id"],
        )

    def free(ex: dict) -> bool:
        return (
            ex["id"] not in used_ids
            and _signature(ex) not in used_signatures
            and (ex.get("muscle_groups") or [None])[0] == group
        )

    def day_safe(ex: dict) -> bool:
        """Инвариант плана дня: новый паттерн и «другая роль» в дне."""
        if not allow_repeat_in_day and _category(ex.get("movement_pattern")) in used_categories:
            return False
        if any(same_role(ex, other) for other in chosen):
            return False
        return True

    # Правило плана: базовое/второе движение не должно повторять роль
    # в разных днях недели (жим штанги + жим гантелей во втором дне = дубль).
    # Ослабляем строгость поэтапно ВНУТРИ одного слота:
    #   1) свободное упражнение, роль не в дне и не в неделе;
    #   2) свободное, роль не в дне (неделя — допускаем повтор базового движения);
    #   3) любое свободное из группы (лучше упражнение, чем пустой слот).
    def week_safe(ex: dict) -> bool:
        return fine_role_key(ex) not in week_roles

    tiers = (
        lambda ex: day_safe(ex) and week_safe(ex) and kind != "isolation",
        lambda ex: day_safe(ex),
        lambda ex: True,
    )
    for tier in tiers:
        candidates = [ex for ex in available if free(ex) and tier(ex)]
        if candidates:
            candidates.sort(key=score)
            return candidates[0]
    return None


# Дни недели по числу тренировок: Пн-Ср-Пт и т. д. (метка без номера, как в плане).
WEEKDAYS_BY_SESSIONS: dict[int, list[int]] = {
    2: [1, 4],
    3: [1, 3, 5],
    4: [1, 2, 4, 5],
    5: [1, 2, 3, 5, 6],
    6: [1, 2, 3, 4, 5, 6],
    7: [1, 2, 3, 4, 5, 6, 7],
}


def _weekdays(sessions: int) -> list[int]:
    if sessions in WEEKDAYS_BY_SESSIONS:
        return WEEKDAYS_BY_SESSIONS[sessions]
    if sessions <= 2:
        return WEEKDAYS_BY_SESSIONS[2][:max(1, sessions)]
    return WEEKDAYS_BY_SESSIONS.get(min(7, max(2, sessions)), [1, 3, 5])


# Человекочитаемые названия групп для предупреждений.
GROUP_LABELS = {
    "chest": "Грудь",
    "back": "Спина",
    "shoulders": "Плечи",
    "legs": "Ноги",
    "glutes": "Ягодицы",
    "biceps": "Бицепс",
    "triceps": "Трицепс",
    "forearms": "Предплечья",
    "abs": "Пресс",
    "cardio": "Кардио",
}
