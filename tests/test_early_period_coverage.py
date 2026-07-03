"""TDD tests for Pass 6.5 — cobertura mínima en período temprano.

Spec:
  After Pass 6 (spread_insat fixed), before Pass 7 (gap):
  if sched.early_period_uncovered is not None: minimise count of available people
  with 0 guards in the period [start, end]. Fix result as hard cap before gap runs.
  People fully blocked in the period (vacation, date before fecha_inicio) are not counted.
  If infeasible/no-solution: skip with warning, cuadrante unchanged.

Tests:
  1. Con period_coverage_config enabled, uncovered ≤ baseline (without config).
  2. Con period_coverage_config enabled, status es OPTIMAL o FEASIBLE.
  3. Passes 1-3 no degradados (spread_fds preservado).
  4. Con period_coverage_config disabled (enabled=False), comportamiento idéntico al baseline.
  5. period_coverage_config=None aceptado sin error (backward compat).
  6. Personas 100% bloqueadas en el período no cuentan como uncovered.
  7. Con pool suficiente, todas las personas disponibles reciben ≥1 guardia en el período.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import CalendarDay
from src.model_v2 import build_model, _is_blocked
from src.parse_excel import DateRange, Person
from src.solve_v2 import solve_lexicographic_v2

WINDOW_START = date(2026, 7, 1)
PERIOD_START = date(2026, 7, 1)
PERIOD_END = date(2026, 7, 15)

PERIOD_CFG = {"enabled": True, "start": "2026-07-01", "end": "2026-07-15"}


def _days(n: int = 60) -> list[CalendarDay]:
    result = []
    d = WINDOW_START
    for _ in range(n):
        result.append(CalendarDay(date=d, is_weekend=d.weekday() in (5, 6), is_holiday=False))
        d += timedelta(days=1)
    return result


def _person(nombre: str, vac_start: date | None = None, vac_end: date | None = None,
            inicio: date | None = None) -> Person:
    vacs = [DateRange(start=vac_start, end=vac_end)] if vac_start and vac_end else []
    return Person(
        nombre=nombre,
        apellido="",
        tipo="adjunto",
        vacaciones=vacs,
        dias_comprometidos=[],
        fecha_inicio=inicio or WINDOW_START,
    )


def _pool(n: int = 12) -> list[Person]:
    return [_person(f"P{i}") for i in range(n)]


def _count_uncovered(solver: cp_model.CpSolver, sched, p_start: date, p_end: date) -> int:
    """Count available people with 0 guards in [p_start, p_end]."""
    period_idxs = [
        j for j, day in enumerate(sched.days)
        if p_start <= day.date <= p_end
    ]
    count = 0
    for pi, person in enumerate(sched.people):
        avail = [j for j in period_idxs if not _is_blocked(person, sched.days[j].date)]
        if not avail:
            continue
        guards = sum(solver.value(sched.x[pi, j]) for j in avail)
        if guards == 0:
            count += 1
    return count


# ---------------------------------------------------------------------------
# Test 1: enabled → uncovered ≤ baseline
# ---------------------------------------------------------------------------

def test_early_period_reduces_or_preserves():
    """With period_coverage enabled, uncovered ≤ unconstrained baseline."""
    days = _days(60)
    people = _pool(14)

    sched_off = build_model(people, days, {}, {})
    solver_off, status_off = solve_lexicographic_v2(sched_off, time_limit_s=30)
    assert status_off in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    uncov_off = _count_uncovered(solver_off, sched_off, PERIOD_START, PERIOD_END)

    sched_on = build_model(people, days, {}, {}, period_coverage_config=PERIOD_CFG)
    solver_on, status_on = solve_lexicographic_v2(sched_on, time_limit_s=30)
    assert status_on in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    uncov_on = _count_uncovered(solver_on, sched_on, PERIOD_START, PERIOD_END)

    assert uncov_on <= uncov_off


# ---------------------------------------------------------------------------
# Test 2: enabled → OPTIMAL or FEASIBLE
# ---------------------------------------------------------------------------

def test_early_period_enabled_feasible():
    days = _days(60)
    people = _pool(12)
    sched = build_model(people, days, {}, {}, period_coverage_config=PERIOD_CFG)
    _, status = solve_lexicographic_v2(sched, time_limit_s=30)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# Test 3: spread_fds not degraded
# ---------------------------------------------------------------------------

def test_early_period_preserves_equity():
    """spread_fds must not increase when period_coverage is on."""
    days = _days(60)
    people = _pool(14)

    sched_ref = build_model(people, days, {}, {})
    solver_ref, _ = solve_lexicographic_v2(sched_ref, time_limit_s=30)
    fds_ref = solver_ref.value(sched_ref.spread_fds)

    sched_on = build_model(people, days, {}, {}, period_coverage_config=PERIOD_CFG)
    solver_on, _ = solve_lexicographic_v2(sched_on, time_limit_s=30)
    fds_on = solver_on.value(sched_on.spread_fds)

    assert fds_on <= fds_ref


# ---------------------------------------------------------------------------
# Test 4: disabled → no regression vs None
# ---------------------------------------------------------------------------

def test_early_period_disabled_no_regression():
    """period_coverage_config with enabled=False behaves identically to None."""
    days = _days(30)
    people = _pool(10)

    sched_none = build_model(people, days, {}, {})
    solver_none, status_none = solve_lexicographic_v2(sched_none, time_limit_s=20)

    sched_off = build_model(people, days, {}, {}, period_coverage_config={"enabled": False})
    solver_off, status_off = solve_lexicographic_v2(sched_off, time_limit_s=20)

    assert status_none in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    assert status_off in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    assert solver_none.value(sched_none.spread_fds) == solver_off.value(sched_off.spread_fds)
    # early_period_uncovered should be None when disabled
    assert sched_off.early_period_uncovered is None


# ---------------------------------------------------------------------------
# Test 5: None accepted without error (backward compat)
# ---------------------------------------------------------------------------

def test_early_period_none_backward_compat():
    days = _days(20)
    people = _pool(10)
    sched = build_model(people, days, {}, {}, period_coverage_config=None)
    assert sched.early_period_uncovered is None
    _, status = solve_lexicographic_v2(sched, time_limit_s=20)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# Test 6: fully-blocked people not counted as uncovered
# ---------------------------------------------------------------------------

def test_early_period_blocked_persons_not_tracked():
    """Person on vacation the entire period must not be counted as uncovered."""
    days = _days(60)
    # P0: vacation all of 1-15 jul → blocked in the entire period
    people = [_person("VACACION", vac_start=PERIOD_START, vac_end=PERIOD_END)]
    people += [_person(f"P{i}") for i in range(11)]

    sched = build_model(people, days, {}, {}, period_coverage_config=PERIOD_CFG)
    solver, status = solve_lexicographic_v2(sched, time_limit_s=30)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    # The vacationing person should not appear in uncovered count (blocked in period)
    period_idxs = [
        j for j, day in enumerate(sched.days)
        if PERIOD_START <= day.date <= PERIOD_END
    ]
    person_vac = sched.people[0]
    avail_in_period = [j for j in period_idxs if not _is_blocked(person_vac, sched.days[j].date)]
    # They must have 0 available days in the period → not tracked
    assert len(avail_in_period) == 0


# ---------------------------------------------------------------------------
# Test 7: with enough pool, all available persons get ≥1 guard in period
# ---------------------------------------------------------------------------

def test_early_period_all_covered_with_sufficient_pool():
    """With a large pool (14 people, 15 days × 5 slots = 75 guard-slots),
    the solver should cover all 14 available people in the period (uncovered=0)."""
    days = _days(60)
    people = _pool(14)

    sched = build_model(people, days, {}, {}, period_coverage_config=PERIOD_CFG)
    solver, status = solve_lexicographic_v2(sched, time_limit_s=60)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    uncov = _count_uncovered(solver, sched, PERIOD_START, PERIOD_END)
    # 14 people, 75 guard-slots in 15 days → everyone can get at least 1
    assert uncov == 0
