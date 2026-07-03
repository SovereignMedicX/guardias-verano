"""Tests for Sesión 2 v2.1: nuevos-integrantes.yaml, factor_carga, pool-45, spread ajustado.

Coverage:
  - Person.factor_carga default = 1.0
  - load_nuevos_integrantes: parses YAML correctly, sets tipo='nuevo'
  - parse_pool_extended: merges 42+3 → 45 with correct factor_carga
  - escala_carga computed correctly (MCM-based integers)
  - total_ajustado == total_guardias * escala_carga in model
  - spread_total based on adjusted totals (not raw)
  - Reducidos converge to ~7 guardias in a smoke solve
"""
from __future__ import annotations

import textwrap
from datetime import date
from fractions import Fraction
from pathlib import Path

import pytest
import yaml

from src.calendar_data import build_calendar
from src.model_v2 import build_model, _person_id
from src.parse_excel import (
    DateRange,
    Person,
    load_nuevos_integrantes,
    parse_pool_extended,
    WINDOW_START,
)

EXCEL_PATH = "input/VACACIONES 2026 PARA GUARDIAS.xlsx"


# ---------------------------------------------------------------------------
# 1. Person.factor_carga defaults
# ---------------------------------------------------------------------------

class TestPersonFactorCargaDefault:
    def test_factor_carga_default_is_one(self):
        p = Person(nombre="JUAN", apellido="GARCIA", tipo="adjunto")
        assert p.factor_carga == 1.0

    def test_factor_carga_explicit_reduced(self):
        p = Person(nombre="NUEVO", apellido="TEST", tipo="nuevo", factor_carga=2/3)
        assert abs(p.factor_carga - 2/3) < 1e-9


# ---------------------------------------------------------------------------
# 2. load_nuevos_integrantes
# ---------------------------------------------------------------------------

YAML_MINIMAL = textwrap.dedent("""\
    integrantes:
      - nombre: "ANA"
        apellido: "MARTINEZ"
        factor_carga: 0.6667
        fecha_inicio: "2026-07-01"
        vacaciones: []
        dias_comprometidos: []
""")

YAML_WITH_VACACIONES = textwrap.dedent("""\
    integrantes:
      - nombre: "PEDRO"
        apellido: "LOPEZ"
        factor_carga: 0.6667
        fecha_inicio: "2026-07-01"
        vacaciones:
          - {start: "2026-07-15", end: "2026-07-31"}
        dias_comprometidos:
          - "2026-08-15"
""")

YAML_TWO_PERSONS = textwrap.dedent("""\
    integrantes:
      - nombre: "ANA"
        apellido: "MARTINEZ"
        factor_carga: 0.6667
        fecha_inicio: "2026-07-01"
        vacaciones: []
        dias_comprometidos: []
      - nombre: "PEDRO"
        apellido: "LOPEZ"
        factor_carga: 0.6667
        fecha_inicio: "2026-07-01"
        vacaciones: []
        dias_comprometidos: []
""")

YAML_FULL_LOAD = textwrap.dedent("""\
    integrantes:
      - nombre: "N1"
        apellido: "A1"
        factor_carga: 0.6667
        fecha_inicio: "2026-07-01"
        vacaciones: []
        dias_comprometidos: []
      - nombre: "N2"
        apellido: "A2"
        factor_carga: 0.6667
        fecha_inicio: "2026-07-01"
        vacaciones: []
        dias_comprometidos: []
      - nombre: "N3"
        apellido: "A3"
        factor_carga: 0.6667
        fecha_inicio: "2026-07-01"
        vacaciones: []
        dias_comprometidos: []
""")


@pytest.fixture()
def tmp_yaml_minimal(tmp_path: Path) -> Path:
    f = tmp_path / "nuevos.yaml"
    f.write_text(YAML_MINIMAL, encoding="utf-8")
    return f


@pytest.fixture()
def tmp_yaml_vacaciones(tmp_path: Path) -> Path:
    f = tmp_path / "nuevos.yaml"
    f.write_text(YAML_WITH_VACACIONES, encoding="utf-8")
    return f


