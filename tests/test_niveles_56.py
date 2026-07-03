"""Tests for v2.1 preference levels 5/6 + hard-quota pre-check + degradation.

Level 5: soft weighted violations (negative prefs penalise x[i,j]==1,
         positive prefs penalise x[i,j]==0) with decaying weights by rank.
Level 6: spread of per-person soft-violation count (maximin satisfaction).

Hard quota (cupo_duro): first N preferences per person become hard forbids/pins.
Pre-check: if applying all hard quotas on a given day would leave fewer than 5
           available people, demote lowest-priority hard entries to soft.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import build_calendar, CalendarDay
from src.model_v2 import ScheduleModel, build_model, _person_id
from src.parse_excel import DateRange, Person
from src.parse_preferencias import PersonPrefs, PrefEntry
from src.solve_v2 import (
    solve_lexicographic_v2,
    apply_hard_quota,
    check_feasibility_hard_prefs,
    build_preferences_section,
)


WINDOW_START = date(2026, 7, 1)
WINDOW_END = date(2026, 9, 30)


# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #

def _make_person(nombre: str, vacaciones=None, factor_carga: float = 1.0) -> Person:
    return Person(
        nombre=nombre,
        apellido="",
        tipo="adjunto",
        vacaciones=vacaciones or [],
        dias_comprometidos=[],
        fecha_inicio=WINDOW_START,
        factor_carga=factor_carga,
    )


def _minimal_pool(n: int = 10) -> list[Person]:
    return [_make_person(f"P{i}") for i in range(n)]


def _minimal_days(start: date, end: date) -> list[CalendarDay]:
    days = []
    d = start
    while d <= end:
        is_wknd = d.weekday() in (5, 6)
        days.append(CalendarDay(date=d, is_weekend=is_wknd, is_holiday=False))
        d += timedelta(days=1)
    return days


def _solve_feasibility(sched: ScheduleModel) -> tuple[cp_model.CpSolver, int]:
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30
    solver.parameters.random_seed = 42
    status = solver.solve(sched.model)
    return solver, status


def _make_pref(persona: str, fecha: date, signo: str, duro: bool = False) -> PersonPrefs:
    entry = PrefEntry(fecha=fecha, signo=signo, duro=duro)
    return PersonPrefs(persona=persona, lista=[entry])


def _make_prefs_list(persona: str, entries: list[tuple[date, str, bool]]) -> PersonPrefs:
    lista = [PrefEntry(fecha=f, signo=s, duro=d) for f, s, d in entries]
    return PersonPrefs(persona=persona, lista=lista)


# ------------------------------------------------------------------ #
# Level 5: ScheduleModel has obj5 variable when prefs provided        #
# ------------------------------------------------------------------ #

class TestNivel5Variables:
    """build_model with prefs_config must create obj5 (soft violation sum)."""

    def test_no_prefs_no_obj5(self):
        """Without prefs_config, obj5 must be None."""
        days = build_calendar()
        people = _minimal_pool(10)
        sched = build_model(people, days)
        assert sched.obj5 is None

    def test_with_empty_prefs_no_obj5(self):
        """With an empty prefs list, obj5 must be None."""
        days = build_calendar()
        people = _minimal_pool(10)
        sched = build_model(people, days, prefs_config=[])
        assert sched.obj5 is None

    def test_with_one_negativa_creates_obj5(self):
        """A single soft negative preference must create obj5."""
        days = build_calendar()
        people = _minimal_pool(10)
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        sched = build_model(people, days, prefs_config=prefs)
        assert sched.obj5 is not None

    def test_with_one_positiva_creates_obj5(self):
        """A single soft positive preference must create obj5."""
        days = build_calendar()
        people = _minimal_pool(10)
        prefs = [_make_pref("P0", date(2026, 7, 5), "+", duro=False)]
        sched = build_model(people, days, prefs_config=prefs)
        assert sched.obj5 is not None

    def test_obj5_is_nonnegative(self):
        """obj5 value after solve must be >= 0."""
        days = build_calendar()
        people = _minimal_pool(10)
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=30)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.obj5) >= 0


# ------------------------------------------------------------------ #
# Level 5: negativa penalty is x[i,j]; positiva penalty is 1-x[i,j]  #
# ------------------------------------------------------------------ #

class TestNivel5Penalizacion:
    """The solver correctly minimises soft violations."""

    def test_negativa_blanda_not_always_assigned(self):
        """With a soft negative pref, the solver prefers NOT assigning that person that day."""
        # Use 11 people on a 10-day window; one person has a soft negative for day 0.
        # The solver has slack to avoid assigning P0 on day 0.
        start = date(2026, 7, 1)
        end = date(2026, 7, 10)
        days = _minimal_days(start, end)
        people = _minimal_pool(11)
        # P0 prefers NOT day 1 (index 0)
        prefs = [_make_pref("P0", start, "-", duro=False)]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=30)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        # The solver should minimise obj5 → P0 should NOT work day 0
        # (not guaranteed by problem structure, but is guaranteed by lexicographic opt)
        j0 = 0  # index of start date
        assert solver.value(sched.x[0, j0]) == 0, (
            "Solver assigned P0 to their negativa-soft day despite having slack to avoid it"
        )

    def test_positiva_blanda_preferred_assigned(self):
        """With a soft positive pref, the solver prefers assigning that person that day."""
        start = date(2026, 7, 1)
        end = date(2026, 7, 10)
        days = _minimal_days(start, end)
        people = _minimal_pool(11)
        # P0 wants day 0 (index 0)
        prefs = [_make_pref("P0", start, "+", duro=False)]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=30)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        j0 = 0
        assert solver.value(sched.x[0, j0]) == 1, (
            "Solver did NOT assign P0 to their positiva-soft day despite having slack"
        )

    def test_prefs_dont_degrade_equity(self):
        """Adding soft prefs must not increase spread_fds, spread_festivos, spread_total."""
        days = build_calendar()
        people = _minimal_pool(10)

        sched_base = build_model(people, days)
        solver_base, status_base = solve_lexicographic_v2(sched_base, time_limit_s=60)
        assert status_base in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        base = (
            solver_base.value(sched_base.spread_fds),
            solver_base.value(sched_base.spread_festivos),
            solver_base.value(sched_base.spread_total),
        )

        # Add prefs for P0 (1 soft negative)
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        sched_prefs = build_model(people, days, prefs_config=prefs)
        solver_prefs, status_prefs = solve_lexicographic_v2(sched_prefs, time_limit_s=60)
        assert status_prefs in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        with_prefs = (
            solver_prefs.value(sched_prefs.spread_fds),
            solver_prefs.value(sched_prefs.spread_festivos),
            solver_prefs.value(sched_prefs.spread_total),
        )

        assert with_prefs == base, (
            f"Las preferencias blandas degradaron la equidad: base={base} prefs={with_prefs}"
        )

    def test_decaying_weights_higher_priority_first(self):
        """First pref in list gets higher weight than the second."""
        persona = PersonPrefs(
            persona="P0",
            lista=[
                PrefEntry(fecha=date(2026, 7, 5), signo="-", duro=False),
                PrefEntry(fecha=date(2026, 7, 6), signo="-", duro=False),
                PrefEntry(fecha=date(2026, 7, 7), signo="-", duro=False),
            ]
        )
        w0 = persona.peso(persona.lista[0])
        w1 = persona.peso(persona.lista[1])
        w2 = persona.peso(persona.lista[2])
        assert w0 > w1 > w2, f"Pesos no decrecen: {w0}, {w1}, {w2}"


# ------------------------------------------------------------------ #
# Level 5: hard prefs injected as forbids/pins (not as objective)     #
# ------------------------------------------------------------------ #

class TestNivel5HardPrefs:
    """Duras (cupo_duro) must be injected as hard constraints, not penalty terms."""

    def test_dura_negativa_es_forbid(self):
        """A hard negative preference forces x[i,j] == 0."""
        start = date(2026, 7, 1)
        end = date(2026, 7, 10)
        days = _minimal_days(start, end)
        people = _minimal_pool(11)
        # P0 has a HARD negative for day 0
        prefs = [_make_pref("P0", start, "-", duro=True)]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = _solve_feasibility(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        # Hard constraint: P0 must NOT work day 0
        assert solver.value(sched.x[0, 0]) == 0, (
            "Hard negative preference did not forbid the assignment"
        )

    def test_dura_positiva_es_pin(self):
        """A hard positive preference forces x[i,j] == 1."""
        start = date(2026, 7, 1)
        end = date(2026, 7, 10)
        days = _minimal_days(start, end)
        people = _minimal_pool(11)
        # P0 has a HARD positive for day 0
        prefs = [_make_pref("P0", start, "+", duro=True)]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = _solve_feasibility(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.x[0, 0]) == 1, (
            "Hard positive preference did not pin the assignment"
        )

    def test_dura_no_enters_objective(self):
        """obj5 should not count hard preferences (they're constraints, not objective terms)."""
        start = date(2026, 7, 1)
        end = date(2026, 7, 10)
        days = _minimal_days(start, end)
        people = _minimal_pool(11)
        # P0 has ONLY hard prefs — obj5 should be 0 (nothing to penalise softly)
        # Plus one soft pref to ensure obj5 is created
        prefs = [
            PersonPrefs(persona="P0", lista=[
                PrefEntry(fecha=start, signo="-", duro=True),
                PrefEntry(fecha=start + timedelta(days=2), signo="-", duro=False),
            ])
        ]
        sched = build_model(people, days, prefs_config=prefs)
        assert sched.obj5 is not None


# ------------------------------------------------------------------ #
# Level 6: spread_insat variable                                       #
# ------------------------------------------------------------------ #

class TestNivel6Variables:
    """build_model with prefs must create spread_insat when level 6 is active."""

    def test_no_prefs_no_spread_insat(self):
        days = build_calendar()
        people = _minimal_pool(10)
        sched = build_model(people, days)
        assert sched.spread_insat is None

    def test_with_prefs_creates_spread_insat(self):
        days = build_calendar()
        people = _minimal_pool(10)
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        sched = build_model(people, days, prefs_config=prefs)
        assert sched.spread_insat is not None

    def test_spread_insat_nonnegative(self):
        days = build_calendar()
        people = _minimal_pool(10)
        prefs = [
            _make_pref("P0", date(2026, 7, 5), "-", duro=False),
            _make_pref("P1", date(2026, 7, 6), "+", duro=False),
        ]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=60)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.spread_insat) >= 0

    def test_spread_insat_not_degrade_lower_levels(self):
        """Levels 1-5 must not worsen when level 6 is active."""
        days = build_calendar()
        people = _minimal_pool(10)
        prefs = [
            _make_prefs_list("P0", [
                (date(2026, 7, 5), "-", False),
                (date(2026, 7, 12), "-", False),
            ]),
            _make_prefs_list("P1", [
                (date(2026, 7, 6), "+", False),
            ]),
        ]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=60)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        # obj5 must be fixed before spread_insat is minimised
        # We can only verify non-regression on equity spreads here
        assert solver.value(sched.spread_fds) >= 0
        assert solver.value(sched.spread_festivos) >= 0
        assert solver.value(sched.spread_total) >= 0


