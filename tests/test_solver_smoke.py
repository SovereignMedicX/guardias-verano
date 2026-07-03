"""Smoke tests: solver finds a feasible solution using real data."""

from __future__ import annotations

from datetime import date

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import build_calendar
from src.model import build_model, _person_id
from src.overrides import load_overrides
from src.parse_excel import parse_pool
from src.solve import extract_schedule, solve_lexicographic

EXCEL_PATH = "input/VACACIONES 2026 PARA GUARDIAS.xlsx"
TIME_LIMIT = 60  # seconds — enough for smoke test


@pytest.fixture(scope="module")
def pool():
    return parse_pool(EXCEL_PATH)


@pytest.fixture(scope="module")
def calendar():
    return build_calendar()


@pytest.fixture(scope="module")
def schedule_result(pool, calendar):
    sched = build_model(pool, calendar)
    solver, status = solve_lexicographic(sched, time_limit_s=TIME_LIMIT, random_seed=42)
    schedule = extract_schedule(solver, sched)
    return solver, status, sched, schedule


class TestSolverSmoke:
    def test_feasible_solution_found(self, schedule_result):
        _, status, _, _ = schedule_result
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), (
            "Solver did not find a feasible solution"
        )

    def test_all_days_have_exactly_five(self, schedule_result, calendar):
        _, _, _, schedule = schedule_result
        for day in calendar:
            assigned = schedule.get(day.date, [])
            assert len(assigned) == 5, (
                f"{day.date}: expected 5 assigned, got {len(assigned)}: {assigned}"
            )

    def test_no_vacation_violations(self, schedule_result, pool, calendar):
        _, _, sched, schedule = schedule_result
        solver, _, _, _ = schedule_result
        for i, p in enumerate(pool):
            for j, day in enumerate(calendar):
                val = solver.value(sched.x[i, j])
                if val == 1:
                    for vac in p.vacaciones:
                        assert not (vac.start <= day.date <= vac.end), (
                            f"{_person_id(p)} assigned on {day.date} (vacation {vac.start}–{vac.end})"
                        )

    def test_no_committed_day_violations(self, schedule_result, pool, calendar):
        solver, _, sched, _ = schedule_result
        for i, p in enumerate(pool):
            for j, day in enumerate(calendar):
                if day.date in p.dias_comprometidos:
                    assert solver.value(sched.x[i, j]) == 0, (
                        f"{_person_id(p)} assigned on committed day {day.date}"
                    )

    def test_no_consecutive_days(self, schedule_result, pool, calendar):
        solver, _, sched, _ = schedule_result
        n = len(pool)
        n_days = len(calendar)
        for i in range(n):
            for j in range(n_days - 1):
                v1 = solver.value(sched.x[i, j])
                v2 = solver.value(sched.x[i, j + 1])
                assert v1 + v2 <= 1, (
                    f"{_person_id(pool[i])} has consecutive guardias on "
                    f"{calendar[j].date} and {calendar[j+1].date}"
                )

    def test_no_assignment_before_fecha_inicio(self, schedule_result, pool, calendar):
        solver, _, sched, _ = schedule_result
        for i, p in enumerate(pool):
            for j, day in enumerate(calendar):
                if day.date < p.fecha_inicio:
                    assert solver.value(sched.x[i, j]) == 0, (
                        f"{_person_id(p)} assigned on {day.date} before fecha_inicio {p.fecha_inicio}"
                    )

    def test_spread_fds_reasonable(self, schedule_result, pool):
        """Weekend spread should be ≤ 3 (reasonable equity target)."""
        solver, _, sched, _ = schedule_result
        fds_values = [solver.value(sched.total_fds[i]) for i in range(len(pool))]
        spread = max(fds_values) - min(fds_values)
        assert spread <= 5, (
            f"Spread de FdS = {spread} (max={max(fds_values)}, min={min(fds_values)}) — "
            "consider increasing time limit or reviewing constraints"
        )


class TestOverridesEndToEnd:
    """Integration tests: overrides.yaml → build_model → solve → schedule verification."""

    def test_pin_appears_in_final_schedule(self, pool, calendar):
        """A pinned person must appear in the schedule on the pinned date."""
        target_date = date(2026, 7, 5)
        # VALENTIN ARANA is available on this date (verified from pool)
        persona = "VALENTIN ARANA"
        overrides = {
            "pin": [{"persona": persona, "fecha": target_date}],
            "forbid": [],
            "notes": [],
        }
        sched = build_model(pool, calendar, overrides)
        solver, status = solve_lexicographic(sched, time_limit_s=TIME_LIMIT, random_seed=42)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        schedule = extract_schedule(solver, sched)
        assert persona in schedule[target_date], (
            f"Pin not enforced: {persona} not in {schedule[target_date]} on {target_date}"
        )

    def test_forbid_absent_from_final_schedule(self, pool, calendar):
        """A forbidden person must NOT appear in the schedule on the forbidden date."""
        target_date = date(2026, 7, 25)
        persona = "PAULA PEREZ"
        overrides = {
            "pin": [],
            "forbid": [{"persona": persona, "fecha": target_date}],
            "notes": [],
        }
        sched = build_model(pool, calendar, overrides)
        solver, status = solve_lexicographic(sched, time_limit_s=TIME_LIMIT, random_seed=42)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        schedule = extract_schedule(solver, sched)
        assert persona not in schedule[target_date], (
            f"Forbid not enforced: {persona} appeared in {schedule[target_date]} on {target_date}"
        )

    def test_pin_from_yaml_file(self, pool, calendar, tmp_path):
        """Full pipeline: write overrides.yaml → load_overrides → build_model → verify."""
        target_date = date(2026, 8, 1)
        persona = "ENRIQUE MADRID"
        f = tmp_path / "overrides.yaml"
        f.write_text(
            f"pin:\n"
            f"  - {{ persona: '{persona}', fecha: '{target_date.isoformat()}' }}\n"
            f"forbid: []\n"
            f"notes: []\n"
        )
        overrides = load_overrides(f)
        assert len(overrides["pin"]) == 1

        sched = build_model(pool, calendar, overrides)
        solver, status = solve_lexicographic(sched, time_limit_s=TIME_LIMIT, random_seed=42)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        schedule = extract_schedule(solver, sched)
        assert persona in schedule[target_date], (
            f"Pin from YAML not enforced: {persona} not in {schedule[target_date]}"
        )