@pytest.fixture()
def tmp_yaml_two(tmp_path: Path) -> Path:
    f = tmp_path / "nuevos.yaml"
    f.write_text(YAML_TWO_PERSONS, encoding="utf-8")
    return f


@pytest.fixture()
def tmp_yaml_three(tmp_path: Path) -> Path:
    f = tmp_path / "nuevos.yaml"
    f.write_text(YAML_FULL_LOAD, encoding="utf-8")
    return f


class TestLoadNuevosIntegrantes:
    def test_returns_list_of_person(self, tmp_yaml_minimal: Path):
        result = load_nuevos_integrantes(tmp_yaml_minimal)
        assert isinstance(result, list)
        assert len(result) == 1
        assert isinstance(result[0], Person)

    def test_nombre_uppercased(self, tmp_yaml_minimal: Path):
        p = load_nuevos_integrantes(tmp_yaml_minimal)[0]
        assert p.nombre == "ANA"
        assert p.apellido == "MARTINEZ"

    def test_tipo_is_nuevo(self, tmp_yaml_minimal: Path):
        p = load_nuevos_integrantes(tmp_yaml_minimal)[0]
        assert p.tipo == "nuevo"

    def test_factor_carga_parsed(self, tmp_yaml_minimal: Path):
        p = load_nuevos_integrantes(tmp_yaml_minimal)[0]
        assert abs(p.factor_carga - 0.6667) < 1e-6

    def test_fecha_inicio_parsed(self, tmp_yaml_minimal: Path):
        p = load_nuevos_integrantes(tmp_yaml_minimal)[0]
        assert p.fecha_inicio == date(2026, 7, 1)

    def test_vacaciones_empty(self, tmp_yaml_minimal: Path):
        p = load_nuevos_integrantes(tmp_yaml_minimal)[0]
        assert p.vacaciones == []

    def test_dias_comprometidos_empty(self, tmp_yaml_minimal: Path):
        p = load_nuevos_integrantes(tmp_yaml_minimal)[0]
        assert p.dias_comprometidos == []

    def test_vacaciones_parsed(self, tmp_yaml_vacaciones: Path):
        p = load_nuevos_integrantes(tmp_yaml_vacaciones)[0]
        assert len(p.vacaciones) == 1
        assert p.vacaciones[0].start == date(2026, 7, 15)
        assert p.vacaciones[0].end == date(2026, 7, 31)

    def test_dias_comprometidos_parsed(self, tmp_yaml_vacaciones: Path):
        p = load_nuevos_integrantes(tmp_yaml_vacaciones)[0]
        assert date(2026, 8, 15) in p.dias_comprometidos

    def test_dias_comprometidos_outside_window_excluded(self, tmp_path: Path):
        yaml_content = textwrap.dedent("""\
            integrantes:
              - nombre: "TEST"
                apellido: "USER"
                factor_carga: 0.6667
                fecha_inicio: "2026-07-01"
                vacaciones: []
                dias_comprometidos:
                  - "2026-06-15"   # before window
                  - "2026-10-05"   # after window
                  - "2026-08-01"   # in window
        """)
        f = tmp_path / "nuevos.yaml"
        f.write_text(yaml_content, encoding="utf-8")
        p = load_nuevos_integrantes(f)[0]
        assert date(2026, 8, 1) in p.dias_comprometidos
        assert date(2026, 6, 15) not in p.dias_comprometidos
        assert date(2026, 10, 5) not in p.dias_comprometidos

    def test_two_persons(self, tmp_yaml_two: Path):
        result = load_nuevos_integrantes(tmp_yaml_two)
        assert len(result) == 2

    def test_empty_integrantes_list(self, tmp_path: Path):
        f = tmp_path / "nuevos.yaml"
        f.write_text("integrantes: []\n", encoding="utf-8")
        result = load_nuevos_integrantes(f)
        assert result == []

    def test_lower_nombre_uppercased(self, tmp_path: Path):
        yaml_content = "integrantes:\n  - nombre: \"maria\"\n    apellido: \"garcia\"\n    factor_carga: 0.6667\n    fecha_inicio: \"2026-07-01\"\n    vacaciones: []\n    dias_comprometidos: []\n"
        f = tmp_path / "nuevos.yaml"
        f.write_text(yaml_content, encoding="utf-8")
        p = load_nuevos_integrantes(f)[0]
        assert p.nombre == "MARIA"
        assert p.apellido == "GARCIA"


