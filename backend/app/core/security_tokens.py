"""Парольная политика, генерация и хеширование одноразовых токенов.

Секреты (ссылки из письма, refresh-токены) в БД хранятся только как SHA-256:
совпадение по подстроке невозможно, восстановление — нет.
"""
from __future__ import annotations

import hashlib
import re
import secrets

# NIST SP 800-63B: минимум 8 символов для пользовательских паролей,
# максимум — чтобы не дать загрузить сервер дорогим хешем.
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
# bcrypt молча обрезает пароль на 72 байтах — это скрытая потеря энтропии.
MAX_BCRYPT_BYTES = 72

# Раздельные проверки для латиницы и кириллицы: встроенные \w и \W ведут
# себя по-разному, а str.lower() сохраняет ё — надёжнее комбинировать явно.
# Буквы — явными диапазонами (кириллица покрывает все буквы, а не только А-Я).
_UPPER = re.compile(r"[A-Z]|[А-ЯЁ]")
_LOWER = re.compile(r"[a-z]|[а-яё]")
_DIGIT = re.compile(r"[0-9]")
_SPECIAL = re.compile(r"[^A-Za-zА-Яа-яЁё0-9\s]")
# Хвост из цифр и символов: «Password123!» — это тот же частый пароль.
_PASSWORD_DECORATION = re.compile(r"[\d\W_]+$")

_CLASS_CHECKS = (_UPPER, _LOWER, _DIGIT, _SPECIAL)


def _count_classes(password: str) -> int:
    return sum(1 for check in _CLASS_CHECKS if check.search(password))


def _normalized_for_blocklist(password: str) -> str:
    """Убирает цифры и спецсимволы в конце, приводит к нижнему регистру.

    «Password123!» → «password», «Qwerty2026» → «qwerty».
    """
    return _PASSWORD_DECORATION.sub("", password).lower()

# Список самых частых паролей — блокируем независимо от длины.
COMMON_PASSWORDS = frozenset(
    {
        "password", "password1", "password123", "passw0rd", "qwerty", "qwerty123",
        "12345678", "123456789", "1234567890", "iloveyou", "admin123", "administrator",
        "letmein", "welcome", "welcome1", "abc12345", "football", "baseball",
        "monkey123", "dragon123", "sunshine", "princess", "trustno1", "superman",
        "йцукен", "йцукенгш", "пароль", "пароль123", "привет123", "наташа",
        "любовь", "москва123",
    }
)


class PasswordPolicyError(ValueError):
    """Пароль не соответствует политике. Сообщение показывается пользователю."""


def describe_password_requirements() -> dict[str, int | list[str]]:
    """Требования к паролю для отображения в UI."""
    return {
        "min_length": MIN_PASSWORD_LENGTH,
        "max_length": MAX_PASSWORD_LENGTH,
        "classes_required": 3,
        "blocked_common": True,
    }


def validate_password(password: str, *, email: str | None = None) -> None:
    """Проверяет пароль по политике; бросает PasswordPolicyError с причиной.

    Требования: 8–128 символов, не короче 3 классов из 4 (строчные, заглавные,
    цифры, спецсимволы), не из списка частых, не повторяет email и не состоит
    из одного символа.
    """
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"Пароль должен быть не короче {MIN_PASSWORD_LENGTH} символов")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"Пароль должен быть не длиннее {MAX_PASSWORD_LENGTH} символов")
    if len(password.encode("utf-8")) > MAX_BCRYPT_BYTES:
        raise PasswordPolicyError("Пароль слишком длинный: ограничьтесь 72 байтами (≈70 символами)")
    if len(set(password)) < 4:
        raise PasswordPolicyError("Пароль слишком простой: используйте разные символы")

    if _count_classes(password) < 3:
        raise PasswordPolicyError(
            "Пароль должен содержать минимум 3 вида символов: "
            "строчные, заглавные, цифры или спецсимволы"
        )

    lowered = password.lower()
    if lowered in COMMON_PASSWORDS or _normalized_for_blocklist(password) in COMMON_PASSWORDS:
        raise PasswordPolicyError("Этот пароль слишком распространён — выберите другой")
    if email:
        local_part = email.split("@", 1)[0].lower()
        if len(local_part) >= 4 and local_part in lowered:
            raise PasswordPolicyError("Пароль не должен содержать ваш email")


def password_strength_score(password: str) -> int:
    """Оценка 0–4 для индикатора в UI (не заменяет серверную валидацию)."""
    if not password:
        return 0
    score = 0
    if len(password) >= MIN_PASSWORD_LENGTH:
        score += 1
    if len(password) >= 12:
        score += 1
    classes = _count_classes(password)
    if classes >= 3:
        score += 1
    if classes == 4 and len(password) >= 14:
        score += 1
    return min(score, 4)


def generate_token() -> str:
    """Криптостойкий токен для ссылки: 32 байта ≈ 43 символа base64url."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 (hex) от токена — единственный вид, хранимый в БД."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_equal(left: str, right: str) -> bool:
    """Сравнение с постоянным временем — против тайминг-атак."""
    return secrets.compare_digest(left, right)
