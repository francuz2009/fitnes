from app.database import SessionLocal, engine, Base
from app.models import Exercise, ExerciseVariantWeight, ExerciseMedia, MediaTypeEnum

# Создаем таблицы, если их вдруг нет (на всякий случай)
Base.metadata.create_all(bind=engine)
db = SessionLocal()

print("🔄 Наполнение базы упражнений (Канон + Варианты)...")

# 1. Канон: Приседания
squat_canon = Exercise(
    name="Приседания",
    description="Базовое многосуставное упражнение для развития мышц ног и ягодиц.",
    primary_muscles=["quadriceps", "glutes", "hamstrings"],
    movement_pattern="squat",
    equipment=["barbell", "bodyweight"],
    difficulty_level="intermediate",
    contraindications=["acute_knee_pain", "severe_lower_back_issues"],
    is_canonical=True
)
db.add(squat_canon)
db.flush() # Получаем ID канона

# Вариант 1: Для начинающих или при легких проблемах с коленями
squat_goblet = Exercise(
    canonical_exercise_id=squat_canon.id,
    name="Кубковые приседания (с гантелей)",
    description="Более безопасный вариант приседаний с акцентом на квадрицепс и корпус.",
    primary_muscles=["quadriceps", "glutes", "core"],
    movement_pattern="squat",
    equipment=["dumbbell", "kettlebell"],
    difficulty_level="beginner",
    contraindications=[], # Нет строгих противопоказаний
    variant_context={"level": "beginner", "limitation": "mild_knee_pain"},
    is_canonical=False
)
db.add(squat_goblet)
db.flush()

# 2. Канон: Жим лежа
bench_canon = Exercise(
    name="Жим штанги лежа",
    description="Классическое базовое упражнение для развития грудных мышц, трицепса и передних дельт.",
    primary_muscles=["pectorals", "triceps", "anterior_deltoids"],
    movement_pattern="horizontal_push",
    equipment=["barbell", "bench"],
    difficulty_level="intermediate",
    contraindications=["shoulder_impingement", "rotator_cuff_injury"],
    is_canonical=True
)
db.add(bench_canon)
db.flush()

# Вариант 2: При проблемах с плечом (меньшая амплитуда)
bench_floor = Exercise(
    canonical_exercise_id=bench_canon.id,
    name="Жим гантелей лежа на полу",
    description="Жим с ограниченной амплитудой, безопасный для плечевых суставов.",
    primary_muscles=["pectorals", "triceps"],
    movement_pattern="horizontal_push",
    equipment=["dumbbells", "floor"],
    difficulty_level="beginner",
    contraindications=[],
    variant_context={"limitation": "shoulder_pain"},
    is_canonical=False
)
db.add(bench_floor)
db.flush()

# 3. Канон: Планка
plank_canon = Exercise(
    name="Планка на предплечьях",
    description="Статическое упражнение для укрепления мышц кора.",
    primary_muscles=["core", "shoulders"],
    movement_pattern="isometric_hold",
    equipment=["bodyweight", "mat"],
    difficulty_level="beginner",
    contraindications=["acute_lower_back_pain"],
    is_canonical=True
)
db.add(plank_canon)
db.flush()

db.commit()
print("✅ Канонические упражнения и варианты созданы.")

# 4. Добавляем "Математические веса" (ExerciseVariantWeight)
print("🔄 Добавление контекстных весов...")
weights_data = [
    # Для кубковых приседаний
    {"variant_id": squat_goblet.id, "context_key": "level:beginner", "weight": 5.0},
    {"variant_id": squat_goblet.id, "context_key": "limitation:mild_knee_pain", "weight": 4.5},
    {"variant_id": squat_canon.id, "context_key": "level:intermediate", "weight": 5.0},

    # Для жима на полу
    {"variant_id": bench_floor.id, "context_key": "limitation:shoulder_pain", "weight": 5.0},
    {"variant_id": bench_canon.id, "context_key": "level:intermediate", "weight": 5.0},
]

for w_data in weights_data:
    weight = ExerciseVariantWeight(
        variant_id=w_data["variant_id"],
        context_key=w_data["context_key"],
        weight=w_data["weight"]
    )
    db.add(weight)

db.commit()
print("✅ Контекстные веса добавлены.")

# 5. Добавляем Медиа (ExerciseMedia)
print("🔄 Добавление медиа-материалов...")
media_data = [
    {"exercise_id": squat_canon.id, "media_type": MediaTypeEnum.video_link, "url": "https://www.youtube.com/watch?v=ultWZbUMPL8", "is_primary": True},
    {"exercise_id": squat_goblet.id, "media_type": MediaTypeEnum.video_link, "url": "https://www.youtube.com/watch?v=MeIiIdhvXT4", "is_primary": True},
    {"exercise_id": bench_canon.id, "media_type": MediaTypeEnum.video_link, "url": "https://www.youtube.com/watch?v=rT7DgCr-3pg", "is_primary": True},
    {"exercise_id": plank_canon.id, "media_type": MediaTypeEnum.gif, "url": "https://media.giphy.com/media/3o7TKSjRrfPHj3mnqM/giphy.gif", "is_primary": True},
]

for m_data in media_data:
    media = ExerciseMedia(
        exercise_id=m_data["exercise_id"],
        media_type=m_data["media_type"],
        url=m_data["url"],
        is_primary=m_data["is_primary"]
    )
    db.add(media)

db.commit()
print("✅ Медиа-материалы добавлены.")

print("\n🎉 ГОТОВО! База упражнений успешно наполнена по архитектуре ТЗ.")
db.close()