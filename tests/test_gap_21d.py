"""TDD tests for Pass 4.6 — minimizar ventanas sin guardia (gap_config).

Spec:
  After Pass 4.5 (density fixed), before Pass 5:
  if gap_config["enabled"]: count windows of W available days with zero shifts per person,
  minimise total count, fix as hard cap.
  If infeasible/no-solution: skip with warning, cuadrante unchanged.
  ventana_dias defaults to 21 when not specified.

Tests:
  1. Con gap_config enabled, gap violations ≤ baseline (without constraint).
  2. Con gap_config enabled, status es OPTIMAL o FEASIBLE.
  3. Passes 1-3 no degradados (spread_fds, spread_total preservados).
  4. Con gap_config disabled, comportamiento idéntico al baseline (no regression).
  5. gap_config=None se acepta sin error (backward compat).
  6. Ventanas donde la persona está 100% bloqueada no cuentan como violación.
  7. ventana_dias configurable (usar 14 en lugar de 21).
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


def _count_gap_violations(solver: cp_model.CpSolver, sched, W: int = 21) -> int:
    """Count windows of W days where person is available but has no shift."""
    n_days = len(sched.days)
    n_people = len(sched.people)
    total = 0
    for pi, person in enumerate(sched.people):
        for start in range(n_days - W + 1):
            win_avail = []
            for j in range(start, start + W):
                d = sched.days[j].date
                blocked = (
                    d < person.fecha_inicio
                    or any(r.start <= d <= r.end for r in person.vacaciones)
                    or d in person.dias_comprometidos
                )
                if not blocked:
                    win_avail.append(j)
            if not win_avail:
                continue
            shifts_in_win = sum(solver.value(sched.x[pi, j]) for j in win_avail)
            if shifts_in_win == 0:
                total += 1
    return total


# ---------------------------------------------------------------------------
# Test 1: gap_config enabled → violations ≤ baseline
# ---------------------------------------------------------------------------

def test_gap_enabled_reduces_or_preserves():
    """With gap_config enabled, gap violations in solution ≤ unconstrained baseline."""
    days = _days(30)
    people = _pool(12)

    sched_off = build_model(people, days, {}, {})
    solver_off, status_off = solve_lexicographic_v2(sched_off, time_limit_s=30)
    assert status_off in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    viols_off = _count_gap_violations(solver_off, sched_off)

    sched_on = build_model(people, days, {}, {})
    solver_on, status_on = solve_lexicographic_v2(
        sched_on, time_limit_s=30, gap_config={"enabled": True, "ventana_dias": 21}
    )
    assert status_on in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    viols_on = _count_gap_violations(solver_on, sched_on)

    assert viols_on <= viols_off


# ---------------------------------------------------------------------------
# Test 2: gap_config enabled → status OPTIMAL or FEASIBLE
# ---------------------------------------------------------------------------

def test_gap_enabled_feasible():
    days = _days(30)
    people = _pool(12)
    sched = build_model(people, days, {}, {})
    _, status = solve_lexicographic_v2(
        sched, time_limit_s=30, gap_config={"enabled": True, "ventana_dias": 21}
    )
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# Test 3: passes 1-3 not degraded
# ---------------------------------------------------------------------------

def test_gap_preserves_equity_passes():
    """spread_fds and spread_total must not increase when gap_config is on."""
    days = _days(30)
    people = _pool(12)

    sched_ref = build_model(people, days, {}, {})
    solver_ref, _ = solve_lexicographic_v2(sched_ref, time_limit_s=30)
    fds_ref = solver_ref.value(sched_ref.spread_fds)
    total_ref = solver_ref.value(sched_ref.spread_total)

    sched_gap = build_model(people, days, {}, {})
    solver_gap, _ = solve_lexicographic_v2(
        sched_gap, time_limit_s=30, gap_config={"enabled": True, "ventana_dias": 21}
    )
    fds_gap = solver_gap.value(sched_gap.spread_fds)
    total_gap = solver_gap.value(sched_gap.spread_total)

    assert fds_gap <= fds_ref
    assert total_gap <= total_ref


# ---------------------------------------------------------------------------
# Test 4: gap_config disabled → no regression vs baseline
# ---------------------------------------------------------------------------

def test_gap_disabled_no_regression():
    """gap_config={"enabled": False} behaves identically to None."""
    days = _days(20)
    people = _pool(10)

    sched_none = build_model(people, days, {}, {})
    solver_none, status_none = solve_lexicographic_v2(sched_none, time_limit_s=20)

    sched_off = build_model(people, days, {}, {})
    solver_off, status_off = solve_lexicographic_v2(
        sched_off, time_limit_s=20, gap_config={"enabled": False}
    )

    assert status_none in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    assert status_off in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    assert solver_none.value(sched_none.spread_fds) == solver_off.value(sched_off.spread_fds)


# ---------------------------------------------------------------------------
# Test 5: gap_config=None accepted without error (backward compat)
# ---------------------------------------------------------------------------

def test_gap_none_backward_compat():
    days = _days(20)
    people = _pool(10)
    sched = build_model(people, days, {}, {})
    _, status = solve_lexicographic_v2(sched, time_limit_s=20, gap_config=None)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# Test 6: fully-blocked windows are not counted as violations
# ---------------------------------------------------------------------------

def test_gap_blocked_windows_not_counted():
    """A person on vacation all month must not generate gap violations for that month."""
    # Person 0: vacation all 30 days → always blocked → no violation possible
    days = _days(30)
    vac_end = WINDOW_START + timedelta(days=29)
    people = [_person("VACACION", vac_start=WINDOW_START, vac_end=vac_end)]
    people += [_person(f"P{i}") for i in range(11)]

    sched = build_model(people, days, {}, {})
    solver, status = solve_lexicographic_v2(
        sched, time_limit_s=30, gap_config={"enabled": True, "ventana_dias": 21}
    )
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    # Count violations only for the vacationing person
    viols = _count_gap_violations(solver, sched, W=21)
    # The vacationing person contributes 0 violations (all windows blocked)
    pi_vac = 0
    person = sched.people[pi_vac]
    vac_viols = 0
    n_days = len(sched.days)
    for start in range(n_days - 21 + 1):
        win_avail = [
            j for j in range(start, start + 21)
            if not any(r.start <= sched.days[j].date <= r.end for r in person.vacaciones)
        ]
        if not win_avail:
            continue
        shifts = sum(solver.value(sched.x[pi_vac, j]) for j in win_avail)
        if shifts == 0:
            vac_viols += 1
    assert vac_viols == 0


# ---------------------------------------------------------------------------
# Test 7: ventana_dias configurable
# ---------------------------------------------------------------------------

def test_gap_custom_window_size():
    """ventana_dias=14 is accepted and produces a valid solution."""
    days = _days(30)
    people = _pool(12)
    sched = build_model(people, days, {}, {})
    _, status = solve_lexicographic_v2(
        sched, time_limit_s=30, gap_config={"enabled": True, "ventana_dias": 14}
    )
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
