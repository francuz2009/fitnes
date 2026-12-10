from app.database import SessionLocal, engine, Base
from app.models import Exercise

# Создаем таблицы, если их вдруг нет
Base.metadata.create_all(bind=engine)

db = SessionLocal()

exercises_data = [
    {"name": "Отжимания от пола", "muscle_group": "chest", "equipment": "bodyweight", "description": "Базовое упражнение на грудь и трицепс", "tags": ["low_impact"]},
    {"name": "Тяга верхнего блока", "muscle_group": "back", "equipment": "machine", "description": "Безопасная тяга для широчайших мышц", "tags": ["low_impact"]},
    {"name": "Жим гантелей сидя", "muscle_group": "shoulders", "equipment": "dumbbells", "description": "Развитие дельтовидных мышц", "tags": []},
    {"name": "Планка на предплечьях", "muscle_group": "core", "equipment": "bodyweight", "description": "Статическое упражнение для укрепления кора", "tags": ["low_impact"]},
    {"name": "Ягодичный мостик", "muscle_group": "legs", "equipment": "bodyweight", "description": "Безопасное упражнение на ягодицы без нагрузки на колени", "tags": ["low_impact", "knee_friendly"]},
    {"name": "Тяга гантели в наклоне", "muscle_group": "back", "equipment": "dumbbells", "description": "Упражнение для толщины спины", "tags": []},
    {"name": "Разгибание рук на блоке", "muscle_group": "arms", "equipment": "machine", "description": "Изоляция на трицепс", "tags": ["low_impact"]},
    {"name": "Сгибание рук с гантелями", "muscle_group": "arms", "equipment": "dumbbells", "description": "Классический подъем на бицепс", "tags": []},
    {"name": "Разведение гантелей лежа", "muscle_group": "chest", "equipment": "dumbbells", "description": "Растяжение грудных мышц", "tags": []},
    {"name": "Обратные скручивания", "muscle_group": "core", "equipment": "bodyweight", "description": "Акцент на нижнюю часть пресса", "tags": ["low_impact"]},
    {"name": "Гиперэкстензия", "muscle_group": "back", "equipment": "machine", "description": "Укрепление разгибателей спины", "tags": []},
    {"name": "Махи гантелями в стороны", "muscle_group": "shoulders", "equipment": "dumbbells", "description": "Средний пучок дельт", "tags": []},
    {"name": "Зашагивания на тумбу", "muscle_group": "legs", "equipment": "bodyweight", "description": "Функциональное упражнение на ноги", "tags": []},
    {"name": "Французский жим", "muscle_group": "arms", "equipment": "dumbbells", "description": "Изоляция трицепса", "tags": []},
    {"name": "Скручивания на полу", "muscle_group": "core", "equipment": "bodyweight", "description": "Классический пресс", "tags": ["low_impact"]},
]

print("Добавляем упражнения в базу...")
for ex_data in exercises_data:
    # Проверяем, нет ли уже такого упражнения
    exists = db.query(Exercise).filter(Exercise.name == ex_data["name"]).first()
    if not exists:
        new_ex = Exercise(**ex_data)
        db.add(new_ex)

db.commit()
print(f"✅ Успешно добавлено {len(exercises_data)} упражнений в базу!")
db.close()