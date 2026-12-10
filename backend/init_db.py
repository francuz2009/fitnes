from app.database import engine, Base
from app.models import User, Exercise, WorkoutTemplate, AssignedWorkout, ExerciseLog

print("Создаем таблицы в базе данных...")
Base.metadata.create_all(bind=engine)
print("✓ Таблицы успешно созданы!")