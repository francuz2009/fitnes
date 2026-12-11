from pydantic import BaseModel

class AssignWorkoutRequest(BaseModel):
    client_id: int
    template_id: int
    scheduled_date: str  # Формат: "YYYY-MM-DD"