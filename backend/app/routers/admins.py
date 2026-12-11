from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.schemas import ClientResponse
from app.auth import get_current_user

router = APIRouter(prefix="/api/admin", tags=["Admin"])

@router.get("/clients", response_model=list[ClientResponse])
def get_all_clients(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен. Только для администраторов.")
    return db.query(User).filter(User.role == "client").all()

@router.put("/clients/{client_id}/reassign")
def reassign_client(client_id: int, new_trainer_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен.")
    
    client = db.query(User).filter(User.id == client_id, User.role == "client").first()
    if not client: raise HTTPException(status_code=404, detail="Клиент не найден")
        
    trainer = db.query(User).filter(User.id == new_trainer_id, User.role == "trainer").first()
    if not trainer: raise HTTPException(status_code=404, detail="Тренер не найден")
        
    client.trainer_id = new_trainer_id
    db.commit()
    return {"message": f"Клиент {client.full_name} переназначен тренеру {trainer.full_name}"}

@router.delete("/clients/{client_id}")
def delete_client(client_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен.")
    
    client = db.query(User).filter(User.id == client_id, User.role == "client").first()
    if not client: raise HTTPException(status_code=404, detail="Клиент не найден")
        
    db.delete(client)
    db.commit()
    return {"message": f"Клиент {client.full_name} удален"}