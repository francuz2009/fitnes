"""HTTP-сценарии авторизации через TestClient.

Покрывает то, что раньше не тестировалось вообще: роутер и границы доступа.
Подменяем только внешние эффекты (письма) — логика токенов и БД настоящие.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import get_password_hash
from app.core.rate_limit import all_limiters
from app.database import Base, get_db
from app.main import app
from app.models import OneTimeToken, OneTimeTokenPurposeEnum, User
from app.services import auth_service

VALID_PASSWORD = "Str0ng!Pass2026"


@pytest.fixture
def db_session() -> Iterator[Session]:
    # SQLite в памяти на всё соединение: JSONB в моделях не используется
    # в проверяемых таблицах, но типы PG заменены на универсальные SQLite.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    _create_sqlite_schema(engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _create_sqlite_schema(engine) -> None:
    """Создаём только таблицы, нужные авторизации (без PG-специфичных)."""
    for table in (User.__table__, auth_service.AuthSession.__table__, OneTimeToken.__table__):
        table.create(engine, checkfirst=True)


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db_session
    sent: list[tuple[str, str]] = []

    async def fake_send_email(recipient: str, message) -> bool:
        sent.append((recipient, message.text_body))
        return True

    monkeypatch.setattr("app.routers.auth.send_email", fake_send_email)
    monkeypatch.setattr("app.routers.admins.send_email", fake_send_email)
    for limiter in all_limiters():
        limiter.reset()
    with TestClient(app) as test_client:
        test_client.sent_emails = sent  # type: ignore[attr-defined]
        yield test_client
    app.dependency_overrides.clear()


def _make_trainer(db: Session, email: str | None = None) -> User:
    trainer = User(
        email=email or f"trainer-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash(VALID_PASSWORD),
        full_name="Мария Тренер",
        role="trainer",
        email_verified=True,
    )
    db.add(trainer)
    db.commit()
    return trainer


def _register_client(client: TestClient, trainer_id: int, email: str | None = None):
    return client.post(
        "/api/auth/register",
        json={
            "email": email or f"client-{uuid.uuid4().hex[:8]}@example.com",
            "password": VALID_PASSWORD,
            "full_name": "Иван Клиент",
            "role": "client",
            "trainer_id": trainer_id,
        },
    )


def _token_from_email(text_body: str) -> str:
    for line in text_body.splitlines():
        if "token=" in line:
            return line.split("token=", 1)[1].strip()
    raise AssertionError("В письме нет ссылки с токеном")


# ---------------------------------------------------------------------------
# Регистрация и подтверждение почты
# ---------------------------------------------------------------------------

def test_registration_creates_unverified_account_and_sends_email(client, db_session):
    trainer = _make_trainer(db_session)
    response = _register_client(client, trainer.id)

    assert response.status_code == 201
    # Токен не выдаётся: сначала нужно подтвердить почту.
    assert "access_token" not in response.json()

    user = db_session.query(User).filter(User.email.like("client-%")).first()
    assert user is not None and user.email_verified is False
    assert len(client.sent_emails) == 1  # type: ignore[attr-defined]


def test_registration_as_trainer_is_rejected(client, db_session):
    """Регрессия: саморегистрация тренером была privilege escalation."""
    _make_trainer(db_session)
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"fake-trainer-{uuid.uuid4().hex[:6]}@example.com",
            "password": VALID_PASSWORD,
            "full_name": "Самозванец",
            "role": "trainer",
            "trainer_id": None,
        },
    )
    assert response.status_code == 422


def test_weak_password_rejected_on_register(client, db_session):
    trainer = _make_trainer(db_session)
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"weak-{uuid.uuid4().hex[:6]}@example.com",
            "password": "123456",
            "full_name": "Слабый Пароль",
            "role": "client",
            "trainer_id": trainer.id,
        },
    )
    assert response.status_code == 400


def test_login_blocked_until_email_verified(client, db_session):
    trainer = _make_trainer(db_session)
    email = f"unverified-{uuid.uuid4().hex[:6]}@example.com"
    _register_client(client, trainer.id, email=email)

    blocked = client.post("/api/auth/login", json={"email": email, "password": VALID_PASSWORD})
    assert blocked.status_code == 403


def test_verify_email_then_login_succeeds(client, db_session):
    trainer = _make_trainer(db_session)
    email = f"verify-{uuid.uuid4().hex[:6]}@example.com"
    _register_client(client, trainer.id, email=email)

    raw = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]
    verified = client.post("/api/auth/verify-email", json={"token": raw})
    assert verified.status_code == 200

    login = client.post("/api/auth/login", json={"email": email, "password": VALID_PASSWORD})
    assert login.status_code == 200
    body = login.json()
    assert body["access_token"]
    assert body["expires_in"] > 0
    assert "password_hash" not in body["user"]
    # refresh-токен — только в httpOnly-куке, не в теле ответа.
    assert "refresh_token" not in body
    cookie = login.headers.get("set-cookie", "")
    assert "refresh_token=" in cookie and "HttpOnly" in cookie


def test_verification_token_is_single_use(client, db_session):
    trainer = _make_trainer(db_session)
    _register_client(client, trainer.id)
    raw = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]

    assert client.post("/api/auth/verify-email", json={"token": raw}).status_code == 200
    replay = client.post("/api/auth/verify-email", json={"token": raw})
    assert replay.status_code == 400


def test_expired_verification_token_rejected(client, db_session):
    trainer = _make_trainer(db_session)
    _register_client(client, trainer.id)
    raw = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]

    token = db_session.query(OneTimeToken).first()
    token.expires_at = auth_service.utcnow() - timedelta(minutes=1)
    db_session.commit()

    assert client.post("/api/auth/verify-email", json={"token": raw}).status_code == 400


# ---------------------------------------------------------------------------
# Сброс пароля
# ---------------------------------------------------------------------------

def test_forgot_password_does_not_leak_account_existence(client, db_session):
    _make_trainer(db_session)
    known = client.post("/api/auth/forgot-password", json={"email": "trainer-known@example.com"})
    unknown = client.post(
        "/api/auth/forgot-password", json={"email": f"nobody-{uuid.uuid4().hex[:6]}@example.com"}
    )
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()


def test_password_reset_flow_revokes_sessions(client, db_session):
    trainer = _make_trainer(db_session)
    email = f"reset-{uuid.uuid4().hex[:6]}@example.com"
    _register_client(client, trainer.id, email=email)
    raw = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]
    client.post("/api/auth/verify-email", json={"token": raw})

    login = client.post("/api/auth/login", json={"email": email, "password": VALID_PASSWORD})
    assert login.status_code == 200

    client.post("/api/auth/forgot-password", json={"email": email})
    reset_token = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]
    new_password = "N3w!StrongPass"

    reset = client.post(
        "/api/auth/reset-password", json={"token": reset_token, "password": new_password}
    )
    assert reset.status_code == 200

    # Старый пароль больше не работает, новый — работает.
    assert client.post("/api/auth/login", json={"email": email, "password": VALID_PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": new_password}).status_code == 200


def test_reset_password_rejects_weak_password(client, db_session):
    trainer = _make_trainer(db_session)
    email = f"resetweak-{uuid.uuid4().hex[:6]}@example.com"
    _register_client(client, trainer.id, email=email)
    client.post("/api/auth/forgot-password", json={"email": email})
    reset_token = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]

    response = client.post(
        "/api/auth/reset-password", json={"token": reset_token, "password": "password"}
    )
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Refresh-сессии
# ---------------------------------------------------------------------------

def test_refresh_rotates_token_and_old_cookie_stops_working(client, db_session):
    trainer = _make_trainer(db_session)
    email = f"refresh-{uuid.uuid4().hex[:6]}@example.com"
    _register_client(client, trainer.id, email=email)
    raw = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]
    client.post("/api/auth/verify-email", json={"token": raw})
    client.post("/api/auth/login", json={"email": email, "password": VALID_PASSWORD})

    old_cookie = client.cookies.get(auth_service.REFRESH_COOKIE_NAME)
    first = client.post("/api/auth/refresh")
    assert first.status_code == 200
    new_cookie = client.cookies.get(auth_service.REFRESH_COOKIE_NAME)
    assert new_cookie and new_cookie != old_cookie

    # Повторное использование старого refresh-токена не должно давать сессию.
    client.cookies.set(auth_service.REFRESH_COOKIE_NAME, old_cookie)
    replay = client.post("/api/auth/refresh")
    assert replay.status_code == 401


def test_refresh_without_cookie_rejected(client):
    assert client.post("/api/auth/refresh").status_code == 401


def test_logout_revokes_refresh_session(client, db_session):
    trainer = _make_trainer(db_session)
    email = f"logout-{uuid.uuid4().hex[:6]}@example.com"
    _register_client(client, trainer.id, email=email)
    raw = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]
    client.post("/api/auth/verify-email", json={"token": raw})
    client.post("/api/auth/login", json={"email": email, "password": VALID_PASSWORD})
    cookie = client.cookies.get(auth_service.REFRESH_COOKIE_NAME)

    assert client.post("/api/auth/logout").status_code == 200

    client.cookies.set(auth_service.REFRESH_COOKIE_NAME, cookie)
    assert client.post("/api/auth/refresh").status_code == 401


# ---------------------------------------------------------------------------
# Защита API и админские приглашения
# ---------------------------------------------------------------------------

def test_unverified_user_cannot_access_api(client, db_session):
    trainer = _make_trainer(db_session)
    email = f"noccess-{uuid.uuid4().hex[:6]}@example.com"
    _register_client(client, trainer.id, email=email)

    user = db_session.query(User).filter(User.email == email).one()
    from app.auth import create_access_token

    token = create_access_token(data={"sub": str(user.id)})
    response = client.get("/api/trainer/clients", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_invite_trainer_requires_admin(client, db_session):
    trainer = _make_trainer(db_session)
    email = f"notadmin-{uuid.uuid4().hex[:6]}@example.com"
    _register_client(client, trainer.id, email=email)
    raw = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]
    client.post("/api/auth/verify-email", json={"token": raw})
    login = client.post("/api/auth/login", json={"email": email, "password": VALID_PASSWORD})
    token = login.json()["access_token"]

    response = client.post(
        "/api/admin/trainers/invite",
        json={"email": "newtrainer@example.com", "full_name": "Новый Тренер"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_admin_invite_trainer_creates_account_and_accept_invite_activates(client, db_session):
    admin = User(
        email=f"admin-{uuid.uuid4().hex[:6]}@example.com",
        password_hash=get_password_hash(VALID_PASSWORD),
        full_name="Админ",
        role="admin",
        email_verified=True,
    )
    db_session.add(admin)
    db_session.commit()

    from app.auth import create_access_token

    admin_token = create_access_token(data={"sub": str(admin.id)})
    invited_email = f"invited-{uuid.uuid4().hex[:6]}@example.com"
    invite = client.post(
        "/api/admin/trainers/invite",
        json={"email": invited_email, "full_name": "Приглашённый Тренер"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert invite.status_code == 200

    raw = _token_from_email(client.sent_emails[-1][1])  # type: ignore[attr-defined]
    accept = client.post("/api/auth/accept-invite", json={"token": raw, "password": "N3w!TrainerPass"})
    assert accept.status_code == 200

    login = client.post("/api/auth/login", json={"email": invited_email, "password": "N3w!TrainerPass"})
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "trainer"


def test_public_trainer_list_hides_email(client, db_session):
    _make_trainer(db_session)
    response = client.get("/api/trainers")
    assert response.status_code == 200
    for row in response.json():
        assert set(row) == {"id", "full_name"}
