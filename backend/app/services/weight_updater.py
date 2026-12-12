from sqlalchemy.orm import Session
from app.models import ExerciseVariantWeight, WeeklyPlan

def on_plan_approved(plan_id: int, db: Session):
    """
    Инкрементирует контекстный вес для вариантов упражнений,
    которые тренер утвердил для конкретного клиента.
    Реализует идею: "Система учится на решениях тренера".
    """
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        return

    client_context_key = f"client:{plan.client_id}"
    days = plan.plan_data.get("days", [])

    # 1. Собираем УНИКАЛЬНЫЕ variant_id из этого плана.
    # Это предотвращает попытку добавить дубликаты, если упражнение встречается в плане несколько раз (в разные дни).
    unique_variants_in_plan = set()
    for day in days:
        for ex_data in day.get("exercises", []):
            variant_id = ex_data.get("exercise_variant_id")
            if variant_id:
                unique_variants_in_plan.add(variant_id)

    # 2. Обновляем или создаем веса для каждого уникального варианта
    for variant_id in unique_variants_in_plan:
        weight_record = db.query(ExerciseVariantWeight).filter_by(
            variant_id=variant_id,
            context_key=client_context_key
        ).first()

        if weight_record:
            # Инкрементируем вес на 1.0 за факт утверждения плана с этим упражнением
            weight_record.weight += 1.0
        else:
            # Создаем новую запись с базовым персональным весом
            new_weight = ExerciseVariantWeight(
                variant_id=variant_id,
                context_key=client_context_key,
                weight=1.0
            )
            db.add(new_weight)

    # 3. Фиксируем изменения
    db.commit()


def on_client_negative_feedback(variant_id: int, client_id: int, db: Session):
    """
    Декрементирует вес, если клиент пожаловался на конкретное упражнение.
    (Задел на будущее, для обработки комментариев в plan_comments).
    """
    client_context_key = f"client:{client_id}"

    weight_record = db.query(ExerciseVariantWeight).filter_by(
        variant_id=variant_id,
        context_key=client_context_key
    ).first()

    if weight_record:
        weight_record.weight = max(0.0, weight_record.weight - 1.0) # Не уходим в минус
        db.commit()