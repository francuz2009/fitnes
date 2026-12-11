from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Exercise
from app.schemas import UserProfile, WorkoutPlan
from app.llm import parse_notes, generate_workout_explanation

router = APIRouter(prefix="/api/workouts", tags=["Legacy Workouts"])

EXERCISES_DB = [
    {"exercise_id": 1, "name": "Отжимания от стены", "muscle_group": "chest", "impact": "low", "place": "any"},
    {"exercise_id": 2, "name": "Тяга эспандера к поясу", "muscle_group": "back", "impact": "low", "place": "any"},
]

@router.post("/generate", response_model=WorkoutPlan)
def generate_workout(profile: UserProfile, db: Session = Depends(get_db)):
    # Это заглушка из старого кода. Рекомендуется использовать /api/plans/generate_draft
    insight = parse_notes(profile.notes)
    all_exercises = db.query(Exercise).all()
    candidates = [{"exercise_id": ex.id, "name": ex.name, "muscle_group": ex.muscle_group, "equipment": ex.equipment, "tags": ex.tags or []} for ex in all_exercises]
    
    selected_exercises = candidates[:5] if candidates else []
    return generate_workout_explanation(profile, selected_exercises, insight.recommended_intensity)