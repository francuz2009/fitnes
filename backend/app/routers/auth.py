"""Авторизация: регистрация с подтверждением почты, вход, refresh, сброс пароля.

Ключевые решения:
- саморегистрация возможна только как клиент с выбранным тренером;
- тренеров заводит администратор приглашением (см. routers/admins.py);
- ответы «письмо отправлено» не раскрывают, существует ли аккаунт;
- refresh-токен передаётся только в httpOnly-куке, не в теле ответа.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, get_password_hash, verify_password
from app.core.config import settings
from app.core.rate_limit import (
    RateLimitExceeded,
    email_limiter,
    login_limiter,
    register_limiter,
)
from app.core.security_tokens import PasswordPolicyError, describe_password_requirements, validate_password
from app.database import get_db
from app.models import OneTimeTokenPurposeEnum, User
from app.schemas import (
    ChangePasswordRequest,
    EmailRequest,
    MessageResponse,
    PasswordPolicyResponse,
    PasswordResetRequest,
    TokenActionRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
)
from app.services import auth_service
from app.services.email_service import send_email
from app.services.email_templates import password_reset_email, verification_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["Auth"])

# Единый ответ: не даём оракулу узнать, зарегистрирован ли email.
_HIDDEN_ACCOUNT_MESSAGE = (
    "Если такой аккаунт существует, письмо отправлено. Проверьте почту."
)


def _client_key(request: Request, suffix: str = "") -> str:
    """Ключ лимитера: IP клиента (+ уточнение по email для лимита входа)."""
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    return f"{ip}:{suffix}" if suffix else ip


def _guard(limiter, key: str) -> None:
    try:
        limiter.hit(key)
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Слишком много попыток. Повторите через {exc.retry_after} с.",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=auth_service.REFRESH_COOKIE_NAME,
        value=token,
        max_age=settings.refresh_token_expire_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=auth_service.REFRESH_COOKIE_PATH,
        domain=settings.cookie_domain or None,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=auth_service.REFRESH_COOKIE_NAME,
        path=auth_service.REFRESH_COOKIE_PATH,
        domain=settings.cookie_domain or None,
    )


def _issue_tokens(db: Session, user: User, response: Response, user_agent: str | None) -> TokenResponse:
    refresh_token = auth_service.create_session(db, user, user_agent=user_agent)
    _set_refresh_cookie(response, refresh_token)
    expires_in = settings.access_token_expire_minutes * 60
    return TokenResponse(
        access_token=create_access_token(data={"sub": str(user.id)}),
        expires_in=expires_in,
        user=auth_service.public_user(user),
    )


def _verification_message(user: User, token: str):
    url = auth_service.frontend_link("/verify-email", token)
    return verification_email(user.full_name, url, settings.email_verification_ttl_hours)


@router.get("/password-policy", response_model=PasswordPolicyResponse)
def password_policy() -> PasswordPolicyResponse:
    """Требования к паролю для формы регистрации и сброса."""
    return PasswordPolicyResponse(**describe_password_requirements())


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_in: UserRegister,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _guard(register_limiter, _client_key(request, "register"))

    trainer = db.query(User).filter(
        User.id == user_in.trainer_id,
        User.role == "trainer",
    ).first()
    if not trainer:
        raise HTTPException(status_code=400, detail="Тренер не найден")

    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="Email уже зарегистрирован")

    try:
        validate_password(user_in.password, email=user_in.email)
    except PasswordPolicyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    user = User(
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        role="client",
        trainer_id=user_in.trainer_id,
        email_verified=False,
    )
    db.add(user)
    db.flush()

    raw_token = auth_service.issue_token(
        db,
        user,
        OneTimeTokenPurposeEnum.email_verification,
        timedelta(hours=settings.email_verification_ttl_hours),
    )
    db.commit()

    # Письмо шлём после коммита: без сохранённого токена ссылка бесполезна.
    await send_email(user.email, _verification_message(user, raw_token))
    return MessageResponse(
        message="Аккаунт создан. Проверьте почту и подтвердите адрес, чтобы войти."
    )


@router.post("/login", response_model=TokenResponse)
def login(
    user_in: UserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    _guard(login_limiter, _client_key(request, user_in.email.lower()))

    user = db.query(User).filter(User.email == user_in.email).first()
    if not user or not verify_password(user_in.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")

    if not user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Подтвердите адрес почты: ссылка отправлена на email при регистрации.",
        )

    login_limiter.reset(_client_key(request, user_in.email.lower()))
    issued = _issue_tokens(db, user, response, request.headers.get("user-agent"))
    db.commit()
    return issued


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Обновление access-токена по refresh-куке с ротацией самого refresh."""
    refresh_token = request.cookies.get(auth_service.REFRESH_COOKIE_NAME)
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Требуется повторный вход")

    try:
        user, new_refresh = auth_service.rotate_session(db, refresh_token)
    except auth_service.AuthError as exc:
        _clear_refresh_cookie(response)
        db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    if not user.email_verified:
        _clear_refresh_cookie(response)
        db.commit()
        raise HTTPException(status_code=403, detail="Подтвердите адрес почты, чтобы продолжить")

    _set_refresh_cookie(response, new_refresh)
    db.commit()
    return TokenResponse(
        access_token=create_access_token(data={"sub": str(user.id)}),
        expires_in=settings.access_token_expire_minutes * 60,
        user=auth_service.public_user(user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> MessageResponse:
    auth_service.revoke_session(db, request.cookies.get(auth_service.REFRESH_COOKIE_NAME))
    db.commit()
    _clear_refresh_cookie(response)
    return MessageResponse(message="Вы вышли из аккаунта")


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(
    payload: TokenActionRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        token = auth_service.consume_token(
            db, payload.token, OneTimeTokenPurposeEnum.email_verification
        )
        user = db.query(User).filter(User.id == token.user_id).first()
        if user is None:
            raise auth_service.AuthError(400, "Пользователь не найден")
        user.email_verified = True
        user.email_verified_at = auth_service.utcnow()
        db.commit()
    except auth_service.AuthError as exc:
        db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    _clear_refresh_cookie(response)
    return MessageResponse(message="Почта подтверждена. Теперь можно войти.")


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _guard(email_limiter, _client_key(request, "resend"))

    user = db.query(User).filter(User.email == payload.email).first()
    if user is not None and not user.email_verified:
        raw_token = auth_service.issue_token(
            db,
            user,
            OneTimeTokenPurposeEnum.email_verification,
            timedelta(hours=settings.email_verification_ttl_hours),
        )
        db.commit()
        await send_email(user.email, _verification_message(user, raw_token))
    else:
        db.commit()

    return MessageResponse(message=_HIDDEN_ACCOUNT_MESSAGE)


@router.post("/accept-invite", response_model=MessageResponse)
def accept_invite(
    payload: PasswordResetRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Установка пароля по ссылке приглашения тренера и активация аккаунта."""
    try:
        validate_password(payload.password)
    except PasswordPolicyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        token = auth_service.consume_token(
            db, payload.token, OneTimeTokenPurposeEnum.trainer_invite
        )
        user = db.query(User).filter(User.id == token.user_id).first()
        if user is None or user.role != "trainer":
            raise auth_service.AuthError(400, "Приглашение недействительно")
    except auth_service.AuthError as exc:
        db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    user.password_hash = get_password_hash(payload.password)
    # Почта приглашения считалась подтверждённой админом при создании аккаунта.
    user.email_verified = True
    user.email_verified_at = auth_service.utcnow()
    user.must_change_password = False
    auth_service.revoke_all_sessions(db, user.id)
    db.commit()

    _clear_refresh_cookie(response)
    return MessageResponse(message="Приглашение принято. Войдите с новым паролем.")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _guard(email_limiter, _client_key(request, "forgot"))

    user = db.query(User).filter(User.email == payload.email).first()
    if user is not None:
        raw_token = auth_service.issue_token(
            db,
            user,
            OneTimeTokenPurposeEnum.password_reset,
            timedelta(minutes=settings.password_reset_ttl_minutes),
        )
        db.commit()
        url = auth_service.frontend_link("/reset-password", raw_token)
        await send_email(
            user.email,
            password_reset_email(user.full_name, url, settings.password_reset_ttl_minutes),
        )
    else:
        db.commit()

    return MessageResponse(message=_HIDDEN_ACCOUNT_MESSAGE)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: PasswordResetRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        validate_password(payload.password)
    except PasswordPolicyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        token = auth_service.consume_token(
            db, payload.token, OneTimeTokenPurposeEnum.password_reset
        )
        user = db.query(User).filter(User.id == token.user_id).first()
        if user is None:
            raise auth_service.AuthError(400, "Пользователь не найден")
    except auth_service.AuthError as exc:
        db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    user.password_hash = get_password_hash(payload.password)
    user.must_change_password = False
    # Сброс пароля завершает все сессии: украденный refresh больше не работает.
    auth_service.revoke_all_sessions(db, user.id)
    db.commit()

    _clear_refresh_cookie(response)
    return MessageResponse(message="Пароль изменён. Войдите с новым паролем.")


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Текущий пароль неверен")

    try:
        validate_password(payload.new_password, email=current_user.email)
    except PasswordPolicyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if verify_password(payload.new_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Новый пароль совпадает с текущим")

    current_user.password_hash = get_password_hash(payload.new_password)
    current_user.must_change_password = False
    auth_service.revoke_all_sessions(db, current_user.id)
    db.commit()

    # Текущая refresh-кука отозвана вместе с остальными — просим войти заново.
    _clear_refresh_cookie(response)
    return MessageResponse(message="Пароль изменён. Войдите заново с новым паролем.")


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    """Текущий пользователь из access-токена — для проверки сессии."""
    return auth_service.public_user(current_user)
