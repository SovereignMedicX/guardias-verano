"""TDD tests for Pass 3.6 — equilibrar spread de domingos.

Spec:
  After Pass 3.5 (sabados fixed), before Pass 4 (welfare):
  if equilibrar_domingos: minimise spread_domingos without degrading spread_total or spread_sabados.
  If infeasible: skip with warning, cuadrante unchanged.

Tests:
  1. Con equilibrar_domingos=True, spread_domingos ≤ spread sin el flag.
  2. spread_fds y spread_total no degradados.
  3. Con equilibrar_domingos=False (default), no regression.
  4. Funciona junto a equilibrar_sabados=True sin conflicto.
  5. spread_domingos=None cuando flag=False (variable no construida).
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import CalendarDay
from src.model_v2 import build_model
from src.parse_excel import DateRange, Person
from src.solve_v2 import solve_lexicographic_v2

WINDOW_START = date(2026, 7, 1)


def _days(n: int = 30) -> list[CalendarDay]:
    result = []
    d = WINDOW_START
    for _ in range(n):
        result.append(CalendarDay(date=d, is_weekend=d.weekday() in (5, 6), is_holiday=False))
        d += timedelta(days=1)
    return result


def _person(nombre: str) -> Person:
    return Person(
        nombre=nombre, apellido="", tipo="adjunto",
        vacaciones=[], dias_comprometidos=[], fecha_inicio=WINDOW_START,
    )


def _pool(n: int = 12) -> list[Person]:
    return [_person(f"P{i}") for i in range(n)]


def _count_sundays(solver, sched) -> list[int]:
    """Return per-person sunday count from solver solution."""
    dates = [d.date for d in sched.days]
    sunday_idxs = [j for j, d in enumerate(dates) if d.weekday() == 6]
    return [
        sum(solver.value(sched.x[i, j]) for j in sunday_idxs)
        for i in range(len(sched.people))
    ]


# ---------------------------------------------------------------------------
# Test 1: spread_domingos no peor que sin el flag
# ---------------------------------------------------------------------------

def test_equilibrar_domingos_reduces_or_preserves_spread():
    days = _days(30)
    people = _pool(12)

    soft_off = {"equilibrar_domingos": False}
    sched_off = build_model(people, days, {}, soft_off)
    solver_off, _ = solve_lexicographic_v2(sched_off, time_limit_s=30)
    dom_off = max(_count_sundays(solver_off, sched_off)) - min(_count_sundays(solver_off, sched_off))

    soft_on = {"equilibrar_domingos": True}
    sched_on = build_model(people, days, {}, soft_on)
    solver_on, status_on = solve_lexicographic_v2(sched_on, time_limit_s=30)
    assert status_on in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    dom_on = max(_count_sundays(solver_on, sched_on)) - min(_count_sundays(solver_on, sched_on))

    assert dom_on <= dom_off


# ---------------------------------------------------------------------------
# Test 2: spread_fds y spread_total no degradados
# ---------------------------------------------------------------------------

def test_equilibrar_domingos_preserves_equity_passes():
    days = _days(30)
    people = _pool(12)

    sched_ref = build_model(people, days, {}, {})
    solver_ref, _ = solve_lexicographic_v2(sched_ref, time_limit_s=30)
    fds_ref = solver_ref.value(sched_ref.spread_fds)
    total_ref = solver_ref.value(sched_ref.spread_total)

    sched_dom = build_model(people, days, {}, {"equilibrar_domingos": True})
    solver_dom, _ = solve_lexicographic_v2(sched_dom, time_limit_s=30)
    fds_dom = solver_dom.value(sched_dom.spread_fds)
    total_dom = solver_dom.value(sched_dom.spread_total)

    assert fds_dom <= fds_ref
    assert total_dom <= total_ref


# ---------------------------------------------------------------------------
# Test 3: flag=False → no regression vs baseline
# ---------------------------------------------------------------------------

def test_equilibrar_domingos_disabled_no_regression():
    days = _days(20)
    people = _pool(10)

    sched_none = build_model(people, days, {}, {})
    solver_none, _ = solve_lexicographic_v2(sched_none, time_limit_s=20)

    sched_off = build_model(people, days, {}, {"equilibrar_domingos": False})
    solver_off, _ = solve_lexicographic_v2(sched_off, time_limit_s=20)

    assert solver_none.value(sched_none.spread_fds) == solver_off.value(sched_off.spread_fds)


# ---------------------------------------------------------------------------
# Test 4: compatible con equilibrar_sabados=True
# ---------------------------------------------------------------------------

def test_equilibrar_domingos_compatible_with_sabados():
    days = _days(30)
    people = _pool(12)

    soft = {"equilibrar_sabados": True, "equilibrar_domingos": True}
    sched = build_model(people, days, {}, soft)
    _, status = solve_lexicographic_v2(sched, time_limit_s=30)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# Test 5: spread_domingos=None cuando flag=False
# ---------------------------------------------------------------------------

def test_spread_domingos_none_when_disabled():
    days = _days(14)
    people = _pool(10)
    sched = build_model(people, days, {}, {"equilibrar_domingos": False})
    assert sched.spread_domingos is None


def test_spread_domingos_not_none_when_enabled():
    days = _days(14)
    people = _pool(10)
    sched = build_model(people, days, {}, {"equilibrar_domingos": True})
    assert sched.spread_domingos is not None
