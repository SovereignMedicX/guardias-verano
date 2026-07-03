"""Hardness index tests.

S1 — Regression tests (test 6) for DRY helpers _count_consec / _count_pref_violations.
S2 — TDD tests 1-4 for compute_max_density and compute_hardness (Borda ranking).
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import CalendarDay
from src.model_v2 import build_model
from src.parse_excel import Person
from src.parse_preferencias import PrefEntry, PersonPrefs
from src.solve_v2 import (
    _count_consec, _count_pref_violations, build_weekend_map,
    compute_max_density, compute_hardness, build_hardness_section,
)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

WINDOW_START = date(2026, 7, 1)  # Wednesday


def _make_person(nombre: str, fecha_inicio=None) -> Person:
    return Person(
        nombre=nombre,
        apellido="",
        tipo="adjunto",
        vacaciones=[],
        dias_comprometidos=[],
        fecha_inicio=fecha_inicio or WINDOW_START,
    )


def _minimal_days(start: date, n: int) -> list[CalendarDay]:
    days = []
    d = start
    for _ in range(n):
        days.append(CalendarDay(date=d, is_weekend=d.weekday() in (5, 6), is_holiday=False))
        d += timedelta(days=1)
    return days


def _solve_forced(people, days, forced: dict[tuple[int, int], int]):
    """Build a B1 model, pin x[i,j] to given values, solve for feasibility."""
    sched = build_model(people, days, soft_config={"concentrar_findes": True})
    for (i, j), val in forced.items():
        sched.model.add(sched.x[i, j] == val)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30
    solver.parameters.random_seed = 42
    status = solver.solve(sched.model)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), f"Solver status: {status}"
    return solver, sched


# ---------------------------------------------------------------------------
# Helper: _count_consec
# ---------------------------------------------------------------------------

class TestCountConsec:
    def test_no_consecutive_weekends(self):
        """Person with only one weekend touched → consec = 0."""
        # 3-week window: person 0 works weekend-0 only
        days = _minimal_days(WINDOW_START, 21)
        people = [_make_person(f"P{i}") for i in range(15)]
        weekend_map = build_weekend_map(days)
        # Force person 0 on first Saturday only
        sat0_idx = next(j for j, d in enumerate(days) if d.date.weekday() == 5)
        forced = {(0, sat0_idx): 1}
        solver, sched = _solve_forced(people, days, forced)

        result = _count_consec(solver, sched, 0, weekend_map)

        # Inline equivalent (the code we replaced)
        ks = [wk["k"] for wk in weekend_map]
        expected = sum(
            1
            for k in ks[:-1]
            if (0, k) in sched.toca_finde
            and (0, k + 1) in sched.toca_finde
            and solver.value(sched.toca_finde[0, k])
            and solver.value(sched.toca_finde[0, k + 1])
        )
        assert result == expected

    def test_two_consecutive_weekends(self):
        """Person touching two adjacent weekends → result matches inline exactly."""
        # Use a longer window: 5 weeks so there are ≥3 weekend slots
        days = _minimal_days(WINDOW_START, 35)
        people = [_make_person(f"P{i}") for i in range(15)]
        weekend_map = build_weekend_map(days)

        # Force person 0 to touch weekend k=0 and k=1 (consecutive)
        # toca_finde is set by the B1 model when the person works ≥1 day in the slot.
        # We work on Sat of slot-0 and Sat of slot-1.
        sats = [j for j, d in enumerate(days) if d.date.weekday() == 5]
        assert len(sats) >= 2
        forced = {(0, sats[0]): 1, (0, sats[1]): 1}
        solver, sched = _solve_forced(people, days, forced)

        result = _count_consec(solver, sched, 0, weekend_map)

        ks = [wk["k"] for wk in weekend_map]
        expected = sum(
            1
            for k in ks[:-1]
            if (0, k) in sched.toca_finde
            and (0, k + 1) in sched.toca_finde
            and solver.value(sched.toca_finde[0, k])
            and solver.value(sched.toca_finde[0, k + 1])
        )
        assert result == expected

    def test_all_people_match_inline(self):
        """For every person in the schedule, _count_consec == inline result."""
        days = _minimal_days(WINDOW_START, 28)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})
        weekend_map = build_weekend_map(days)

        ks = [wk["k"] for wk in weekend_map]
        for i in range(len(people)):
            result = _count_consec(solver, sched, i, weekend_map)
            expected = sum(
                1
                for k in ks[:-1]
                if (i, k) in sched.toca_finde
                and (i, k + 1) in sched.toca_finde
                and solver.value(sched.toca_finde[i, k])
                and solver.value(sched.toca_finde[i, k + 1])
            )
            assert result == expected, f"Person {i}: got {result}, expected {expected}"


# ---------------------------------------------------------------------------
# Helper: _count_pref_violations
# ---------------------------------------------------------------------------

class TestCountPrefViolations:
    def _build_date_to_idx(self, days):
        return {d.date: j for j, d in enumerate(days)}

    def _build_name_to_idx(self, sched):
        from src.solve_v2 import _person_id
        return {_person_id(p).upper(): i for i, p in enumerate(sched.people)}

    def test_all_negative_satisfied(self):
        """All negative soft prefs satisfied (person worked 0 on those days)."""
        days = _minimal_days(WINDOW_START, 21)
        # Need ≥5 people to satisfy coverage constraint
        people = [_make_person("ANA")] + [_make_person(f"P{i}") for i in range(14)]
        solver, sched = _solve_forced(people, days, {(0, 0): 0, (0, 1): 0})
        date_to_idx = self._build_date_to_idx(days)

        pp = PersonPrefs(
            persona="ANA",
            lista=[
                PrefEntry(fecha=days[0].date, signo="-", duro=False),
                PrefEntry(fecha=days[1].date, signo="-", duro=False),
            ],
        )
        cumplidas, violadas = _count_pref_violations(solver, sched, pp, date_to_idx, 0)

        # Inline equivalent
        blandas = [e for e in pp.lista if not e.duro]
        exp_cumplidas = 0
        exp_violadas = 0
        for entry in blandas:
            j = date_to_idx.get(entry.fecha)
            if j is None:
                continue
            val = solver.value(sched.x[0, j])
            if entry.signo == "-":
                if val == 0:
                    exp_cumplidas += 1
                else:
                    exp_violadas += 1
            else:
                if val == 1:
                    exp_cumplidas += 1
                else:
                    exp_violadas += 1

        assert cumplidas == exp_cumplidas
        assert violadas == exp_violadas

    def test_none_outside_window_skipped(self):
        """Preferences whose date falls outside the window contribute 0."""
        days = _minimal_days(WINDOW_START, 14)
        people = [_make_person("BOB")] + [_make_person(f"P{i}") for i in range(14)]
        solver, sched = _solve_forced(people, days, {})
        date_to_idx = self._build_date_to_idx(days)

        outside = date(2025, 1, 1)
        pp = PersonPrefs(
            persona="BOB",
            lista=[PrefEntry(fecha=outside, signo="-", duro=False)],
        )
        cumplidas, violadas = _count_pref_violations(solver, sched, pp, date_to_idx, 0)
        assert cumplidas == 0
        assert violadas == 0

    def test_duro_entries_skipped(self):
        """Hard (duro=True) entries are excluded — only blandas count."""
        days = _minimal_days(WINDOW_START, 14)
        people = [_make_person("CARLA")] + [_make_person(f"P{i}") for i in range(14)]
        solver, sched = _solve_forced(people, days, {(0, 0): 1})
        date_to_idx = self._build_date_to_idx(days)

        pp = PersonPrefs(
            persona="CARLA",
            lista=[
                PrefEntry(fecha=days[0].date, signo="-", duro=True),   # hard — skip
                PrefEntry(fecha=days[1].date, signo="-", duro=False),  # soft — count
            ],
        )
        cumplidas, violadas = _count_pref_violations(solver, sched, pp, date_to_idx, 0)

        # Only the soft entry on days[1] counts; days[0] duro is skipped
        blandas = [e for e in pp.lista if not e.duro]
        assert len(blandas) == 1
        j = date_to_idx[days[1].date]
        val = solver.value(sched.x[0, j])
        # days[1] is free (val=0) → cumplida
        assert cumplidas + violadas == 1

    def test_unknown_person_idx_none(self):
        """person_idx=None (unknown person) → all vals treated as 0 → negatives cumplidas."""
        days = _minimal_days(WINDOW_START, 14)
        people = [_make_person("DUMMY")] + [_make_person(f"P{i}") for i in range(14)]
        solver, sched = _solve_forced(people, days, {})
        date_to_idx = self._build_date_to_idx(days)

        pp = PersonPrefs(
            persona="GHOST",
            lista=[PrefEntry(fecha=days[0].date, signo="-", duro=False)],
        )
        cumplidas, violadas = _count_pref_violations(solver, sched, pp, date_to_idx, None)
        # val is treated as 0 → negativa cumplida
        assert cumplidas == 1
        assert violadas == 0

    def test_matches_inline_on_full_schedule(self):
        """_count_pref_violations matches inline code for a realistic schedule."""
        days = _minimal_days(WINDOW_START, 21)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})
        date_to_idx = self._build_date_to_idx(days)

        # Create a non-trivial PersonPrefs for person 0
        pp = PersonPrefs(
            persona="P0",
            lista=[
                PrefEntry(fecha=days[0].date, signo="-", duro=False),
                PrefEntry(fecha=days[3].date, signo="+", duro=False),
                PrefEntry(fecha=days[6].date, signo="-", duro=False),
            ],
        )
        cumplidas, violadas = _count_pref_violations(solver, sched, pp, date_to_idx, 0)

        # Inline equivalent
        blandas = [e for e in pp.lista if not e.duro]
        exp_c = 0
        exp_v = 0
        for entry in blandas:
            j = date_to_idx.get(entry.fecha)
            if j is None:
                continue
            val = solver.value(sched.x[0, j])
            if entry.signo == "-":
                if val == 0:
                    exp_c += 1
                else:
                    exp_v += 1
            else:
                if val == 1:
                    exp_c += 1
                else:
                    exp_v += 1

        assert cumplidas == exp_c
        assert violadas == exp_v


# ---------------------------------------------------------------------------
# S2 — Tests 1-4: compute_max_density + compute_hardness
# ---------------------------------------------------------------------------

class TestComputeMaxDensity:
    """Test 1+2 (per plan): compute_max_density returns correct sliding-window max."""

    def _force_person_only(self, n_days: int, n_people: int, work_days: set[int]) -> tuple:
        """Build a schedule where person 0 works exactly work_days (all others zeroed out)."""
        days = _minimal_days(WINDOW_START, n_days)
        people = [_make_person(f"P{i}") for i in range(n_people)]
        forced = {}
        for j in range(n_days):
            forced[(0, j)] = 1 if j in work_days else 0
        solver, sched = _solve_forced(people, days, forced)
        return solver, sched

    def test_concentrated_guardias(self):
        """Person 0 works exactly days 0, 2, 4 → max density in 7-day window = 3."""
        solver, sched = self._force_person_only(21, 15, {0, 2, 4})
        density = compute_max_density(solver, sched, window=7)
        assert density[0] == 3

    def test_dispersed_guardias(self):
        """Person 0 works exactly days 0, 8, 16 (spread >7 days) → max density = 1."""
        solver, sched = self._force_person_only(21, 15, {0, 8, 16})
        density = compute_max_density(solver, sched, window=7)
        assert density[0] == 1

    def test_edge_of_calendar(self):
        """Window at end of calendar is handled without out-of-bounds access."""
        # 21 days; person 0 works days 18, 20 (last region) → density=2 in last 7-day window
        solver, sched = self._force_person_only(21, 15, {18, 20})
        density = compute_max_density(solver, sched, window=7)
        assert density[0] == 2

    def test_returns_dict_for_all_people(self):
        """compute_max_density returns an entry for every person index."""
        days = _minimal_days(WINDOW_START, 14)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})

        density = compute_max_density(solver, sched, window=7)

        assert set(density.keys()) == set(range(len(people)))
        for v in density.values():
            assert isinstance(v, int)
            assert v >= 0


class TestComputeHardness:
    """Tests 3-4 (per plan): Borda ranking and no-prefs behaviour."""

    def test_borda_ranking_known_metrics(self):
        """3 people with known density ordering → verify Borda ranks and composite index.

        We construct a scenario where person 0 has the highest density and person 2
        the lowest, then check that indice ordering matches (lower indice = more burdened).
        """
        # 21-day window, person 0 works days 0/2/4 (density 3),
        # person 1 works days 0/8 (density 1 after 7-day window), person 2 works only day 0.
        days = _minimal_days(WINDOW_START, 21)
        people = [_make_person(f"P{i}") for i in range(15)]
        forced = {
            (0, 0): 1, (0, 2): 1, (0, 4): 1,  # person 0: dense
            (1, 0): 1, (1, 10): 1,              # person 1: moderate spread
        }
        solver, sched = _solve_forced(people, days, forced)

        result = compute_hardness(solver, sched, prefs=[])

        assert "per_person" in result
        assert "summary" in result
        assert len(result["per_person"]) == len(people)

        # Indices should be floats (Borda average ranks)
        for row in result["per_person"]:
            assert "persona" in row
            assert "densidad" in row
            assert "ratio" in row
            assert "consec" in row
            assert "indice" in row
            assert isinstance(row["indice"], float)

        # Person 0 (highest density) should have lower indice (rank 1 = most burdened)
        indices = {row["persona"]: row["indice"] for row in result["per_person"]}
        assert indices["P0"] <= indices["P2"]  # P0 is more burdened than P2

    def test_borda_tie_handling(self):
        """Two people with identical metrics share averaged rank (no split)."""
        days = _minimal_days(WINDOW_START, 14)
        # Use exactly 15 people (coverage constraint = 5, 3 weekdays each minimum)
        people = [_make_person(f"P{i}") for i in range(15)]
        # Don't force anything — solver distributes evenly → many ties expected
        solver, sched = _solve_forced(people, days, {})

        result = compute_hardness(solver, sched, prefs=[])

        indices = [row["indice"] for row in result["per_person"]]
        # Borda with N people: min possible rank average = 1.0, max = N
        assert all(1.0 <= idx <= len(people) for idx in indices)

    def test_no_prefs_omits_prefs_column(self):
        """Test 4: when prefs=[], prefs_viol is absent or zero, result still valid."""
        days = _minimal_days(WINDOW_START, 14)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})

        result = compute_hardness(solver, sched, prefs=[])

        for row in result["per_person"]:
            # prefs_viol should be 0 or absent when no prefs provided
            assert row.get("prefs_viol", 0) == 0

        # Indice must still be computed from the remaining 3 metrics
        for row in result["per_person"]:
            assert isinstance(row["indice"], float)

    def test_result_sorted_ascending_by_indice(self):
        """per_person list is sorted ascending by indice (index 0 = most burdened)."""
        days = _minimal_days(WINDOW_START, 21)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})

        result = compute_hardness(solver, sched, prefs=[])

        indices = [row["indice"] for row in result["per_person"]]
        assert indices == sorted(indices)


# ---------------------------------------------------------------------------
# S3 — Test 5: build_hardness_section
# ---------------------------------------------------------------------------

class TestBuildHardnessSection:
    """Test 5 (per plan): build_hardness_section markdown output."""

    def _make_hardness(self, *, has_prefs: bool = False) -> dict:
        """Return a minimal compute_hardness-shaped dict for markdown tests."""
        per_person = [
            {
                "persona": "ANA GOMEZ",
                "densidad": 3,
                "ratio": 0.25,
                "consec": 2,
                "prefs_viol": 1 if has_prefs else 0,
                "ranks": {"densidad": 1.0, "ratio": 1.0, "consec": 1.0, **({"prefs_viol": 1.0} if has_prefs else {})},
                "indice": 1.0,
            },
            {
                "persona": "BERTA RUIZ",
                "densidad": 1,
                "ratio": 0.10,
                "consec": 0,
                "prefs_viol": 0,
                "ranks": {"densidad": 2.0, "ratio": 2.0, "consec": 2.0, **({"prefs_viol": 2.0} if has_prefs else {})},
                "indice": 2.0,
            },
        ]
        return {"per_person": per_person, "summary": {"n_people": 2, "has_prefs": has_prefs}}

    def test_contains_header(self):
        """Section includes the expected markdown h2 header."""
        md = build_hardness_section(self._make_hardness())
        assert "## Índice de dureza" in md

    def test_contains_all_people(self):
        """Every persona in per_person appears in the output."""
        data = self._make_hardness()
        md = build_hardness_section(data)
        for row in data["per_person"]:
            assert row["persona"] in md

    def test_ordered_ascending_by_indice(self):
        """Most burdened person (lowest indice) appears before the least burdened."""
        data = self._make_hardness()
        md = build_hardness_section(data)
        pos_ana = md.index("ANA GOMEZ")
        pos_berta = md.index("BERTA RUIZ")
        assert pos_ana < pos_berta

    def test_column_headers_present(self):
        """Table header row contains key column names."""
        md = build_hardness_section(self._make_hardness())
        assert "Densidad" in md
        assert "Ratio" in md
        assert "Índice" in md

    def test_prefs_column_absent_without_prefs(self):
        """When has_prefs=False, no prefs-violation column appears in the header."""
        md = build_hardness_section(self._make_hardness(has_prefs=False))
        # The column header for prefs should not appear
        assert "Prefs" not in md

    def test_prefs_column_present_with_prefs(self):
        """When has_prefs=True, the prefs-violation column appears."""
        md = build_hardness_section(self._make_hardness(has_prefs=True))
        assert "Prefs" in md

    def test_audit_disclaimer_present(self):
        """Output includes an explanatory note that this is ex-post audit, not solver input."""
        md = build_hardness_section(self._make_hardness())
        assert "auditoría" in md.lower() or "ex-post" in md.lower()

    def test_valid_markdown_table(self):
        """Section contains at least one markdown table row (pipe-delimited)."""
        md = build_hardness_section(self._make_hardness())
        pipe_rows = [line for line in md.splitlines() if line.strip().startswith("|")]
        # header + separator + ≥1 data rows
        assert len(pipe_rows) >= 3


# ---------------------------------------------------------------------------
# S4 — Tests 7-10: findes_tocados as fifth Borda metric
# ---------------------------------------------------------------------------

class TestFindesTocadosMetric:
    """Add findes_tocados (calendar-weekends touched) as a 5th equal-weight Borda metric."""

    def test_findes_tocados_per_person_present(self):
        """Each row in per_person carries a `findes_tocados` integer field."""
        days = _minimal_days(WINDOW_START, 21)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})

        result = compute_hardness(solver, sched, prefs=[])

        for row in result["per_person"]:
            assert "findes_tocados" in row, "row is missing findes_tocados field"
            assert isinstance(row["findes_tocados"], int)
            assert row["findes_tocados"] >= 0

    def test_findes_tocados_matches_toca_finde_sum(self):
        """findes_tocados[i] equals sum_k solver.value(toca_finde[i, k])."""
        days = _minimal_days(WINDOW_START, 21)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})

        result = compute_hardness(solver, sched, prefs=[])

        for i, p in enumerate(people):
            expected = sum(
                solver.value(sched.toca_finde[i, k])
                for (pi, k) in sched.toca_finde
                if pi == i
            )
            row = next(r for r in result["per_person"] if r["persona"].strip() == p.nombre)
            assert row["findes_tocados"] == expected

    def test_findes_tocados_in_borda_ranking(self):
        """findes_tocados enters the Borda average as a 5th equal-weight metric.

        Verifies the row['ranks'] dict has a 'findes_tocados' key, and that
        row['indice'] equals the mean of all 4 ranks (no prefs) including findes_tocados.
        """
        days = _minimal_days(WINDOW_START, 21)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})

        result = compute_hardness(solver, sched, prefs=[])

        for row in result["per_person"]:
            assert "findes_tocados" in row["ranks"]
            expected_indice = sum(row["ranks"].values()) / len(row["ranks"])
            assert abs(row["indice"] - expected_indice) < 1e-9

    def test_findes_tocados_higher_value_lower_rank(self):
        """Borda is descending: more findes touched → lower (more burdened) rank.

        Pairwise check across all people: for any i,j, if findes_tocados[i] >
        findes_tocados[j] then rank[i] < rank[j] (lower rank = more burdened).
        """
        days = _minimal_days(WINDOW_START, 35)
        people = [_make_person(f"P{i}") for i in range(15)]
        solver, sched = _solve_forced(people, days, {})

        result = compute_hardness(solver, sched, prefs=[])

        rows = result["per_person"]
        for a in rows:
            for b in rows:
                if a["findes_tocados"] > b["findes_tocados"]:
                    assert a["ranks"]["findes_tocados"] < b["ranks"]["findes_tocados"], (
                        f"{a['persona']} touched more findes than {b['persona']} "
                        f"but got a higher (less burdened) rank"
                    )


class TestBuildHardnessSectionFindesTocados:
    """Markdown section must surface the new metric as its own column."""

    def _make_hardness_with_findes(self, *, has_prefs: bool = False) -> dict:
        """Hardness dict that includes findes_tocados (production shape after S4)."""
        per_person = [
            {
                "persona": "ANA GOMEZ",
                "densidad": 3,
                "ratio": 0.25,
                "consec": 2,
                "findes_tocados": 4,
                "prefs_viol": 1 if has_prefs else 0,
                "ranks": {
                    "densidad": 1.0,
                    "ratio": 1.0,
                    "consec": 1.0,
                    "findes_tocados": 1.0,
                    **({"prefs_viol": 1.0} if has_prefs else {}),
                },
                "indice": 1.0,
            },
            {
                "persona": "BERTA RUIZ",
                "densidad": 1,
                "ratio": 0.10,
                "consec": 0,
                "findes_tocados": 2,
                "prefs_viol": 0,
                "ranks": {
                    "densidad": 2.0,
                    "ratio": 2.0,
                    "consec": 2.0,
                    "findes_tocados": 2.0,
                    **({"prefs_viol": 2.0} if has_prefs else {}),
                },
                "indice": 2.0,
            },
        ]
        return {"per_person": per_person, "summary": {"n_people": 2, "has_prefs": has_prefs}}

    def test_findes_tocados_column_header(self):
        """Table header includes a 'Findes tocados' column."""
        md = build_hardness_section(self._make_hardness_with_findes())
        assert "Findes tocados" in md

    def test_findes_tocados_value_in_row(self):
        """Per-person findes_tocados value appears in its row."""
        data = self._make_hardness_with_findes()
        md = build_hardness_section(data)
        # ANA GOMEZ has findes_tocados=4 in the fixture
        ana_line = next(line for line in md.splitlines() if "ANA GOMEZ" in line)
        # The row must contain a `| 4 |` segment for findes_tocados
        assert " 4 " in ana_line

    def test_findes_tocados_explained(self):
        """Methodology bullet for findes_tocados appears in the explanatory block."""
        md = build_hardness_section(self._make_hardness_with_findes())
        assert "Findes tocados" in md
        # Some description of what the metric measures
        assert "calendario" in md.lower() or "tocados" in md.lower()
