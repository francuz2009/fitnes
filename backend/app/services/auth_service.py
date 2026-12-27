"""Аутентификация: JWT access, серверные refresh-сессии, одноразовые токены.

Инварианты:
- access-токен короткий и живёт в памяти клиента;
- refresh-токен лежит в httpOnly-куке, в БД — только его SHA-256;
- сброс пароля и выход отзывают все сессии пользователя;
- до подтверждения email войти в аккаунт нельзя.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Final

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security_tokens import generate_token, hash_token
from app.models import AuthSession, OneTimeToken, OneTimeTokenPurposeEnum, User

logger = logging.getLogger(__name__)

REFRESH_COOKIE_NAME: Final = "refresh_token"
# Путь куки: refresh нужен только эндпоинтам /api/auth.
REFRESH_COOKIE_PATH: Final = "/api/auth"


class AuthError(Exception):
    """Доменная ошибка аутентификации с HTTP-статусом для роутера."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int


def utcnow() -> datetime:
    """Naive UTC: колонки DateTime в проекте без tzinfo."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def public_user(user: User) -> dict:
    """Явная сериализация: ORM-объект наружу не отдаём (нет password_hash)."""
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "email_verified": bool(user.email_verified),
        "must_change_password": bool(user.must_change_password),
    }


# ---------------------------------------------------------------------------
# Refresh-сессии
# ---------------------------------------------------------------------------

def create_session(
    db: Session,
    user: User,
    *,
    user_agent: str | None = None,
) -> str:
    """Создаёт серверную refresh-сессию и возвращает токен в открытом виде.

    Открытый токен существует только в ответе клиенту; в БД пишется хеш.
    """
    token = generate_token()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            user_agent=(user_agent or "")[:255] or None,
            expires_at=utcnow() + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    db.flush()
    return token


def rotate_session(db: Session, refresh_token: str) -> tuple[User, str]:
    """Обмен refresh-токена на новую пару. Старая сессия отзывается.

    Ротация обязательна: если старый refresh украли и использовали, повторное
    использование уже отозванного токена не даёт новой сессии.
    """
    token_hash = hash_token(refresh_token)
    session = (
        db.query(AuthSession)
        .filter(AuthSession.token_hash == token_hash)
        .first()
    )
    if session is None or session.revoked_at is not None:
        raise AuthError(401, "Сессия истекла, войдите заново")
    if session.expires_at <= utcnow():
        session.revoked_at = utcnow()
        db.flush()
        raise AuthError(401, "Сессия истекла, войдите заново")

    user = db.query(User).filter(User.id == session.user_id).first()
    if user is None:
        raise AuthError(401, "Пользователь не найден")

    session.revoked_at = utcnow()
    new_token = create_session(db, user, user_agent=session.user_agent)
    return user, new_token


def revoke_session(db: Session, refresh_token: str | None) -> None:
    """Отзыв текущей сессии (выход). Молча игнорирует неизвестный токен."""
    if not refresh_token:
        return
    session = (
        db.query(AuthSession)
        .filter(AuthSession.token_hash == hash_token(refresh_token))
        .first()
    )
    if session is not None and session.revoked_at is None:
        session.revoked_at = utcnow()
        db.flush()


def revoke_all_sessions(db: Session, user_id: int) -> int:
    """Отзывает все активные сессии — при смене/сбросе пароля."""
    active = (
        db.query(AuthSession)
        .filter(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .all()
    )
    now = utcnow()
    for session in active:
        session.revoked_at = now
    db.flush()
    return len(active)


# ---------------------------------------------------------------------------
# Одноразовые токены (письма)
# ---------------------------------------------------------------------------

def issue_token(
    db: Session,
    user: User,
    purpose: OneTimeTokenPurposeEnum,
    ttl: timedelta,
) -> str:
    """Выпускает новый одноразовый токен, гася предыдущие того же назначения."""
    now = utcnow()
    previous = (
        db.query(OneTimeToken)
        .filter(
            OneTimeToken.user_id == user.id,
            OneTimeToken.purpose == purpose,
            OneTimeToken.consumed_at.is_(None),
        )
        .all()
    )
    for token in previous:
        token.consumed_at = now

    raw = generate_token()
    db.add(
        OneTimeToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            purpose=purpose,
            expires_at=now + ttl,
        )
    )
    db.flush()
    return raw


def consume_token(
    db: Session,
    raw_token: str,
    purpose: OneTimeTokenPurposeEnum,
) -> OneTimeToken:
    """Проверяет и помечает токен использованным; бросает AuthError при ошибке."""
    token = (
        db.query(OneTimeToken)
        .filter(
            OneTimeToken.token_hash == hash_token(raw_token),
            OneTimeToken.purpose == purpose,
        )
        .first()
    )
    if token is None:
        raise AuthError(400, "Ссылка недействительна. Запросите новую.")
    if token.consumed_at is not None:
        raise AuthError(400, "Ссылка уже использована. Запросите новую.")
    if token.expires_at <= utcnow():
        raise AuthError(400, "Срок действия ссылки истёк. Запросите новую.")

    token.consumed_at = utcnow()
    db.flush()
    return token


# ---------------------------------------------------------------------------
# Ссылки для писем
# ---------------------------------------------------------------------------

def frontend_link(path: str, token: str) -> str:
    """Ссылка ведёт на фронтенд: там пользователь видит понятный экран."""
    base = settings.frontend_url.rstrip("/")
    sep = "&" if "?" in path else "?"
    return f"{base}{path}{sep}token={token}"