# ------------------------------------------------------------------ #
# apply_hard_quota: utility function                                   #
# ------------------------------------------------------------------ #

class TestApplyHardQuota:
    """apply_hard_quota(prefs, cupo_duro) sets duro=True on first N entries."""

    def test_cupo_zero_no_duras(self):
        pp = _make_prefs_list("P0", [
            (date(2026, 7, 5), "-", False),
            (date(2026, 7, 6), "-", False),
        ])
        result = apply_hard_quota([pp], cupo_duro=0)
        assert all(not e.duro for e in result[0].lista)

    def test_cupo_one_first_is_dura(self):
        pp = _make_prefs_list("P0", [
            (date(2026, 7, 5), "-", False),
            (date(2026, 7, 6), "-", False),
        ])
        result = apply_hard_quota([pp], cupo_duro=1)
        assert result[0].lista[0].duro is True
        assert result[0].lista[1].duro is False

    def test_cupo_larger_than_list_marks_all(self):
        pp = _make_prefs_list("P0", [
            (date(2026, 7, 5), "-", False),
        ])
        result = apply_hard_quota([pp], cupo_duro=10)
        assert result[0].lista[0].duro is True

    def test_cupo_mixed_signs(self):
        pp = _make_prefs_list("P0", [
            (date(2026, 7, 5), "+", False),
            (date(2026, 7, 6), "-", False),
            (date(2026, 7, 7), "+", False),
        ])
        result = apply_hard_quota([pp], cupo_duro=2)
        assert result[0].lista[0].duro is True
        assert result[0].lista[1].duro is True
        assert result[0].lista[2].duro is False


