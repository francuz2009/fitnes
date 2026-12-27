"""auth hardening: email verification, refresh sessions, one-time tokens

Revision ID: a1f4c9d2e7b3
Revises: 72eb13718a06
Create Date: 2026-12-22

Добавляет:
- users.email_verified / email_verified_at / must_change_password;
- auth_sessions (серверные refresh-сессии, хранится только SHA-256);
- one_time_tokens (подтверждение почты, сброс пароля, приглашение тренера).

Существующие пользователи помечаются подтверждёнными: иначе все текущие
аккаунты пилота разом потеряли бы доступ к данным.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'a1f4c9d2e7b3'
down_revision: Union[str, Sequence[str], None] = '72eb13718a06'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table: str, column: str) -> bool:
    conn = op.get_bind()
    result = conn.execute(sa.text(
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_name = :t AND column_name = :c"
    ), {"t": table, "c": column}).fetchone()
    return result is not None


def _table_exists(table: str) -> bool:
    conn = op.get_bind()
    result = conn.execute(sa.text(
        "SELECT 1 FROM information_schema.tables "
        "WHERE table_name = :t AND table_schema = 'public'"
    ), {"t": table}).fetchone()
    return result is not None


def upgrade() -> None:
    # 1. Подтверждение почты в users
    if not _column_exists('users', 'email_verified'):
        op.add_column(
            'users',
            sa.Column('email_verified', sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    if not _column_exists('users', 'email_verified_at'):
        op.add_column('users', sa.Column('email_verified_at', sa.DateTime(), nullable=True))
    if not _column_exists('users', 'must_change_password'):
        op.add_column(
            'users',
            sa.Column('must_change_password', sa.Boolean(), nullable=False, server_default=sa.false()),
        )

    # Существующие аккаунты считаем подтверждёнными — иначе пилот теряет доступ.
    op.execute(
        "UPDATE users SET email_verified = true, email_verified_at = NOW() "
        "WHERE email_verified = false"
    )

    # 2. Серверные refresh-сессии
    if not _table_exists('auth_sessions'):
        op.create_table(
            'auth_sessions',
            sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
            sa.Column('token_hash', sa.String(64), nullable=False, unique=True),
            sa.Column('user_agent', sa.String(255), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('expires_at', sa.DateTime(), nullable=False),
            sa.Column('revoked_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_auth_sessions_id', 'auth_sessions', ['id'])
        op.create_index('ix_auth_sessions_user_id', 'auth_sessions', ['user_id'])
        op.create_index('ix_auth_sessions_token_hash', 'auth_sessions', ['token_hash'], unique=True)
        op.create_index('ix_auth_sessions_expires_at', 'auth_sessions', ['expires_at'])
        op.create_index('ix_auth_sessions_user_active', 'auth_sessions', ['user_id', 'revoked_at'])

    # 3. Одноразовые токены из писем
    if not _table_exists('one_time_tokens'):
        purpose_enum = sa.Enum(
            'email_verification',
            'password_reset',
            'trainer_invite',
            name='onetimetokenpurposeenum',
        )
        op.create_table(
            'one_time_tokens',
            sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
            sa.Column('token_hash', sa.String(64), nullable=False, unique=True),
            sa.Column('purpose', purpose_enum, nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('expires_at', sa.DateTime(), nullable=False),
            sa.Column('consumed_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_one_time_tokens_id', 'one_time_tokens', ['id'])
        op.create_index('ix_one_time_tokens_user_id', 'one_time_tokens', ['user_id'])
        op.create_index('ix_one_time_tokens_token_hash', 'one_time_tokens', ['token_hash'], unique=True)
        op.create_index('ix_one_time_tokens_expires_at', 'one_time_tokens', ['expires_at'])
        op.create_index('ix_one_time_tokens_lookup', 'one_time_tokens', ['token_hash', 'purpose'])


def downgrade() -> None:
    if _table_exists('one_time_tokens'):
        op.drop_table('one_time_tokens')
        sa.Enum(name='onetimetokenpurposeenum').drop(op.get_bind(), checkfirst=True)

    if _table_exists('auth_sessions'):
        op.drop_table('auth_sessions')

    if _column_exists('users', 'must_change_password'):
        op.drop_column('users', 'must_change_password')
    if _column_exists('users', 'email_verified_at'):
        op.drop_column('users', 'email_verified_at')
    if _column_exists('users', 'email_verified'):
        op.drop_column('users', 'email_verified')
