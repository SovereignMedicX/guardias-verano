"""92-day window calendar with weekend and holiday flags."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

WINDOW_START = date(2026, 7, 1)
WINDOW_END = date(2026, 9, 30)

# Festivos en ventana 1-jul a 30-sep 2026
# Source: BOE-A-2025-21667 (Resolución fiestas laborales 2026) + DOGV Conselleria
# Verificado 2026-05-19: único festivo nacional/autonómico CV en ventana es 15-ago.
# Festivos locales de Valencia capital (Sant Vicent Màrtir 22-ene, Lunes SV Ferrer)
# caen fuera de ventana. No hay festivos autonómicos CV en jul/sep.
HOLIDAYS: frozenset[date] = frozenset({
    date(2026, 8, 15),  # Asunción de la Virgen — festivo nacional
})


@dataclass(frozen=True)
class CalendarDay:
    date: date
    is_weekend: bool
    is_holiday: bool

    @property
    def is_special(self) -> bool:
        return self.is_weekend or self.is_holiday


def build_calendar() -> list[CalendarDay]:
    """Return the list of all 92 days in the window with flags."""
    days: list[CalendarDay] = []
    d = WINDOW_START
    while d <= WINDOW_END:
        days.append(CalendarDay(
            date=d,
            is_weekend=d.weekday() >= 5,  # 5=Saturday, 6=Sunday
            is_holiday=d in HOLIDAYS,
        ))
        d += timedelta(days=1)
    return days


CALENDAR: list[CalendarDay] = build_calendar()
DATE_INDEX: dict[date, int] = {day.date: i for i, day in enumerate(CALENDAR)}


def is_in_window(d: date) -> bool:
    return WINDOW_START <= d <= WINDOW_END


if __name__ == "__main__":
    cal = build_calendar()
    print(f"Days in window: {len(cal)}")
    weekends = [d for d in cal if d.is_weekend]
    holidays = [d for d in cal if d.is_holiday]
    print(f"Weekend days: {len(weekends)}")
    print(f"Holidays: {[(d.date, 'also weekend' if d.is_weekend else '') for d in holidays]}")
    print(f"Weekend + holiday (unique special days): {len({d for d in cal if d.is_special})}")
