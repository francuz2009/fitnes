# app/services/plan_diff.py
"""
Сервис для вычисления разницы (diff) между черновиком ИИ и утверждённым планом.
Необходим для метрики качества и будущего сбора датасета для fine-tuning.
"""
from typing import Any

def compute_plan_diff(draft_data: dict, approved_data: dict) -> dict:
    """
    Сравнивает JSON-структуры draft_ai и approved плана.
    Возвращает структурированную статистику изменений.
    """
    diff_stats = {
        "total_exercises_in_draft": 0,
        "total_exercises_approved": 0,
        "exercises_removed": 0,
        "exercises_added": 0,
        "exercises_modified": 0,
        "modifications_details": []
    }

    draft_days = draft_data.get("days", [])
    approved_days = approved_data.get("days", [])

    # Собираем все упражнения из черновика по их variant_id для быстрого поиска
    draft_exercises_map = {}
    for day in draft_days:
        for ex in day.get("exercises", []):
            v_id = ex.get("exercise_variant_id")
            if v_id:
                draft_exercises_map[v_id] = ex
                diff_stats["total_exercises_in_draft"] += 1

    # Анализируем утверждённый план
    approved_variant_ids = set()
    for day in approved_days:
        for ex in day.get("exercises", []):
            v_id = ex.get("exercise_variant_id")
            if not v_id:
                continue

            approved_variant_ids.add(v_id)
            diff_stats["total_exercises_approved"] += 1

            if v_id in draft_exercises_map:
                # Упражнение было в черновике, проверяем, изменил ли его тренер
                draft_ex = draft_exercises_map[v_id]

                sets_changed = draft_ex.get("sets") != ex.get("sets")
                reps_changed = draft_ex.get("reps") != ex.get("reps")
                note_changed = draft_ex.get("intensity_note") != ex.get("intensity_note")

                if sets_changed or reps_changed or note_changed:
                    diff_stats["exercises_modified"] += 1
                    diff_stats["modifications_details"].append({
                        "exercise_id": v_id,
                        "exercise_name": ex.get("exercise_name"),
                        "changes": {
                            "sets": {"old": draft_ex.get("sets"), "new": ex.get("sets")} if sets_changed else None,
                            "reps": {"old": draft_ex.get("reps"), "new": ex.get("reps")} if reps_changed else None,
                            "intensity_note": {"old": draft_ex.get("intensity_note"), "new": ex.get("intensity_note")} if note_changed else None,
                        }
                    })
            else:
                # Тренер добавил новое упражнение, которого не было в черновике
                diff_stats["exercises_added"] += 1

    diff_stats["exercises_removed"] = len(draft_exercises_map) - (diff_stats["exercises_modified"] + (diff_stats["total_exercises_approved"] - diff_stats["exercises_added"]))
    # Корректировка, если формула выше дала отрицательное значение из-за логики подсчета
    if diff_stats["exercises_removed"] < 0:
        diff_stats["exercises_removed"] = max(0, len(draft_exercises_map) - len(approved_variant_ids.intersection(draft_exercises_map.keys())))

    total_changes = diff_stats["exercises_modified"] + diff_stats["exercises_added"] + diff_stats["exercises_removed"]
    base_count = max(1, diff_stats["total_exercises_in_draft"])
    diff_stats["change_percentage"] = round((total_changes / base_count) * 100, 2)

    return diff_stats