from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.auth import get_password_hash, require_admin
from app.core.config import settings
from app.core.security_tokens import generate_token
from app.core.rate_limit import RateLimitExceeded, email_limiter
from app.database import get_db
from app.models import OneTimeTokenPurposeEnum, User
from app.schemas import ClientResponse, InviteTrainerRequest, MessageResponse
from app.services import auth_service
from app.services.email_service import send_email
from app.services.email_templates import trainer_invite_email

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/clients", response_model=list[ClientResponse])
def get_all_clients(current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.query(User).filter(User.role == "client").all()


@router.put("/clients/{client_id}/reassign")
def reassign_client(client_id: int, new_trainer_id: int, current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    client = db.query(User).filter(User.id == client_id, User.role == "client").first()
    if not client: raise HTTPException(status_code=404, detail="Клиент не найден")

    trainer = db.query(User).filter(User.id == new_trainer_id, User.role == "trainer").first()
    if not trainer: raise HTTPException(status_code=404, detail="Тренер не найден")

    client.trainer_id = new_trainer_id
    db.commit()
    return {"message": f"Клиент {client.full_name} переназначен тренеру {trainer.full_name}"}


@router.delete("/clients/{client_id}")
def delete_client(client_id: int, current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    client = db.query(User).filter(User.id == client_id, User.role == "client").first()
    if not client: raise HTTPException(status_code=404, detail="Клиент не найден")

    db.delete(client)
    db.commit()
    return {"message": f"Клиент {client.full_name} удален"}


@router.post("/trainers/invite", response_model=MessageResponse)
async def invite_trainer(
    payload: InviteTrainerRequest,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Приглашение тренера: единственный способ завести роль trainer.

    Аккаунт создаётся сразу с недоступным паролем (случайный секрет не
    сохраняется), входит только после установки пароля по ссылке из письма.
    Это закрывает дыру, где саморегистрация давала права тренера.
    """
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email уже зарегистрирован")

    client_host = request.client.host if request.client else "unknown"
    try:
        email_limiter.hit(f"{client_host}:invite")
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=429,
            detail=f"Слишком много приглашений. Повторите через {exc.retry_after} с.",
        ) from exc

    # Случайный пароль никому не известен и нигде не сохраняется: войти можно
    # только после установки собственного пароля по ссылке из письма.
    user = User(
        email=payload.email,
        password_hash=get_password_hash(generate_token()),
        full_name=payload.full_name,
        role="trainer",
        email_verified=False,
        must_change_password=True,
    )
    db.add(user)
    db.flush()

    raw_token = auth_service.issue_token(
        db,
        user,
        OneTimeTokenPurposeEnum.trainer_invite,
        timedelta(days=settings.trainer_invite_ttl_days),
    )
    db.commit()

    url = auth_service.frontend_link("/invite", raw_token)
    await send_email(
        user.email,
        trainer_invite_email(user.full_name, url, settings.trainer_invite_ttl_days),
    )
    return MessageResponse(
        message=f"Приглашение отправлено на {payload.email}. Ссылка действует {settings.trainer_invite_ttl_days} дн."
    )
