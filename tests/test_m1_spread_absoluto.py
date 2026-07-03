"""TDD tests for M1 — nivel 2.5 spread absoluto de guardias.

Plan spec:
  After Pass 2 (festivos fijados), before Pass 3:
  if m1 enabled: add hard constraint max(total[i] - total[j]) ≤ max_spread
                 for all i, j with _availability(i) > min_disp AND _availability(j) > min_disp.
  If infeasible, retry without M1 + warning + flag en reporte.

Tests:
  1. Con M1 enabled, spread absoluto entre personas con disp>50d es ≤2.
  2. Con M1 enabled, status es OPTIMAL o FEASIBLE.
  3. M1 NO altera spread FdS ni spread festivos (passes 1-2 preserved).
  4. Con M1 disabled (default), comportamiento idéntico a v2.2 (no regression).
  5. Si M1 infactible, degrada a soft con warning (no falla silencioso).
"""

from __future__ import annotations

from datetime import date, timedelta
from io import StringIO
from typing import Any
from unittest.mock import patch

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import CalendarDay
from src.export import _availability
from src.model_v2 import ScheduleModel, build_model
from src.parse_excel import DateRange, Person
from src.solve_v2 import solve_lexicographic_v2


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

WINDOW_START = date(2026, 7, 1)
WINDOW_END = date(2026, 9, 30)  # 92 days


def _days(start: date = WINDOW_START, n: int = 92) -> list[CalendarDay]:
    result = []
    d = start
    for _ in range(n):
        result.append(CalendarDay(date=d, is_weekend=d.weekday() in (5, 6), is_holiday=False))
        d += timedelta(days=1)
    return result


def _person(nombre: str, vac_start: date | None = None, vac_end: date | None = None) -> Person:
    vacs = []
    if vac_start and vac_end:
        vacs = [DateRange(start=vac_start, end=vac_end)]
    return Person(
        nombre=nombre,
        apellido="",
        tipo="adjunto",
        vacaciones=vacs,
        dias_comprometidos=[],
        fecha_inicio=WINDOW_START,
    )


def _minimal_person_pool(n: int = 12) -> list[Person]:
    """n fully-available people (92 days each) — disp > 50 for all.
    Min 12 required for comfortable margin: 92 days * 5/day = 460 shifts;
    max/person ≈ 46 with gap=1; 10 persons is exactly tight (no slack).
    """
    return [_person(f"P{i}") for i in range(n)]


# ---------------------------------------------------------------------------
# Test 1: M1 enabled → spread absoluto ≤2 entre personas disp>50d
# ---------------------------------------------------------------------------

def test_m1_spread_absoluto_enforced():
    """With M1 enabled, total guardias spread ≤2 for people with availability >50 days."""
    days = _days()
    people = _minimal_person_pool()
    sched = build_model(people, days)

    m1_config = {"enabled": True, "max_spread": 2, "min_disp": 50}
    solver, status = solve_lexicographic_v2(sched, m1_config=m1_config)

    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), (
        f"Solver returned infeasible with M1: {solver.status_name(status)}"
    )

    totals = [solver.value(sched.total_guardias[i]) for i in range(len(people))]
    avails = [_availability(p, days) for p in people]

    eligible = [t for t, a in zip(totals, avails) if a > 50]
    assert len(eligible) >= 2, "Need at least 2 eligible people"
    assert max(eligible) - min(eligible) <= 2, (
        f"M1 spread violation: max={max(eligible)}, min={min(eligible)}, "
        f"spread={max(eligible)-min(eligible)} > 2"
    )


# ---------------------------------------------------------------------------
# Test 2: M1 enabled → status OPTIMAL or FEASIBLE
# ---------------------------------------------------------------------------

def test_m1_enabled_feasible():
    """Solver stays feasible when M1 is enabled with reasonable parameters."""
    days = _days()
    people = _minimal_person_pool()
    sched = build_model(people, days)

    m1_config = {"enabled": True, "max_spread": 2, "min_disp": 50}
    solver, status = solve_lexicographic_v2(sched, m1_config=m1_config)

    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), (
        f"Expected OPTIMAL or FEASIBLE, got {solver.status_name(status)}"
    )


# ---------------------------------------------------------------------------
# Test 3: M1 does NOT alter pass-1/pass-2 results (FdS/festivos spread preserved)
# ---------------------------------------------------------------------------

