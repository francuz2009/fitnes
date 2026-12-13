# app/schemas/plans.py
from pydantic import BaseModel, Field
from typing import List, Optional, Literal

# --- Legacy / Простые планы ---
class WorkoutItem(BaseModel):
    exercise_id: int
    name: str
    sets: int
    reps: str
    rest_sec: int
    coach_note: str

class WorkoutPlan(BaseModel):
    title: str
    summary: str
    intensity: Literal["low", "medium", "high"]
    items: List[WorkoutItem]

# --- Шаблоны тренировок ---
class TemplateExerciseItem(BaseModel):
    exercise_id: int
    sets: int
    reps: str
    rest_sec: int
    notes: str = ""

class WorkoutTemplateCreate(BaseModel):
    name: str
    description: str = ""
    target_intensity: str
    exercises: list[TemplateExerciseItem]
    is_ai_generated: bool = False

class WorkoutTemplateResponse(BaseModel):
    id: int
    name: str
    description: str
    target_intensity: str
    exercises: list[dict]
    is_ai_generated: bool
    created_at: str
    model_config = {"from_attributes": True}

# --- Недельные планы (Новое ядро по ТЗ) ---
class PlannedExercise(BaseModel):
    exercise_variant_id: int
    exercise_name: str
    sets: int | None = None
    reps: str | None = None
    intensity_note: str | None = None
    rationale: str
    weight_kg: float | None = None  # <-- Добавлено поле для рабочего веса

class TrainingDay(BaseModel):
    day_of_week: int  # 1=Понедельник, 7=Воскресенье
    focus: str
    exercises: list[PlannedExercise]

class WeeklyPlanDraft(BaseModel):
    week_number: int
    days: list[TrainingDay]
    agent_notes: str
    warnings: list[str] = []

# --- Разовые тренировки (Workout Builder) ---
class SingleWorkoutRequest(BaseModel):
    focus: str = Field(description="Группа мышц или цель (например, 'legs', 'chest', 'full_body')")
    exercise_count: int = Field(ge=1, le=10, description="Желаемое количество упражнений")
    duration_minutes: int | None = None
    comments: str = ""

class SingleWorkoutExercise(BaseModel):
    exercise_variant_id: int
    exercise_name: str
    sets: int
    reps: str
    rest_sec: int
    intensity_note: str
    rationale: str
    weight_kg: float | None = None

class SingleWorkoutDraft(BaseModel):
    focus: str
    estimated_duration_min: int
    exercises: list[SingleWorkoutExercise]
    agent_notes: str
    warnings: list[str] = []