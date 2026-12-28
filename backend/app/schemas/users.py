from pydantic import BaseModel, Field, model_validator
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
    age: int | None = Field(default=None, ge=10, le=100)
    sex: Literal["female", "male"] | None = None
    training_goal: Literal["strength", "hypertrophy", "endurance", "health"] | None = None
    fitness_level: Literal["beginner", "intermediate", "advanced"] | None = None
    weekly_sessions: int | None = Field(default=None, ge=1, le=7)
    free_text_notes: str | None = None
    additional_sport: str | None = None
    additional_sport_intensity: Literal["low", "moderate", "high"] | None = None
    additional_sport_sessions: int | None = Field(default=None, ge=1, le=7)

    @model_validator(mode="after")
    def _validate_sport_consistency(self) -> "UserProfileUpdate":
        """
        ТЗ 3.1: intensity и sessions условно-обязательны при указании вида спорта.
        Если sport задан, но intensity/sessions отсутствуют — 422 вместо
        молчаливого пропуска (иначе rule engine правило 4 не сработает).
        """
        if self.additional_sport:
            missing = []
            if self.additional_sport_intensity is None:
                missing.append("additional_sport_intensity")
            if self.additional_sport_sessions is None:
                missing.append("additional_sport_sessions")
            if missing:
                raise ValueError(
                    f"При указании additional_sport обязательны: {', '.join(missing)}"
                )
        return self


class ClientResponse(BaseModel):
    id: int
    full_name: str
    email: str
    fitness_level: str | None = None
    age: int | None = None
    sex: Literal["female", "male"] | None = None
    training_goal: Literal["strength", "hypertrophy", "endurance", "health"] | None = None
    weekly_sessions: int | None = None
    additional_sport: str | None = None
    additional_sport_intensity: str | None = None
    additional_sport_sessions: int | None = None
    extracted_limitations: list[str] | None = None
    model_config = {"from_attributes": True}


class PublicTrainerResponse(BaseModel):
    """Список тренеров для формы регистрации клиента.

    Без email: публичный эндпоинт не должен раскрывать контакты тренеров.
    """
    id: int
    full_name: str
    model_config = {"from_attributes": True}