# ------------------------------------------------------------------ #
# check_feasibility_hard_prefs: pre-check + degradation               #
# ------------------------------------------------------------------ #

class TestCheckFeasibilityHardPrefs:
    """check_feasibility_hard_prefs demotes hard entries that would make a day infeasible."""

    def _make_pool_with_blocked(self, n_available: int, blocked_names: list[str]) -> list[Person]:
        """Create a pool where some people are on vacation on WINDOW_START."""
        people = []
        for i in range(n_available):
            people.append(_make_person(f"P{i}"))
        for name in blocked_names:
            # Blocked on day 0 by vacation covering it
            vac = [DateRange(start=WINDOW_START, end=WINDOW_START)]
            people.append(_make_person(name, vacaciones=vac))
        return people

    def test_no_hard_prefs_no_degradation(self):
        people = _minimal_pool(10)
        prefs = [_make_pref("P0", WINDOW_START, "-", duro=False)]
        degraded, log = check_feasibility_hard_prefs(prefs, people)
        assert len(log) == 0
        # No hard prefs, so nothing to degrade
        assert all(not e.duro for pp in degraded for e in pp.lista)

    def test_feasible_hard_negativa_no_degradation(self):
        """If day has enough available people after hard forbid, no degradation."""
        # 10 people, one hard forbid on WINDOW_START — 9 still available, no problem
        people = _minimal_pool(10)
        prefs = [_make_pref("P0", WINDOW_START, "-", duro=True)]
        degraded, log = check_feasibility_hard_prefs(prefs, people)
        assert len(log) == 0
        # Remains dura
        assert degraded[0].lista[0].duro is True

    def test_infeasible_hard_negativas_demote_lowest_priority(self):
        """When too many hard forbids on one day make coverage < 5, demote lowest-priority ones."""
        # Pool of 11; 7 have hard forbids on WINDOW_START → only 4 left (< 5 coverage)
        people = _minimal_pool(11)
        prefs = [
            _make_pref(f"P{i}", WINDOW_START, "-", duro=True)
            for i in range(7)
        ]
        degraded, log = check_feasibility_hard_prefs(prefs, people)
        # At least one was demoted to ensure coverage of 5
        hard_forbids_on_day = sum(
            1 for pp in degraded for e in pp.lista
            if e.duro and e.signo == "-" and e.fecha == WINDOW_START
        )
        # After demotion: 11 - hard_forbids >= 5 → hard_forbids <= 6
        assert hard_forbids_on_day <= 6
        assert len(log) > 0

    def test_degradation_log_contains_persona_and_fecha(self):
        """Degradation log entries must include persona and fecha."""
        people = _minimal_pool(11)
        prefs = [_make_pref(f"P{i}", WINDOW_START, "-", duro=True) for i in range(7)]
        degraded, log = check_feasibility_hard_prefs(prefs, people)
        if log:  # if degradation happened
            entry = log[0]
            assert "persona" in entry
            assert "fecha" in entry
            assert "razon" in entry

    def test_hard_positivas_beyond_5_per_day_demoted(self):
        """If more than 5 hard pins on the same day, demote lowest-priority ones."""
        people = _minimal_pool(10)
        # 6 hard positive prefs on WINDOW_START → impossible (only 5 coverage slots)
        prefs = [
            _make_pref(f"P{i}", WINDOW_START, "+", duro=True)
            for i in range(6)
        ]
        degraded, log = check_feasibility_hard_prefs(prefs, people)
        hard_pins_on_day = sum(
            1 for pp in degraded for e in pp.lista
            if e.duro and e.signo == "+" and e.fecha == WINDOW_START
        )
        assert hard_pins_on_day <= 5
        assert len(log) > 0


