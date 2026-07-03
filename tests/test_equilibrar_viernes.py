"""TDD tests for Pass 3.7 — equilibrar spread de viernes.

Spec:
  After Pass 3.6 (domingos fixed), before Pass 4 (welfare):
  if equilibrar_viernes: minimise spread_viernes without degrading spread_total,
  spread_sabados or spread_domingos.
  If infeasible: skip with warning, cuadrante unchanged.

Tests:
  1. Con equilibrar_viernes=True, spread_viernes ≤ spread sin el flag.
  2. spread_fds y spread_total no degradados.
  3. Con equilibrar_viernes=False (default), no regression.
  4. Funciona junto a equilibrar_sabados=True y equilibrar_domingos=True sin conflicto.
  5. spread_viernes=None cuando flag=False (variable no construida).
  6. spread_viernes not None cuando flag=True.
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


def _count_fridays(solver, sched) -> list[int]:
    dates = [d.date for d in sched.days]
    friday_idxs = [j for j, d in enumerate(dates) if d.weekday() == 4]
    return [
        sum(solver.value(sched.x[i, j]) for j in friday_idxs)
        for i in range(len(sched.people))
    ]


# ---------------------------------------------------------------------------
# Test 1: spread_viernes no peor que sin el flag
# ---------------------------------------------------------------------------

def test_equilibrar_viernes_reduces_or_preserves_spread():
    days = _days(30)
    people = _pool(12)

    soft_off = {"equilibrar_viernes": False}
    sched_off = build_model(people, days, {}, soft_off)
    solver_off, _ = solve_lexicographic_v2(sched_off, time_limit_s=30)
    vie_off = max(_count_fridays(solver_off, sched_off)) - min(_count_fridays(solver_off, sched_off))

    soft_on = {"equilibrar_viernes": True}
    sched_on = build_model(people, days, {}, soft_on)
    solver_on, status_on = solve_lexicographic_v2(sched_on, time_limit_s=30)
    assert status_on in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    vie_on = max(_count_fridays(solver_on, sched_on)) - min(_count_fridays(solver_on, sched_on))

    assert vie_on <= vie_off


# ---------------------------------------------------------------------------
# Test 2: spread_fds y spread_total no degradados
# ---------------------------------------------------------------------------

def test_equilibrar_viernes_preserves_equity_passes():
    days = _days(30)
    people = _pool(12)

    sched_ref = build_model(people, days, {}, {})
    solver_ref, _ = solve_lexicographic_v2(sched_ref, time_limit_s=30)
    fds_ref = solver_ref.value(sched_ref.spread_fds)
    total_ref = solver_ref.value(sched_ref.spread_total)

    sched_vie = build_model(people, days, {}, {"equilibrar_viernes": True})
    solver_vie, _ = solve_lexicographic_v2(sched_vie, time_limit_s=30)
    fds_vie = solver_vie.value(sched_vie.spread_fds)
    total_vie = solver_vie.value(sched_vie.spread_total)

    assert fds_vie <= fds_ref
    assert total_vie <= total_ref


# ---------------------------------------------------------------------------
# Test 3: flag=False → no regression vs baseline
# ---------------------------------------------------------------------------

def test_equilibrar_viernes_disabled_no_regression():
    days = _days(20)
    people = _pool(10)

    sched_none = build_model(people, days, {}, {})
    solver_none, _ = solve_lexicographic_v2(sched_none, time_limit_s=20)

    sched_off = build_model(people, days, {}, {"equilibrar_viernes": False})
    solver_off, _ = solve_lexicographic_v2(sched_off, time_limit_s=20)

    assert solver_none.value(sched_none.spread_fds) == solver_off.value(sched_off.spread_fds)


# ---------------------------------------------------------------------------
# Test 4: compatible con equilibrar_sabados=True y equilibrar_domingos=True
# ---------------------------------------------------------------------------

def test_equilibrar_viernes_compatible_with_sabados_domingos():
    days = _days(30)
    people = _pool(12)

    soft = {"equilibrar_viernes": True, "equilibrar_sabados": True, "equilibrar_domingos": True}
    sched = build_model(people, days, {}, soft)
    _, status = solve_lexicographic_v2(sched, time_limit_s=30)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# Test 5: spread_viernes=None cuando flag=False
# ---------------------------------------------------------------------------

def test_spread_viernes_none_when_disabled():
    days = _days(14)
    people = _pool(10)
    sched = build_model(people, days, {}, {"equilibrar_viernes": False})
    assert sched.spread_viernes is None


def test_spread_viernes_not_none_when_enabled():
    days = _days(14)
    people = _pool(10)
    sched = build_model(people, days, {}, {"equilibrar_viernes": True})
    assert sched.spread_viernes is not None
