"""TDD tests for Pass 4.5 — minimizar densidad máxima en ventana deslizante de 7 días.

Spec:
  After Pass 4 (welfare fixed), before Pass 5:
  if densidad_config["enabled"]: add max-density objective, fix result as hard cap.
  If infeasible/no-solution: skip with warning, cuadrante unchanged.

Tests:
  1. Con densidad_config enabled, max guardias en cualquier ventana 7d ≤ valor mínimo alcanzable.
  2. Con densidad_config enabled, status es OPTIMAL o FEASIBLE.
  3. Passes 1-3 no degradados (spread_fds, spread_festivos, spread_total preservados).
  4. Con densidad_config disabled (default), comportamiento idéntico a sin el flag (no regression).
  5. Si el flag se activa pero el solver ya estaba en mínimo teórico, no rompe.
  6. densidad_config=None se acepta sin error (backward compat).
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


def _person(nombre: str, vac_start: date | None = None, vac_end: date | None = None) -> Person:
    vacs = [DateRange(start=vac_start, end=vac_end)] if vac_start and vac_end else []
    return Person(
        nombre=nombre,
        apellido="",
        tipo="adjunto",
        vacaciones=vacs,
        dias_comprometidos=[],
        fecha_inicio=WINDOW_START,
    )


def _pool(n: int = 12) -> list[Person]:
    return [_person(f"P{i}") for i in range(n)]


def _compute_max_density(solver: cp_model.CpSolver, sched, window: int = 7) -> int:
    """Compute actual max 7-day density from solver solution."""
    n_days = len(sched.days)
    n_people = len(sched.people)
    max_d = 0
    for pi in range(n_people):
        for start in range(n_days - window + 1):
            count = sum(solver.value(sched.x[pi, j]) for j in range(start, start + window))
            if count > max_d:
                max_d = count
    return max_d


# ---------------------------------------------------------------------------
# Test 1: densidad enabled → max 7d density ≤ minimised value
# ---------------------------------------------------------------------------

def test_densidad_enabled_reduces_or_preserves():
    """With densidad enabled, max 7-day density in solution ≤ unconstrained value."""
    days = _days(30)
    people = _pool(12)

    # Solve without density constraint
    sched_off = build_model(people, days, {}, {})
    solver_off, status_off = solve_lexicographic_v2(sched_off, time_limit_s=30)
    assert status_off in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    density_off = _compute_max_density(solver_off, sched_off)

    # Solve with density constraint
    sched_on = build_model(people, days, {}, {})
    solver_on, status_on = solve_lexicographic_v2(
        sched_on, time_limit_s=30, densidad_config={"enabled": True}
    )
    assert status_on in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    density_on = _compute_max_density(solver_on, sched_on)

    assert density_on <= density_off


# ---------------------------------------------------------------------------
# Test 2: densidad enabled → status OPTIMAL or FEASIBLE
# ---------------------------------------------------------------------------

def test_densidad_enabled_feasible():
    days = _days(30)
    people = _pool(12)
    sched = build_model(people, days, {}, {})
    _, status = solve_lexicographic_v2(
        sched, time_limit_s=30, densidad_config={"enabled": True}
    )
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# Test 3: passes 1-3 not degraded
# ---------------------------------------------------------------------------

def test_densidad_preserves_equity_passes():
    """Spread FdS and spread_total from Pass 1 and 3 must not increase."""
    days = _days(30)
    people = _pool(12)

    # Reference without density
    sched_ref = build_model(people, days, {}, {})
    solver_ref, _ = solve_lexicographic_v2(sched_ref, time_limit_s=30)
    fds_ref = solver_ref.value(sched_ref.spread_fds)
    total_ref = solver_ref.value(sched_ref.spread_total)

    # With density
    sched_dens = build_model(people, days, {}, {})
    solver_dens, _ = solve_lexicographic_v2(
        sched_dens, time_limit_s=30, densidad_config={"enabled": True}
    )
    fds_dens = solver_dens.value(sched_dens.spread_fds)
    total_dens = solver_dens.value(sched_dens.spread_total)

    assert fds_dens <= fds_ref
    assert total_dens <= total_ref


# ---------------------------------------------------------------------------
# Test 4: densidad disabled → no regression vs baseline
# ---------------------------------------------------------------------------

def test_densidad_disabled_no_regression():
    """densidad_config={"enabled": False} behaves identically to None."""
    days = _days(20)
    people = _pool(10)

    sched_none = build_model(people, days, {}, {})
    solver_none, status_none = solve_lexicographic_v2(sched_none, time_limit_s=20)

    sched_off = build_model(people, days, {}, {})
    solver_off, status_off = solve_lexicographic_v2(
        sched_off, time_limit_s=20, densidad_config={"enabled": False}
    )

    assert status_none in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    assert status_off in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    # Both should reach same spread_fds (same model, same seed)
    assert solver_none.value(sched_none.spread_fds) == solver_off.value(sched_off.spread_fds)


# ---------------------------------------------------------------------------
# Test 5: densidad enabled at theoretical minimum does not break
# ---------------------------------------------------------------------------

def test_densidad_at_theoretical_minimum():
    """With short window and minimal pool, solver still returns feasible."""
    # 20 days × 5 coverage = 100 slots; 10 people with gap=1 → max ~10/person; 100/10 = 10 ≤ max.
    days = _days(20)
    people = _pool(10)
    sched = build_model(people, days, {}, {})
    _, status = solve_lexicographic_v2(
        sched, time_limit_s=20, densidad_config={"enabled": True}
    )
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# Test 6: densidad_config=None accepted without error (backward compat)
# ---------------------------------------------------------------------------

def test_densidad_none_backward_compat():
    days = _days(20)
    people = _pool(10)
    sched = build_model(people, days, {}, {})
    _, status = solve_lexicographic_v2(sched, time_limit_s=20, densidad_config=None)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
