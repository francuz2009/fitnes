"""
Diff между черновиком ИИ и финальным планом тренера.
Ключ: (day_of_week, exercise_variant_id) — чтобы корректно считать
удаления/добавления даже если упражнение повторяется в разных днях.
"""
from typing import Any

_CHANGE_FIELDS = ("sets", "reps", "intensity_note", "weight_kg")


def _collect(data: dict) -> dict[tuple[int, int], dict]:
    out: dict[tuple[int, int], dict] = {}
    for day in (data.get("days") or []):
        dow = day.get("day_of_week")
        for ex in (day.get("exercises") or []):
            v_id = ex.get("exercise_variant_id")
            if v_id is None or dow is None:
                continue
            out[(dow, v_id)] = ex
    return out


def compute_plan_diff(draft_data: dict, approved_data: dict) -> dict:
    draft_map = _collect(draft_data or {})
    approved_map = _collect(approved_data or {})

    draft_keys = set(draft_map.keys())
    approved_keys = set(approved_map.keys())

    removed_keys = draft_keys - approved_keys
    added_keys = approved_keys - draft_keys
    common_keys = draft_keys & approved_keys

    modifications: list[dict] = []
    for key in common_keys:
        d = draft_map[key]
        a = approved_map[key]
        changes = {}
        for field in _CHANGE_FIELDS:
            if d.get(field) != a.get(field):
                changes[field] = {"old": d.get(field), "new": a.get(field)}
        if changes:
            modifications.append({
                "day_of_week": key[0],
                "exercise_variant_id": key[1],
                "exercise_name": a.get("exercise_name"),
                "changes": changes,
            })

    total_changes = len(removed_keys) + len(added_keys) + len(modifications)
    base = max(1, len(draft_keys))
    change_percentage = round(total_changes / base * 100, 2)

    return {
        "total_exercises_in_draft": len(draft_keys),
        "total_exercises_approved": len(approved_keys),
        "exercises_removed": len(removed_keys),
        "exercises_added": len(added_keys),
        "exercises_modified": len(modifications),
        "removed_details": [
            {
                "day_of_week": k[0],
                "exercise_variant_id": k[1],
                "exercise_name": draft_map[k].get("exercise_name"),
            }
            for k in sorted(removed_keys)
        ],
        "added_details": [
            {
                "day_of_week": k[0],
                "exercise_variant_id": k[1],
                "exercise_name": approved_map[k].get("exercise_name"),
            }
            for k in sorted(added_keys)
        ],
        "modifications_details": modifications,
        "change_percentage": change_percentage,
    }