def test_m1_does_not_alter_fds_festivos_spread():
    """M1 constraint is applied after passes 1-2, so FdS/festivos spread is unchanged."""
    days = _days()
    people = _minimal_person_pool()

    # Solve without M1
    sched_base = build_model(people, days)
    solver_base, status_base = solve_lexicographic_v2(sched_base)
    assert status_base in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    fds_base = int(solver_base.objective_value)  # final pass objective, but we need spreads

    # Re-solve to get spread_fds and spread_festivos values
    sched_base2 = build_model(people, days)
    solver_b2, _ = solve_lexicographic_v2(sched_base2)
    fds_no_m1 = solver_b2.value(sched_base2.spread_fds)
    fest_no_m1 = solver_b2.value(sched_base2.spread_festivos)

    # Solve with M1
    sched_m1 = build_model(people, days)
    m1_config = {"enabled": True, "max_spread": 2, "min_disp": 50}
    solver_m1, status_m1 = solve_lexicographic_v2(sched_m1, m1_config=m1_config)
    assert status_m1 in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    fds_with_m1 = solver_m1.value(sched_m1.spread_fds)
    fest_with_m1 = solver_m1.value(sched_m1.spread_festivos)

    assert fds_with_m1 <= fds_no_m1, (
        f"M1 worsened FdS spread: {fds_with_m1} > {fds_no_m1}"
    )
    assert fest_with_m1 <= fest_no_m1, (
        f"M1 worsened festivos spread: {fest_with_m1} > {fest_no_m1}"
    )


# ---------------------------------------------------------------------------
# Test 4: M1 disabled (default) → identical to v2.2 baseline (no regression)
# ---------------------------------------------------------------------------

def test_m1_disabled_no_regression():
    """With M1 disabled (default), behavior is identical to baseline v2.2 solve."""
    days = _days()
    people = _minimal_person_pool()

    # Baseline (no m1_config)
    sched_base = build_model(people, days)
    solver_base, status_base = solve_lexicographic_v2(sched_base)
    assert status_base in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    totals_base = [solver_base.value(sched_base.total_guardias[i]) for i in range(len(people))]

    # Explicit M1 disabled
    sched_off = build_model(people, days)
    m1_off = {"enabled": False, "max_spread": 2, "min_disp": 50}
    solver_off, status_off = solve_lexicographic_v2(sched_off, m1_config=m1_off)
    assert status_off in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    totals_off = [solver_off.value(sched_off.total_guardias[i]) for i in range(len(people))]

    # Both should achieve the same spread (not necessarily same assignment, but same quality)
    spread_base = max(totals_base) - min(totals_base)
    spread_off = max(totals_off) - min(totals_off)
    assert spread_base == spread_off, (
        f"M1 disabled changed spread: base={spread_base}, off={spread_off}"
    )


# ---------------------------------------------------------------------------
# Test 5: M1 infeasible (max_spread=0 forcing impossible) → degrade + warning
# ---------------------------------------------------------------------------

def test_m1_infeasible_degrades_with_warning():
    """If M1 is infeasible (max_spread=0 with asymmetric availability), degrade to soft + emit warning."""
    # 12 people: P11 has 30 days vacation → availability 62 vs 92 days for others.
    # max_spread=0 requires all eligible (disp>50) to have equal total guardias.
    # P11 max ~31 guardias (62/2), but mean if equal = 460/12 ≈ 38 → impossible.
    days = _days()
    people = _minimal_person_pool(11) + [
        _person("P11", vac_start=date(2026, 9, 1), vac_end=date(2026, 9, 30)),  # 30 days vac, 62 disp
    ]
    sched = build_model(people, days)

    # max_spread=0 is impossible: P11 max ~31 guardias but mean ~38 → infeasible
    m1_config = {"enabled": True, "max_spread": 0, "min_disp": 50}

    captured = StringIO()
    import sys
    with patch("sys.stdout", captured):
        solver, status = solve_lexicographic_v2(sched, m1_config=m1_config)

    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), (
        f"Infeasible M1 should retry without M1, got: {solver.status_name(status)}"
    )
    output = captured.getvalue()
    assert "M1" in output or "m1" in output or "spread_absoluto" in output.lower(), (
        f"Expected M1 warning in output, got: {output!r}"
    )
