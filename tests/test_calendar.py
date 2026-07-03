"""Tests for calendar_data.py — 92-day window with flags."""

from datetime import date

from src.calendar_data import build_calendar, WINDOW_START, WINDOW_END, HOLIDAYS


def test_window_length():
    cal = build_calendar()
    assert len(cal) == 92


def test_window_bounds():
    cal = build_calendar()
    assert cal[0].date == WINDOW_START
    assert cal[-1].date == WINDOW_END


def test_weekends_count():
    cal = build_calendar()
    weekends = [d for d in cal if d.is_weekend]
    # Jul: 4 full weeks = 8 weekend days (4 Sat + 4 Sun) + Jul 4=Sat, 5=Sun → 26 weekends in 31 days
    # Exact count: verify >=26 (roughly 2/7 * 92)
    assert 26 <= len(weekends) <= 28


def test_15_agosto_is_holiday():
    cal = build_calendar()
    aug15 = next(d for d in cal if d.date == date(2026, 8, 15))
    assert aug15.is_holiday


def test_15_agosto_is_also_weekend():
    # 15 Aug 2026 is a Saturday
    assert date(2026, 8, 15).weekday() == 5  # Saturday


def test_no_other_holidays():
    cal = build_calendar()
    holidays = [d for d in cal if d.is_holiday]
    assert len(holidays) == 1
    assert holidays[0].date == date(2026, 8, 15)


def test_july_1_is_wednesday():
    assert date(2026, 7, 1).weekday() == 2  # Wednesday


def test_september_30_is_wednesday():
    assert date(2026, 9, 30).weekday() == 2  # Wednesday


def test_saturday_flag():
    cal = build_calendar()
    sat = next(d for d in cal if d.date == date(2026, 7, 4))  # First Saturday
    assert sat.is_weekend


def test_friday_not_weekend():
    cal = build_calendar()
    fri = next(d for d in cal if d.date == date(2026, 7, 3))  # Friday
    assert not fri.is_weekend
