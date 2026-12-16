"""Календарные даты плана: начало недели — локальный понедельник."""
from datetime import datetime, timedelta

from zoneinfo import ZoneInfo

from app.services.plan_service import MOSCOW_TIMEZONE, _start_of_week_offset


def test_week_start_is_local_monday_midnight():
    start = _start_of_week_offset()
    assert isinstance(start, datetime)
    assert start.tzinfo is None
    assert start.weekday() == 0
    assert (start.hour, start.minute, start.second) == (0, 0, 0)


def test_week_start_matches_moscow_calendar():
    now = datetime.now(MOSCOW_TIMEZONE)
    expected = (now - timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=None
    )
    assert _start_of_week_offset() == expected


def test_week_start_offset():
    start = _start_of_week_offset()
    assert _start_of_week_offset(1) == start + timedelta(weeks=1)
    assert _start_of_week_offset(3) == start + timedelta(weeks=3)


def test_timezone_is_moscow():
    assert datetime.now(MOSCOW_TIMEZONE).utcoffset() == timedelta(hours=3)
