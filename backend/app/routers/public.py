from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.schemas import ClientResponse

router = APIRouter(prefix="/api", tags=["Public"])

@router.get("/trainers", response_model=list[ClientResponse])
def get_all_trainers(db: Session = Depends(get_db)):
    return db.query(User).filter(User.role == "trainer").all()