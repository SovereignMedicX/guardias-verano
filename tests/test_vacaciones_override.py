"""Tests for vacaciones_override: reemplazo de Person.vacaciones desde overrides.yaml.

Spec:
  - apply_vacaciones_override(pool, overrides) reemplaza POR COMPLETO la lista
    Person.vacaciones para cada persona listada (no patch incremental).
  - Lista vacía → la persona pierde TODAS sus vacaciones.
  - Persona no presente en el pool → ValueError (fail-loud).
  - load_overrides() parsea correctamente la sección vacaciones_override del YAML.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from src.overrides import load_overrides
from src.parse_excel import DateRange, Person, apply_vacaciones_override


def _person(nombre: str, apellido: str = "", vacaciones: list[DateRange] | None = None) -> Person:
    return Person(
        nombre=nombre,
        apellido=apellido,
        tipo="adjunto",
        vacaciones=list(vacaciones) if vacaciones else [],
        dias_comprometidos=[],
        fecha_inicio=date(2026, 7, 1),
    )


# ---------------------------------------------------------------------------
# apply_vacaciones_override — semántica de reemplazo
# ---------------------------------------------------------------------------

def test_apply_vacaciones_override_replaces_list():
    pool = [
        _person("VALENTIN", "ARANA", [DateRange(date(2026, 8, 16), date(2026, 9, 15))]),
        _person("OTRA", "PERSONA", [DateRange(date(2026, 7, 1), date(2026, 7, 10))]),
    ]
    overrides = [
        {
            "persona": "VALENTIN ARANA",
            "vacaciones": [DateRange(date(2026, 8, 16), date(2026, 9, 6))],
        }
    ]
    result = apply_vacaciones_override(pool, overrides)

    # Valentín: lista sustituida (no añadida) — 1 rango, fechas nuevas
    valentin = next(p for p in result if p.nombre == "VALENTIN")
    assert len(valentin.vacaciones) == 1
    assert valentin.vacaciones[0].start == date(2026, 8, 16)
    assert valentin.vacaciones[0].end == date(2026, 9, 6)

    # Otra persona intacta
    otra = next(p for p in result if p.nombre == "OTRA")
    assert len(otra.vacaciones) == 1
    assert otra.vacaciones[0].start == date(2026, 7, 1)


def test_apply_vacaciones_override_empty_list_clears_vacations():
    pool = [
        _person("VALENTIN", "ARANA", [DateRange(date(2026, 8, 16), date(2026, 9, 15))]),
    ]
    overrides = [{"persona": "VALENTIN ARANA", "vacaciones": []}]

    result = apply_vacaciones_override(pool, overrides)
    valentin = next(p for p in result if p.nombre == "VALENTIN")
    assert valentin.vacaciones == []


def test_apply_vacaciones_override_unknown_person_raises():
    pool = [_person("EXISTENTE", "PERSONA")]
    overrides = [
        {
            "persona": "NOMBRE INEXISTENTE",
            "vacaciones": [DateRange(date(2026, 7, 1), date(2026, 7, 5))],
        }
    ]
    with pytest.raises(ValueError, match="NOMBRE INEXISTENTE"):
        apply_vacaciones_override(pool, overrides)


def test_apply_vacaciones_override_empty_input_noop():
    pool = [_person("X", "Y", [DateRange(date(2026, 7, 1), date(2026, 7, 5))])]
    result = apply_vacaciones_override(pool, [])
    assert result[0].vacaciones[0].start == date(2026, 7, 1)


# ---------------------------------------------------------------------------
# load_overrides — parsing del YAML
# ---------------------------------------------------------------------------

def test_load_overrides_parses_vacaciones_override(tmp_path: Path):
    yaml_path = tmp_path / "overrides.yaml"
    yaml_path.write_text(
        """
vacaciones_override:
  - persona: "VALENTIN ARANA"
    vacaciones:
      - { start: "2026-08-16", end: "2026-09-06" }
  - persona: "OTRA PERSONA"
    vacaciones: []
""".strip(),
        encoding="utf-8",
    )

    result = load_overrides(yaml_path)
    overrides = result["vacaciones_override"]
    assert len(overrides) == 2

    assert overrides[0]["persona"] == "VALENTIN ARANA"
    assert len(overrides[0]["vacaciones"]) == 1
    r = overrides[0]["vacaciones"][0]
    assert isinstance(r, DateRange)
    assert r.start == date(2026, 8, 16)
    assert r.end == date(2026, 9, 6)

    assert overrides[1]["persona"] == "OTRA PERSONA"
    assert overrides[1]["vacaciones"] == []


def test_load_overrides_missing_section_returns_empty(tmp_path: Path):
    yaml_path = tmp_path / "overrides.yaml"
    yaml_path.write_text("pin: []\nforbid: []\nnotes: []\n", encoding="utf-8")

    result = load_overrides(yaml_path)
    assert result["vacaciones_override"] == []


def test_load_overrides_empty_file_returns_empty_section(tmp_path: Path):
    yaml_path = tmp_path / "overrides.yaml"
    yaml_path.write_text("", encoding="utf-8")

    result = load_overrides(yaml_path)
    assert result["vacaciones_override"] == []
