# recalculate_diff.py
from app.database import SessionLocal
from app.models import WeeklyPlan, PlanGenerationLog
from app.services.plan_diff import compute_plan_diff


def recalculate_all_missing_diffs():
    db = SessionLocal()
    try:
        # Ищем все логи для утверждённых планов
        logs = (
            db.query(PlanGenerationLog)
            .join(WeeklyPlan, PlanGenerationLog.plan_id == WeeklyPlan.id)
            .filter(WeeklyPlan.status == "approved")
            .all()
        )

        print(f"🔍 Найдено логов для утверждённых планов: {len(logs)}")

        updated_count = 0
        for log in logs:
            # Проверяем, нужно ли пересчитать diff
            needs_recalc = False

            if log.diff_stats is None:
                needs_recalc = True
                reason = "SQL NULL"
            elif not log.diff_stats or log.diff_stats == {}:
                needs_recalc = True
                reason = "пустой объект {}"
            elif isinstance(log.diff_stats, dict) and not log.diff_stats.get('change_percentage'):
                needs_recalc = True
                reason = "нет change_percentage"

            if not needs_recalc:
                print(f"  ✓ Лог ID {log.id}: diff уже вычислен")
                continue

            plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == log.plan_id).first()
            if not plan:
                print(f"  ⚠️ План {log.plan_id} не найден, пропускаем")
                continue

            if not log.draft_data:
                print(f"  ⚠️ Лог ID {log.id}: нет draft_data, пропускаем")
                continue

            # Вычисляем diff
            diff_stats = compute_plan_diff(log.draft_data, plan.plan_data)

            # Обновляем лог
            log.approved_data = plan.plan_data
            log.diff_stats = diff_stats
            updated_count += 1

            print(f"  ✅ Лог ID {log.id}, План {log.plan_id}: "
                  f"change_percentage = {diff_stats.get('change_percentage', 'N/A')}% "
                  f"(было: {reason})")

        db.commit()
        print(f"\n🎉 Обновлено логов: {updated_count}")

    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    recalculate_all_missing_diffs()