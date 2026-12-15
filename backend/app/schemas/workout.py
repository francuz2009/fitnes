# app/schemas/workout.py
"""
Схема для AI-генерации упражнений (fallback при пустом focus).

КРИТИЧНО для 3B-модели:
  - primary_muscles: max_length=2 (иначе модель пишет 8-10 мышц и обрывается)
  - equipment: max_length=2
  - name: max_length=60
  - movement_pattern: ограничен списком (не свободный текст)
  - description убран (самое «дорогое» поле, для retrieval не нужно)

Всё это через Pydantic Field → JSON Schema с maxItems/maxLength →
Ollama constrained decoding физически не даст превысить лимит.
"""
from pydantic import BaseModel, Field


class GeneratedExercise(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    primary_muscles: list[str] = Field(
        min_length=1, max_length=2,
        description="Ровно 1–2 мышцы, не больше",
    )
    equipment: list[str] = Field(
        min_length=1, max_length=2,
        description="Ровно 1–2 единицы инвентаря, не больше",
    )
    difficulty: str = Field(
        default="intermediate",
        description="beginner | intermediate | advanced",
    )
    movement_pattern: str | None = Field(
        default=None,
        description="push | pull | squat | hinge | lunge | isolation | carry | rotation",
    )


class GeneratedExerciseList(BaseModel):
    """Обёртка: constrained decoding требует объект, не top-level массив."""
    exercises: list[GeneratedExercise] = Field(min_length=1, max_length=6)