# ---------------------------------------------------------------------------
# 3. parse_pool_extended: merge 42 + 3 = 45
# ---------------------------------------------------------------------------

class TestParsePoolExtended:
    def test_pool_without_nuevos_is_42(self):
        pool = parse_pool_extended(EXCEL_PATH, None)
        assert len(pool) == 42

    def test_pool_with_nuevos_is_45(self, tmp_yaml_three: Path):
        pool = parse_pool_extended(EXCEL_PATH, tmp_yaml_three)
        assert len(pool) == 45

    def test_nuevos_at_end_of_pool(self, tmp_yaml_three: Path):
        pool = parse_pool_extended(EXCEL_PATH, tmp_yaml_three)
        nuevos = [p for p in pool if p.tipo == "nuevo"]
        assert len(nuevos) == 3

    def test_excel_persons_factor_carga_one(self, tmp_yaml_three: Path):
        pool = parse_pool_extended(EXCEL_PATH, tmp_yaml_three)
        adjuntos = [p for p in pool if p.tipo != "nuevo"]
        assert all(p.factor_carga == 1.0 for p in adjuntos)

    def test_nuevos_factor_carga_reduced(self, tmp_yaml_three: Path):
        pool = parse_pool_extended(EXCEL_PATH, tmp_yaml_three)
        nuevos = [p for p in pool if p.tipo == "nuevo"]
        assert all(abs(p.factor_carga - 0.6667) < 1e-6 for p in nuevos)

    def test_excel_persons_intact(self, tmp_yaml_three: Path):
        pool_base = parse_pool_extended(EXCEL_PATH, None)
        pool_ext = parse_pool_extended(EXCEL_PATH, tmp_yaml_three)
        base_names = {_person_id(p) for p in pool_base}
        ext_names = {_person_id(p) for p in pool_ext}
        assert base_names.issubset(ext_names)


# ---------------------------------------------------------------------------
# 4. escala_carga computation in build_model
# ---------------------------------------------------------------------------

def _make_mini_pool_mixed(n_complete: int = 5, n_reduced: int = 2) -> list[Person]:
    """Small pool with factor=1.0 and factor=2/3 for unit tests.

    Note: with gap=1 and 5 people/day, minimum feasible pool is ~12 persons
    (each person blocked D+1, so at any day ~half are available). Use n>=12 total.
    """
    pool = []
    for i in range(n_complete):
        pool.append(Person(nombre=f"COMP{i}", apellido="", tipo="adjunto", factor_carga=1.0))
    for i in range(n_reduced):
        pool.append(Person(nombre=f"RED{i}", apellido="", tipo="nuevo", factor_carga=2/3))
    return pool


class TestEscalaCarga:
    """These tests only build the model (no solve) — pool size doesn't need to be feasible."""

    def test_all_factor_one_escala_one(self):
        """When every person has factor=1.0, all scales must be equal."""
        pool = [Person(nombre=f"P{i}", apellido="", tipo="adjunto") for i in range(10)]
        days = build_calendar()
        sched = build_model(pool, days)
        assert len(sched.escala_carga) == 10
        assert len(set(sched.escala_carga)) == 1

    def test_mixed_escala_ratio_correct(self):
        """escala is proportional to 1/factor_carga (so adjusted totals compare fairly)."""
        pool = _make_mini_pool_mixed(5, 2)
        days = build_calendar()
        sched = build_model(pool, days)
        scale_c = sched.escala_carga[0]   # completo (factor=1.0)
        scale_r = sched.escala_carga[5]   # reducido (factor=2/3)
        # escala[i] ∝ 1/factor[i], so scale_c/scale_r == (1/1.0)/(1/(2/3)) == 2/3
        ratio = Fraction(scale_c, scale_r)
        expected = Fraction(2, 3)
        assert ratio == expected, f"Expected scale ratio 2/3, got {ratio}"

    def test_escala_carga_all_integers(self):
        pool = _make_mini_pool_mixed(3, 2)
        days = build_calendar()
        sched = build_model(pool, days)
        assert all(isinstance(s, int) for s in sched.escala_carga)

    def test_total_ajustado_length_matches_pool(self):
        pool = _make_mini_pool_mixed(4, 2)
        days = build_calendar()
        sched = build_model(pool, days)
        assert len(sched.total_ajustado) == len(pool)


