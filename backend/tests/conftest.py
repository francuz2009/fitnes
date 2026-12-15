"""
Общие фикстуры. Тесты не требуют Postgres и Ollama:
сервисные функции тестируются с MagicMock-сессией.
"""
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


@pytest.fixture
def db():
    """
    Мок SQLAlchemy Session.
    Возвращает объект, у которого .add(), .flush(), .commit(), .query()
    контролируются вручную в каждом тесте.
    """
    session = MagicMock()
    session.add = MagicMock()
    session.flush = MagicMock()
    session.commit = MagicMock()
    session.rollback = MagicMock()
    return session


@pytest.fixture
def make_plan():
    """Фабрика WeeklyPlan-подобных объектов без ORM."""
    def _make(plan_id=1, client_id=1, trainer_id=1, status="draft_ai", plan_data=None):
        plan = MagicMock()
        plan.id = plan_id
        plan.client_id = client_id
        plan.trainer_id = trainer_id
        plan.status = status
        plan.plan_data = plan_data or {"week_number": 1, "days": [], "agent_notes": "", "warnings": []}
        return plan
    return _make