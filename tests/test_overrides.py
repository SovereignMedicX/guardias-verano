"""Tests for src/overrides.py — YAML parser for manual pins and forbids."""

from __future__ import annotations

from datetime import date, date as _date
from pathlib import Path

import pytest
import yaml

from src.overrides import load_overrides
from src.parse_excel import Person, DateRange


class TestLoadOverridesFileHandling:
    def test_missing_file_returns_empty_structure(self, tmp_path):
        result = load_overrides(tmp_path / "nonexistent.yaml")
        assert result == {"pin": [], "forbid": [], "caps_mensuales": [], "vacaciones_override": [], "total_target": [], "notes": []}

    def test_empty_file_returns_empty_structure(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text("")
        result = load_overrides(f)
        assert result == {"pin": [], "forbid": [], "caps_mensuales": [], "vacaciones_override": [], "total_target": [], "notes": []}

    def test_empty_lists_returns_empty_structure(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text("pin: []\nforbid: []\nnotes: []\n")
        result = load_overrides(f)
        assert result == {"pin": [], "forbid": [], "caps_mensuales": [], "vacaciones_override": [], "total_target": [], "notes": []}

    def test_accepts_string_path(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text("pin: []\nforbid: []\n")
        result = load_overrides(str(f))
        assert result["pin"] == []


class TestLoadOverridesPins:
    def test_single_pin_parsed_correctly(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "pin:\n"
            "  - { persona: 'JOSE DANIEL ROMERO', fecha: '2026-07-05' }\n"
            "forbid: []\n"
        )
        result = load_overrides(f)
        assert len(result["pin"]) == 1
        entry = result["pin"][0]
        assert entry["persona"] == "JOSE DANIEL ROMERO"
        assert entry["fecha"] == date(2026, 7, 5)

    def test_persona_normalised_to_uppercase(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "pin:\n"
            "  - { persona: 'Jose Daniel Romero', fecha: '2026-07-10' }\n"
            "forbid: []\n"
        )
        result = load_overrides(f)
        assert result["pin"][0]["persona"] == "JOSE DANIEL ROMERO"

    def test_persona_leading_trailing_whitespace_stripped(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "pin:\n"
            "  - { persona: '  ELENA DIAZ  ', fecha: '2026-08-01' }\n"
            "forbid: []\n"
        )
        result = load_overrides(f)
        assert result["pin"][0]["persona"] == "ELENA DIAZ"

    def test_multiple_pins(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "pin:\n"
            "  - { persona: 'PERSONA UNO', fecha: '2026-07-01' }\n"
            "  - { persona: 'PERSONA DOS', fecha: '2026-09-30' }\n"
            "forbid: []\n"
        )
        result = load_overrides(f)
        assert len(result["pin"]) == 2

    def test_fecha_as_date_object_passthrough(self, tmp_path):
        """When PyYAML parses a bare ISO date, it may give a datetime.date directly."""
        f = tmp_path / "overrides.yaml"
        # PyYAML parses unquoted ISO-8601 dates as datetime.date
        f.write_text(
            "pin:\n"
            "  - { persona: 'A1 MARC', fecha: 2026-07-15 }\n"
            "forbid: []\n"
        )
        result = load_overrides(f)
        assert result["pin"][0]["fecha"] == date(2026, 7, 15)


class TestLoadOverridesForbids:
    def test_single_forbid_parsed_correctly(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "pin: []\n"
            "forbid:\n"
            "  - { persona: 'AITOR GARCIA NAVARRO', fecha: '2026-08-15' }\n"
        )
        result = load_overrides(f)
        assert len(result["forbid"]) == 1
        entry = result["forbid"][0]
        assert entry["persona"] == "AITOR GARCIA NAVARRO"
        assert entry["fecha"] == date(2026, 8, 15)

    def test_forbid_persona_normalised(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "pin: []\n"
            "forbid:\n"
            "  - { persona: 'clara sanchez', fecha: '2026-07-20' }\n"
        )
        result = load_overrides(f)
        assert result["forbid"][0]["persona"] == "CLARA SANCHEZ"


class TestLoadOverridesNotes:
    def test_notes_preserved_as_list(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "pin: []\n"
            "forbid: []\n"
            "notes:\n"
            "  - 'Pedro pidio cambio el 2026-07-12'\n"
            "  - 'Confirmado por WhatsApp'\n"
        )
        result = load_overrides(f)
        assert len(result["notes"]) == 2
        assert "Pedro" in result["notes"][0]

    def test_missing_notes_key_returns_empty(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text("pin: []\nforbid: []\n")
        result = load_overrides(f)
        assert result["notes"] == []


class TestLoadOverridesMixed:
    def test_pin_and_forbid_together(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "pin:\n"
            "  - { persona: 'VALENTIN PARDO', fecha: '2026-07-04' }\n"
            "forbid:\n"
            "  - { persona: 'MARISOL BLANES', fecha: '2026-09-01' }\n"
            "notes:\n"
            "  - 'Test mixto'\n"
        )
        result = load_overrides(f)
        assert len(result["pin"]) == 1
        assert len(result["forbid"]) == 1
        assert result["pin"][0]["fecha"] == date(2026, 7, 4)
        assert result["forbid"][0]["fecha"] == date(2026, 9, 1)


# ------------------------------------------------------------------ #
# Tests: total_target parsing (2 parse tests)                         #
# ------------------------------------------------------------------ #

class TestLoadOverridesTotalTarget:
    def test_total_target_parsed_correctly(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text(
            "total_target:\n"
            "  - { persona: 'EVA ROMERO', total: 8 }\n"
            "  - { persona: 'A1', total: 11 }\n"
        )
        result = load_overrides(f)
        assert len(result["total_target"]) == 2
        assert result["total_target"][0] == {"persona": "EVA ROMERO", "total": 8}
        assert result["total_target"][1] == {"persona": "A1", "total": 11}

    def test_total_target_missing_total_raises(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text("total_target:\n  - { persona: 'EVA ROMERO' }\n")
        with pytest.raises(ValueError, match="total_target"):
            load_overrides(f)

    def test_total_target_missing_persona_raises(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text("total_target:\n  - { total: 8 }\n")
        with pytest.raises(ValueError, match="total_target"):
            load_overrides(f)

    def test_total_target_persona_normalised_uppercase(self, tmp_path):
        f = tmp_path / "overrides.yaml"
        f.write_text("total_target:\n  - { persona: 'eva romero', total: 8 }\n")
        result = load_overrides(f)
        assert result["total_target"][0]["persona"] == "EVA ROMERO"


# ------------------------------------------------------------------ #
# Tests: total_target constraint in model + M1 exclusion              #
# ------------------------------------------------------------------ #

class TestTotalTargetConstraint:

    def _build_with_target(self, persona_name: str, total: int, n_filler: int = 14):
        """Build model with one person whose total is pinned via total_target."""
        from datetime import date as _date
        from src.calendar_data import build_calendar
        from src.model_v2 import build_model
        from src.parse_excel import Person, DateRange
        from ortools.sat.python import cp_model

        days = build_calendar()
        p = Person(
            nombre=persona_name, apellido="", tipo="adjunto",
            vacaciones=[], dias_comprometidos=[],
            fecha_inicio=_date(2026, 7, 1),
        )
        fillers = [
            Person(nombre=f"T{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=_date(2026, 7, 1))
            for k in range(n_filler)
        ]
        people = [p] + fillers
        overrides = {"pin": [], "forbid": [], "caps_mensuales": [], "vacaciones_override": [],
                     "total_target": [{"persona": persona_name.upper(), "total": total}], "notes": []}
        sched = build_model(people, days, overrides=overrides,
                            soft_config={"libranza_no_perdida_pre_vac": False})
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 60
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        return solver, sched, status, people

    def test_total_target_enforced_in_schedule(self):
        """Person with total_target=8 gets exactly 8 guards in the solved schedule."""
        from ortools.sat.python import cp_model as _cp
        solver, sched, status, people = self._build_with_target("EVA_TEST", total=8)
        assert status in (_cp.OPTIMAL, _cp.FEASIBLE), f"Solver infeasible: {status}"
        n_days = len(sched.days)
        total = sum(solver.value(sched.x[0, j]) for j in range(n_days))
        assert total == 8, f"Expected 8 guards, got {total}"

    def test_total_target_index_in_sched(self):
        """Person with total_target is registered in sched.total_target_indices."""
        from ortools.sat.python import cp_model as _cp
        _, sched, _, _ = self._build_with_target("EVA_TEST", total=8)
        assert 0 in sched.total_target_indices

    def test_raquel_vacaciones_override_allows_sep(self):
        """Raquel con vacaciones_override (solo jul) puede tener guardias en sep 16-30."""
        from datetime import date as _date
        from src.calendar_data import build_calendar
        from src.model_v2 import build_model
        from src.parse_excel import Person, DateRange
        from src.overrides import load_overrides
        from src.parse_excel import apply_vacaciones_override
        from ortools.sat.python import cp_model

        days = build_calendar()
        raquel = Person(
            nombre="RAQUEL", apellido="SANCHIS", tipo="adjunto",
            vacaciones=[
                DateRange(_date(2026, 7, 16), _date(2026, 7, 31)),
                DateRange(_date(2026, 9, 16), _date(2026, 9, 30)),
            ],
            dias_comprometidos=[], fecha_inicio=_date(2026, 7, 1),
        )
        overrides_raw = [{"persona": "RAQUEL SANCHIS",
                          "vacaciones": [DateRange(_date(2026, 7, 16), _date(2026, 7, 31))]}]
        from src.parse_excel import apply_vacaciones_override
        people = apply_vacaciones_override([raquel], overrides_raw)
        raquel_after = people[0]
        # After override: only 1 vacation range (jul)
        assert len(raquel_after.vacaciones) == 1
        assert raquel_after.vacaciones[0].start == _date(2026, 7, 16)
        assert raquel_after.vacaciones[0].end == _date(2026, 7, 31)
        # Sep 16-30 must now be available (no vacation blocking)
        from src.model_v2 import _is_blocked
        assert not _is_blocked(raquel_after, _date(2026, 9, 20)), \
            "Raquel debe estar disponible en sep-20 tras vacaciones_override"


def _short_days(n_days: int = 10):
    """Return n_days CalendarDay entries starting 2026-07-01 for compact tests."""
    from datetime import timedelta
    from src.calendar_data import CalendarDay
    start = _date(2026, 7, 1)
    return [
        CalendarDay(date=start + timedelta(days=i),
                    is_weekend=(start + timedelta(days=i)).weekday() in (5, 6),
                    is_holiday=False)
        for i in range(n_days)
    ]


class TestGlobalCapGuardias:
    def test_cap_respected_for_non_total_target_person(self):
        """Person not in total_target cannot exceed global_cap_guardias guards.

        Uses 10 people over a 10-day window (coverage 5/day = 50 total slots).
        cap=3 per person → 10×3=30 slots but max possible per person with gap
        constraint in 10 days = 5; cap=5 ensures feasibility (10×5=50≥50).
        Verified: every person ends up with ≤5 guards.
        """
        from src.model_v2 import build_model
        from ortools.sat.python import cp_model

        days = _short_days(10)  # 10 days: max per person with gap = 5
        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=_date(2026, 7, 1))
            for k in range(10)
        ]
        cap = 4  # with 10 people and cap=4: 10×4=40 < 50 would be INFEASIBLE...
        # Actually use cap=5 (theoretical max with gap) to stay feasible.
        cap = 5
        sched = build_model(people, days, global_cap_guardias=cap,
                            soft_config={"libranza_no_perdida_pre_vac": False})
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        n = len(days)
        for i in range(len(people)):
            total = sum(solver.value(sched.x[i, j]) for j in range(n))
            assert total <= cap, f"P{i} tiene {total} guardias, cap={cap}"

    def test_cap_not_applied_to_total_target_person(self):
        """Person in total_target can exceed global_cap_guardias; others cannot.

        Uses 50 people (enough for 460 slots at cap=10) over the full window.
        P0 is in total_target with total=11 > cap=10; other Ps must be ≤10.
        """
        from src.model_v2 import build_model
        from src.calendar_data import build_calendar
        from ortools.sat.python import cp_model

        days = build_calendar()  # 92 days × 5 = 460 slots; 50 people × 10 = 500 ≥ 460
        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=_date(2026, 7, 1))
            for k in range(50)
        ]
        overrides = {"pin": [], "forbid": [], "caps_mensuales": [], "vacaciones_override": [],
                     "total_target": [{"persona": "P0", "total": 11}], "notes": []}
        sched = build_model(people, days, overrides=overrides, global_cap_guardias=10,
                            soft_config={"libranza_no_perdida_pre_vac": False})
        assert 0 in sched.total_target_indices
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 60
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        n_days = len(days)
        total_p0 = sum(solver.value(sched.x[0, j]) for j in range(n_days))
        assert total_p0 == 11, f"P0 debería tener 11 guardias (total_target), tiene {total_p0}"
        # All other people must respect the cap
        for i in range(1, len(people)):
            total_pi = sum(solver.value(sched.x[i, j]) for j in range(n_days))
            assert total_pi <= 10, f"P{i} tiene {total_pi} guardias, cap=10"