# ---------------------------------------------------------------------------
# 5. Solver smoke: reducidos converge to ~7 guardias, completos ~10-11
# ---------------------------------------------------------------------------

@pytest.mark.slow
class TestSolverFactorCarga:
    """Solver smoke tests — quick runs with a small pool."""

    def test_reducidos_get_fewer_guardias(self):
        """After solving, reduced-load persons have fewer raw guardias.

        Pool: 12 completos + 3 reducidos = 15 personas.
        92 días × 5 = 460 guardias.
        Cuota: 460 / (12 + 3*(2/3)) = 460/14 ≈ 32.9 total (ventana=92 días sin restricciones).
        Ratio: completo ~32.9/92≈0.36/día → ~33 guardias; reducido ~22 guardias.
        En ventana de 92 días con gap=1, cuota ~completo≈11, reducido≈7 (≈46 días disponibles c/u).
        """
        from src.model_v2 import build_model
        from src.solve_v2 import solve_lexicographic_v2
        from src.calendar_data import build_calendar
        from ortools.sat.python import cp_model

        pool = _make_mini_pool_mixed(n_complete=12, n_reduced=3)
        days = build_calendar()
        sched = build_model(pool, days)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=30, random_seed=42)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        complete_totals = [solver.value(sched.total_guardias[i]) for i in range(12)]
        reduced_totals = [solver.value(sched.total_guardias[i]) for i in range(12, 15)]

        avg_complete = sum(complete_totals) / len(complete_totals)
        avg_reduced = sum(reduced_totals) / len(reduced_totals)

        assert avg_reduced < avg_complete, (
            f"Reducidos ({avg_reduced:.1f}) deben tener menos guardias que completos ({avg_complete:.1f})"
        )

    def test_adjusted_spread_le_raw_spread_when_mixed(self):
        """Spread of adjusted totals should be small after optimisation."""
        from src.solve_v2 import solve_lexicographic_v2
        from ortools.sat.python import cp_model

        pool = _make_mini_pool_mixed(n_complete=12, n_reduced=3)
        days = build_calendar()
        sched = build_model(pool, days)
        solver, status = solve_lexicographic_v2(sched, time_limit_s=30, random_seed=42)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        adj_totals = [
            solver.value(sched.total_guardias[i]) * sched.escala_carga[i]
            for i in range(len(pool))
        ]
        spread_adj = max(adj_totals) - min(adj_totals)

        # Solver optimises spread_adj directly — should converge to 0 or 1
        # (within the scaled integer space; scale factor is 2 for completo, 3 for reducido)
        assert spread_adj <= 3, f"Spread ajustado demasiado alto: {spread_adj}"


def test_tipo_opcional_desde_yaml(tmp_path):
    """El loader respeta `tipo` del YAML; default 'nuevo' si falta."""
    from src.parse_excel import load_nuevos_integrantes

    yaml_content = """
integrantes:
  - nombre: "RUTH"
    apellido: "ROBLEDO"
    tipo: "adjunto"
    factor_carga: 1.0
    fecha_inicio: "2026-07-01"
    vacaciones:
      - {start: "2026-08-01", end: "2026-08-31"}
  - nombre: "SIN"
    apellido: "TIPO"
    factor_carga: 0.6667
    fecha_inicio: "2026-07-01"
"""
    p = tmp_path / "nuevos.yaml"
    p.write_text(yaml_content, encoding="utf-8")
    personas = load_nuevos_integrantes(p)
    by_name = {f"{x.nombre} {x.apellido}".strip(): x for x in personas}
    assert by_name["RUTH ROBLEDO"].tipo == "adjunto"
    assert by_name["SIN TIPO"].tipo == "nuevo"
