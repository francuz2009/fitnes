from pydantic import BaseModel, Field, EmailStr
from typing import Literal, Optional, List

# ==========================================
# АВТОРИЗАЦИИ
# ==========================================

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, description="Минимум 6 символов")
    full_name: str
    role: Literal["admin", "trainer", "client"] = Field(description="Роль пользователя")
    trainer_id: Optional[int] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict

# ==========================================
#  ДЛЯ ИИ-ГЕНЕРАЦИИ
# ==========================================

class UserProfile(BaseModel):
    age: int = Field(ge=10, le=90)
    goal: Literal["strength", "hypertrophy", "endurance", "health"]
    workout_type: Literal["gym", "home", "street"]
    fitness_per_week: int = Field(ge=1, le=7)
    additional_sports: List[str] = []
    notes: str = ""

class NotesInsight(BaseModel):
    after_sport_today: bool = False
    fatigued_areas: List[Literal["legs", "back", "shoulders", "arms", "core"]] = []
    pain_areas: List[str] = []
    recommended_intensity: Literal["low", "medium", "high"] = "medium"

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

# ==========================================
# ДЛЯ БИБЛИОТЕКИ И ШАБЛОНОВ
# ==========================================

class ExerciseCreate(BaseModel):
    name: str
    muscle_group: str
    equipment: str
    description: str = ""
    tags: list[str] = []

class ExerciseResponse(BaseModel):
    id: int
    name: str
    muscle_group: str
    equipment: str
    description: str
    tags: list[str]
    model_config = {"from_attributes": True}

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

# ==========================================
# ДЛЯ КЛИЕНТОВ И НАЗНАЧЕНИЙ
# ==========================================

class ClientResponse(BaseModel):
    id: int
    full_name: str
    email: str
    fitness_level: str | None = None
    model_config = {"from_attributes": True}

class AssignWorkoutRequest(BaseModel):
    client_id: int
    template_id: int
    scheduled_date: str  