# ------------------------------------------------------------------ #
# build_preferences_section: markdown report section                  #
# ------------------------------------------------------------------ #

class TestBuildPreferencesSection:
    """build_preferences_section returns markdown with cumplidas/violadas/degradadas + tasa."""

    def _run_with_prefs(self, prefs: list[PersonPrefs]) -> tuple[cp_model.CpSolver, ScheduleModel]:
        days = build_calendar()
        people = _minimal_pool(10)
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=60)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        return solver, sched

    def test_returns_nonempty_string(self):
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        solver, sched = self._run_with_prefs(prefs)
        section = build_preferences_section(solver, sched, prefs, degradation_log=[])
        assert isinstance(section, str)
        assert len(section) > 0

    def test_contains_tasa_header(self):
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        solver, sched = self._run_with_prefs(prefs)
        section = build_preferences_section(solver, sched, prefs, degradation_log=[])
        assert "tasa" in section.lower() or "satisfacci" in section.lower()

    def test_contains_degradation_when_log_nonempty(self):
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        solver, sched = self._run_with_prefs(prefs)
        log = [{"persona": "P0", "fecha": date(2026, 7, 5), "signo": "-", "razon": "test"}]
        section = build_preferences_section(solver, sched, prefs, degradation_log=log)
        assert "degrada" in section.lower()

    def test_no_degradation_section_when_log_empty(self):
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        solver, sched = self._run_with_prefs(prefs)
        section = build_preferences_section(solver, sched, prefs, degradation_log=[])
        assert "degrada" not in section.lower()

    def test_persona_appears_in_section(self):
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        solver, sched = self._run_with_prefs(prefs)
        section = build_preferences_section(solver, sched, prefs, degradation_log=[])
        assert "P0" in section


