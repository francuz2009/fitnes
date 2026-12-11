from pydantic import BaseModel
from typing import List, Optional

class ExerciseCreate(BaseModel):
    name: str
    primary_muscles: List[str] = []
    equipment: List[str] = []
    description: str = ""
    movement_pattern: str | None = None
    difficulty_level: str | None = None
    contraindications: List[str] = []
    variant_context: dict = {}
    is_canonical: bool = False
    canonical_exercise_id: int | None = None

class ExerciseResponse(BaseModel):
    id: int
    name: str
    primary_muscles: List[str]
    equipment: List[str]
    description: str | None = None
    movement_pattern: str | None = None
    difficulty_level: str | None = None
    contraindications: List[str]
    variant_context: dict
    is_canonical: bool
    canonical_exercise_id: int | None = None
    model_config = {"from_attributes": True}