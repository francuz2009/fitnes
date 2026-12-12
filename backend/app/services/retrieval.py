from sqlalchemy.orm import Session
from app.models import Exercise, ExerciseVariantWeight, User

CLIENT_CONTEXT_BASE_WEIGHT = 0.5


def get_best_exercises_for_client(client: User, db: Session) -> tuple[list[dict], list[int]]:
    """
    Находит лучшие варианты упражнений для конкретного клиента.

    Возвращает:
        - Список упражнений для промпта
        - Список ID этих упражнений (для аудита)
    """
    canonicals = db.query(Exercise).filter(Exercise.is_canonical == True).all()
    allowed_variants = []
    retrieved_ids = []
    limitations = client.extracted_limitations or []

    for canon in canonicals:
        variants = db.query(Exercise).filter(
            Exercise.canonical_exercise_id == canon.id
        ).all()
        variants.append(canon)

        best_variant = None
        max_weight = -1.0

        for variant in variants:
            if variant.contraindications and any(
                limit in variant.contraindications for limit in limitations
            ):
                continue

            current_weight = 0.0

            if client.fitness_level:
                w_level = db.query(ExerciseVariantWeight).filter_by(
                    variant_id=variant.id,
                    context_key=f"level:{client.fitness_level}"
                ).first()
                if w_level:
                    current_weight += w_level.weight

            for limit in limitations:
                w_lim = db.query(ExerciseVariantWeight).filter_by(
                    variant_id=variant.id,
                    context_key=f"limitation:{limit}"
                ).first()
                if w_lim:
                    current_weight += w_lim.weight

            w_client = db.query(ExerciseVariantWeight).filter_by(
                variant_id=variant.id,
                context_key=f"client:{client.id}"
            ).first()
            if w_client:
                current_weight += w_client.weight * CLIENT_CONTEXT_BASE_WEIGHT

            if current_weight > max_weight:
                max_weight = current_weight
                best_variant = variant

        if best_variant:
            allowed_variants.append({
                "id": best_variant.id,
                "name": best_variant.name,
                "description": best_variant.description,
                "primary_muscles": best_variant.primary_muscles,
                "movement_pattern": best_variant.movement_pattern,
            })
            retrieved_ids.append(best_variant.id)

    return allowed_variants, retrieved_ids