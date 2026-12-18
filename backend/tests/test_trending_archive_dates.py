from datetime import date
import pytest
from fastapi import HTTPException

from app.api.v1.endpoints.trending import _resolve_archive_dates


def test_last_7_days_includes_today_and_six_previous_days():
    start, end = _resolve_archive_dates("7d", None, None, today=date(2026, 12, 17))
    assert start == date(2026, 12, 11)
    assert end == date(2026, 12, 17)


def test_last_year_is_limited_to_365_calendar_days():
    start, end = _resolve_archive_dates("365d", None, None, today=date(2026, 12, 17))
    assert (end - start).days == 364


def test_custom_range_is_inclusive_and_validated():
    start, end = _resolve_archive_dates("custom", date(2026, 1, 1), date(2026, 1, 31))
    assert start == date(2026, 1, 1)
    assert end == date(2026, 1, 31)


def test_custom_range_requires_both_dates():
    with pytest.raises(HTTPException) as exc:
        _resolve_archive_dates("custom", date(2026, 1, 1), None)
    assert exc.value.status_code == 422


def test_custom_range_rejects_more_than_365_days():
    with pytest.raises(HTTPException) as exc:
        _resolve_archive_dates("custom", date(2025, 1, 1), date(2026, 1, 1))
    assert exc.value.status_code == 422
