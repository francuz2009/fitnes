from pydantic import BaseModel, Field
from typing import Literal, List, Optional

class UserProfile(BaseModel):
    """Для legacy-генерации тренировок"""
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

class UserProfileUpdate(BaseModel):
    """Данные для обновления профиля клиента (ТЗ 3.1)"""
    age: int | None = None
    fitness_level: Literal["beginner", "intermediate", "advanced"] | None = None
    weekly_sessions: int | None = None
    free_text_notes: str | None = None
    additional_sport: str | None = None
    additional_sport_intensity: Literal["low", "moderate", "high"] | None = None
    additional_sport_sessions: int | None = None

class ClientResponse(BaseModel):
    id: int
    full_name: str
    email: str
    fitness_level: str | None = None
    model_config = {"from_attributes": True}