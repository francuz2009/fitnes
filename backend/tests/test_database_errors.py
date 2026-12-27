import asyncio
from types import SimpleNamespace

from sqlalchemy.exc import SQLAlchemyError

from app.main import handle_database_error


def test_missing_table_reports_migration_needed():
    error = SQLAlchemyError()
    error.orig = SimpleNamespace(pgcode="42P01")
    response = asyncio.run(handle_database_error(None, error))
    assert response.status_code == 503
    assert b"Alembic" in response.body


def test_constraint_conflict_is_reported():
    error = SQLAlchemyError()
    error.orig = SimpleNamespace(sqlstate="23503")
    response = asyncio.run(handle_database_error(None, error))
    assert response.status_code == 409


def test_unknown_database_error_remains_500():
    response = asyncio.run(handle_database_error(None, SQLAlchemyError()))
    assert response.status_code == 500
