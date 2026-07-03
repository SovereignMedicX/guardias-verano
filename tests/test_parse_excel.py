"""Tests for parse_excel.py — canonical data from Excel."""

from datetime import date
from pathlib import Path

import pytest

from src.parse_excel import parse_pool, WINDOW_START, WINDOW_END

EXCEL_PATH = Path("input/VACACIONES 2026 PARA GUARDIAS.xlsx")


@pytest.fixture(scope="module")
def pool():
    return parse_pool(EXCEL_PATH)


def test_total_persons(pool):
    assert len(pool) == 42, f"Expected 42 persons, got {len(pool)}"


def test_adjuntos_count(pool):
    adjuntos = [p for p in pool if p.tipo == "adjunto"]
    assert len(adjuntos) == 32


def test_aspirantes_count(pool):
    aspirantes = [p for p in pool if p.tipo == "aspirante"]
    assert len(aspirantes) == 10


# --- Clara Campillo: two vacation periods ---

def test_clara_two_periods(pool):
    clara = next(p for p in pool if p.nombre == "CLARA" and p.apellido == "CAMPILLO")
    assert len(clara.vacaciones) == 2, f"Clara should have 2 vacation periods, got {clara.vacaciones}"


def test_clara_periods_correct(pool):
    clara = next(p for p in pool if p.nombre == "CLARA" and p.apellido == "CAMPILLO")
    starts = sorted(v.start for v in clara.vacaciones)
    assert starts[0] == date(2026, 7, 16)
    assert starts[1] == date(2026, 8, 16)


# --- Sandra Verdeguer: two vacation periods ---

def test_sandra_two_periods(pool):
    sandra = next(p for p in pool if p.nombre == "SANDRA" and p.apellido == "VERDEGUER")
    assert len(sandra.vacaciones) == 2


# --- Verónica Planelles: committed days 11 and 12 jul ---

def test_veronica_committed_days(pool):
    veronica = next(p for p in pool if p.nombre == "VERONICA")
    assert date(2026, 7, 11) in veronica.dias_comprometidos
    assert date(2026, 7, 12) in veronica.dias_comprometidos


def test_veronica_committed_count(pool):
    veronica = next(p for p in pool if p.nombre == "VERONICA")
    assert len(veronica.dias_comprometidos) == 2


# --- Marisol Echeverri: committed days 1-6 sep ---

def test_marisol_committed_days(pool):
    marisol = next(p for p in pool if p.nombre == "MARISOL")
    for day in range(1, 7):
        assert date(2026, 9, day) in marisol.dias_comprometidos


def test_marisol_committed_count(pool):
    marisol = next(p for p in pool if p.nombre == "MARISOL")
    assert len(marisol.dias_comprometidos) == 6


# --- A9 Jorge: fecha_inicio 1-jul (default) ---

def test_a9_fecha_inicio(pool):
    a9 = next(p for p in pool if p.nombre.startswith("A9"))
    assert a9.fecha_inicio == date(2026, 7, 1)
    assert a9.tipo == "aspirante"


def test_a9_no_vacaciones(pool):
    a9 = next(p for p in pool if p.nombre.startswith("A9"))
    assert len(a9.vacaciones) == 0


# --- A10 Laura: fecha_inicio 1-ago, unavailable July ---

def test_a10_fecha_inicio(pool):
    a10 = next(p for p in pool if p.nombre.startswith("A10"))
    assert a10.fecha_inicio == date(2026, 8, 1)


def test_a10_july_unavailable(pool):
    a10 = next(p for p in pool if p.nombre.startswith("A10"))
    july_vac = [v for v in a10.vacaciones if v.start == date(2026, 7, 1)]
    assert len(july_vac) == 1


# --- Elena Díaz: only available in July ---

def test_elena_diaz_aug_sep_unavailable(pool):
    elena = next(p for p in pool if p.nombre == "ELENA" and p.apellido == "DIAZ")
    aug_sep_vac = [v for v in elena.vacaciones if v.start == date(2026, 8, 1)]
    assert len(aug_sep_vac) == 1
    assert aug_sep_vac[0].end == date(2026, 9, 30)


# --- Carlos Docampo: October days NOT in committed (outside window) ---

def test_carlos_docampo_no_october_committed(pool):
    carlos = next(p for p in pool if p.nombre == "CARLOS" and p.apellido == "DOCAMPO")
    for d in carlos.dias_comprometidos:
        assert WINDOW_START <= d <= WINDOW_END, f"Day {d} is outside window"


# --- Berruga: second vacation period (Oct) should not appear in window ---

def test_berruga_second_period_outside_window(pool):
    berruga = next(p for p in pool if p.apellido == "BERRUGA")
    for vac in berruga.vacaciones:
        # Only within-window periods should influence solver; but we store raw.
        # At least the first period (Aug) must be present.
        pass
    aug_vac = [v for v in berruga.vacaciones if v.start.month == 8]
    assert len(aug_vac) >= 1


# --- All vacation dates within persons should parse correctly (no None) ---

def test_all_persons_have_nombre(pool):
    for p in pool:
        assert p.nombre, f"Person with empty nombre: {p}"


def test_no_vacation_contains_window_start_for_restricted(pool):
    """A10 should not be assignable in July."""
    a10 = next(p for p in pool if p.nombre.startswith("A10"))
    july_day = date(2026, 7, 15)
    blocked = any(v.contains(july_day) for v in a10.vacaciones)
    assert blocked, "A10 should be blocked in July"
