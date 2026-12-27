"""Парольная политика: границы, классы символов, частые пароли, связь с email.

Тексты ошибок на русском не проверяем: кодировка консоли Windows их искажает.
Проверяем сам факт отказа и тип исключения.
"""
import pytest

from app.core.security_tokens import (
    MAX_BCRYPT_BYTES,
    PasswordPolicyError,
    generate_token,
    hash_token,
    password_strength_score,
    validate_password,
)


@pytest.mark.parametrize(
    "password",
    ["Str0ng!Pass", "Abcdefg1_Two", "невероятно1надёжный!", "Ab1!Ab1!Ab1!"],
)
def test_valid_passwords_pass(password: str) -> None:
    validate_password(password)


@pytest.mark.parametrize(
    "password",
    [
        "Ab1!",                 # короче минимума
        "aaaaaaaaaaaa",         # один класс символов
        "password",             # короткий и частый
        "Password1",            # 2 класса: нет спецсимвола
        "password123",          # 2 класса и частый
        "Qwerty123",            # 2 класса, частый в основании
        "abcdefgh",             # только строчные и длина на границе
    ],
)
def test_weak_passwords_rejected(password: str) -> None:
    with pytest.raises(PasswordPolicyError):
        validate_password(password)


def test_common_password_with_decoration_blocked() -> None:
    # «Password123!» — тот же частый пароль, добитый цифрами и «!».
    with pytest.raises(PasswordPolicyError):
        validate_password("Password123!")


def test_password_longer_than_bcrypt_limit_rejected() -> None:
    too_long = "Aa1!" * 20
    assert len(too_long.encode("utf-8")) > MAX_BCRYPT_BYTES
    with pytest.raises(PasswordPolicyError):
        validate_password(too_long)


def test_password_containing_email_local_part_rejected() -> None:
    with pytest.raises(PasswordPolicyError):
        validate_password("ivan.petrov1!A", email="ivan.petrov@example.com")


def test_strength_score_is_monotonic() -> None:
    assert password_strength_score("") == 0
    assert password_strength_score("abc") < password_strength_score("Abcdefg1")
    assert password_strength_score("Abcdefg1!Hijkl") == 4


def test_tokens_are_unique_and_hashed_one_way() -> None:
    first, second = generate_token(), generate_token()
    assert first != second
    assert len(hash_token(first)) == 64
    assert hash_token(first) == hash_token(first)
    assert first not in hash_token(first)
