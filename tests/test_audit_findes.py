"""Tests for the post-solve weekend-pattern audit (audit_finde_patterns).

The audit verifies the emergent rule "if you work a Sunday, you also work the
previous Friday" — i.e. weekend damage is concentrated in a single V-S-D slot
rather than scattered. It is informational, not a hard constraint: the model
does not enforce it, but the report flags any violation so a future change
(disabling B1, real preferences, manual overrides) cannot silently break it.

Two violation types:
  - dom_sin_vie: a Sunday worked without its preceding Friday.
  - vie_solo:    a Friday worked as the ONLY day of an otherwise-virgin slot.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import CalendarDay
from src.model_v2 import ScheduleModel, build_model
from src.parse_excel import Person
from src.solve_v2 import audit_finde_patterns

WINDOW_START = date(2026, 7, 1)


def _make_person(nombre: str, fecha_inicio=None) -> Person:
    return Person(
        nombre=nombre,
        apellido="",
        tipo="adjunto",
        vacaciones=[],
        dias_comprometidos=[],
        fecha_inicio=fecha_inicio or WINDOW_START,
    )


def _minimal_days(start: date, end: date) -> list[CalendarDay]:
    days = []
    d = start
    while d <= end:
        days.append(CalendarDay(date=d, is_weekend=d.weekday() in (5, 6), is_holiday=False))
        d += timedelta(days=1)
    return days


def _solve_forced(people, days, forced: dict[tuple[int, int], int]):
    """Build a B1 model and force x[i,j] to specific values, then solve for feasibility."""
    sched = build_model(people, days, soft_config={"concentrar_findes": True})
    for (i, j), val in forced.items():
        sched.model.add(sched.x[i, j] == val)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30
    solver.parameters.random_seed = 42
    status = solver.solve(sched.model)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    return solver, sched


# First weekend slot in a window starting 1-jul-2026 (Wed):
#   idx 2 = Fri 3-jul, idx 3 = Sat 4-jul, idx 4 = Sun 5-jul
VIE0, SAB0, DOM0 = 2, 3, 4


class TestAuditFindePatterns:
    def test_clean_schedule_no_violations(self):
        """A schedule where Sundays always pair with their Friday reports 0 violations."""
        # 15 people, 3 weeks. Force person 0 into VIE+DOM of slot 0 (the clean pattern).
        days = _minimal_days(date(2026, 7, 1), date(2026, 7, 21))
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {(0, VIE0): 1, (0, DOM0): 1, (0, SAB0): 0})
        result = audit_finde_patterns(solver, sched, days)
        # Person 0 has a clean VIE+DOM; no dom_sin_vie nor vie_solo from them.
        assert all(v["persona"] != "P0" for v in result["dom_sin_vie"])
        assert all(v["persona"] != "P0" for v in result["vie_solo"])

    def test_sunday_without_friday_detected(self):
        """Forcing a Sunday with the Friday forbidden triggers a dom_sin_vie violation."""
        days = _minimal_days(date(2026, 7, 1), date(2026, 7, 21))
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {(0, DOM0): 1, (0, VIE0): 0})
        result = audit_finde_patterns(solver, sched, days)
        # The forced Sunday-without-Friday on 5-jul must appear. Other slots are
        # left free, so the solver may add more — we assert the forced one is caught.
        hits = [v for v in result["dom_sin_vie"] if v["persona"] == "P0"]
        assert any(h["fecha"] == date(2026, 7, 5) for h in hits)

    def test_lonely_friday_detected(self):
        """A Friday worked with Saturday and Sunday forbidden triggers a vie_solo violation."""
        days = _minimal_days(date(2026, 7, 1), date(2026, 7, 21))
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(
            people, days, {(0, VIE0): 1, (0, SAB0): 0, (0, DOM0): 0}
        )
        result = audit_finde_patterns(solver, sched, days)
        hits = [v for v in result["vie_solo"] if v["persona"] == "P0"]
        assert len(hits) == 1
        assert hits[0]["fecha"] == date(2026, 7, 3)

    def test_returns_counts(self):
        """Result exposes integer totals for the report header."""
        days = _minimal_days(date(2026, 7, 1), date(2026, 7, 21))
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {(0, DOM0): 1, (0, VIE0): 0})
        result = audit_finde_patterns(solver, sched, days)
        assert result["n_dom_sin_vie"] == len(result["dom_sin_vie"])
        assert result["n_vie_solo"] == len(result["vie_solo"])
        assert result["n_dom_sin_vie"] >= 1