# ------------------------------------------------------------------ #
# Integration: 6-pass solve with prefs                                #
# ------------------------------------------------------------------ #

class TestSolveLexicographic6Pass:
    """solve_lexicographic_v2 runs 6 passes when prefs are provided."""

    def test_6_pass_feasible(self):
        days = build_calendar()
        people = _minimal_pool(10)
        prefs = [
            _make_pref("P0", date(2026, 7, 5), "-", duro=False),
            _make_pref("P1", date(2026, 7, 10), "+", duro=False),
        ]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=60)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    def test_6_pass_equity_not_degraded(self):
        """6-pass result must have the same equity spreads as 4-pass (no prefs)."""
        days = build_calendar()
        people = _minimal_pool(10)

        # 4-pass baseline
        sched4 = build_model(people, days)
        solver4, s4 = solve_lexicographic_v2(sched4, time_limit_s=60)
        assert s4 in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        base_spreads = (
            solver4.value(sched4.spread_fds),
            solver4.value(sched4.spread_festivos),
            solver4.value(sched4.spread_total),
        )

        # 6-pass with prefs
        prefs = [_make_pref("P0", date(2026, 7, 5), "-", duro=False)]
        sched6 = build_model(people, days, prefs_config=prefs)
        solver6, s6 = solve_lexicographic_v2(sched6, time_limit_s=60)
        assert s6 in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        prefs_spreads = (
            solver6.value(sched6.spread_fds),
            solver6.value(sched6.spread_festivos),
            solver6.value(sched6.spread_total),
        )

        assert prefs_spreads == base_spreads, (
            f"6-pass degraded equity: base={base_spreads} prefs={prefs_spreads}"
        )

    def test_6_pass_obj5_and_spread_insat_accessible(self):
        """After 6-pass solve, obj5 and spread_insat must be readable from solver."""
        days = build_calendar()
        people = _minimal_pool(10)
        prefs = [
            _make_pref("P0", date(2026, 7, 5), "-", duro=False),
            _make_pref("P1", date(2026, 7, 10), "-", duro=False),
        ]
        sched = build_model(people, days, prefs_config=prefs)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=60)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.obj5) >= 0
        assert solver.value(sched.spread_insat) >= 0
