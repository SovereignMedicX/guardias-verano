"""Tests for src/parse_preferencias.py — preference parser, cupo, validation."""

from __future__ import annotations

import csv
import io
from datetime import date
from pathlib import Path

import pytest
import yaml

from src.parse_preferencias import (
    PrefEntry,
    PersonPrefs,
    clip_to_cupo,
    deduplicate_preferencias,
    load_preferencias,
    match_persona,
    parse_csv_to_yaml,
    validate_preferencias,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_yaml(tmp_path: Path, content: str) -> Path:
    f = tmp_path / "preferencias.yaml"
    f.write_text(content, encoding="utf-8")
    return f


def _write_csv(tmp_path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> Path:
    f = tmp_path / "forms.csv"
    if fieldnames is None:
        fieldnames = [
            "Nombre completo",
            "Fecha",
            "Tipo de preferencia",
        ]
    with open(f, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return f


POOL = {"ANA GARCIA", "PEDRO LOPEZ", "MARIA RUIZ"}

NEG_VALUE = "Prefiero NO tener guardia ese día"
POS_VALUE = "Sí quiero guardia ese día"

COL_NOMBRE = "Nombre completo"
COL_FECHA = "Fecha"
COL_TIPO = "Tipo de preferencia"


# ---------------------------------------------------------------------------
# load_preferencias — file handling
# ---------------------------------------------------------------------------

class TestLoadPreferenciasFileHandling:
    def test_missing_file_returns_empty(self, tmp_path):
        result = load_preferencias(tmp_path / "nonexistent.yaml")
        assert result == []

    def test_empty_file_returns_empty(self, tmp_path):
        f = _write_yaml(tmp_path, "")
        assert load_preferencias(f) == []

    def test_empty_preferencias_list_returns_empty(self, tmp_path):
        f = _write_yaml(tmp_path, "cupo_duro: 3\npreferencias: []\n")
        assert load_preferencias(f) == []

    def test_accepts_string_path(self, tmp_path):
        f = _write_yaml(tmp_path, "cupo_duro: 2\npreferencias: []\n")
        assert load_preferencias(str(f)) == []


# ---------------------------------------------------------------------------
# load_preferencias — basic parsing
# ---------------------------------------------------------------------------

class TestLoadPreferenciasBasic:
    def test_single_person_single_negativa(self, tmp_path):
        content = (
            "cupo_duro: 3\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "-" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        assert len(result) == 1
        pp = result[0]
        assert pp.persona == "ANA GARCIA"
        assert len(pp.lista) == 1
        assert pp.lista[0].fecha == date(2026, 7, 5)
        assert pp.lista[0].signo == "-"

    def test_single_person_single_positiva(self, tmp_path):
        content = (
            "cupo_duro: 3\n"
            "preferencias:\n"
            "  - persona: \"PEDRO LOPEZ\"\n"
            "    lista:\n"
            '      - { fecha: "2026-08-20", signo: "+" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        assert result[0].lista[0].signo == "+"

    def test_persona_normalized_to_uppercase(self, tmp_path):
        content = (
            "cupo_duro: 1\n"
            "preferencias:\n"
            "  - persona: \"ana garcia\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-10", signo: "-" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        assert result[0].persona == "ANA GARCIA"

    def test_multiple_people(self, tmp_path):
        content = (
            "cupo_duro: 2\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "-" }\n'
            "  - persona: \"PEDRO LOPEZ\"\n"
            "    lista:\n"
            '      - { fecha: "2026-08-10", signo: "+" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        assert len(result) == 2

    def test_multiple_entries_per_person(self, tmp_path):
        content = (
            "cupo_duro: 2\n"
            "preferencias:\n"
            "  - persona: \"MARIA RUIZ\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "-" }\n'
            '      - { fecha: "2026-07-12", signo: "-" }\n'
            '      - { fecha: "2026-09-01", signo: "+" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        assert len(result[0].lista) == 3


# ---------------------------------------------------------------------------
# load_preferencias — cupo_duro logic
# ---------------------------------------------------------------------------

class TestLoadPreferenciasCupoDuro:
    def test_first_n_entries_marked_duro(self, tmp_path):
        content = (
            "cupo_duro: 2\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "-" }\n'
            '      - { fecha: "2026-07-12", signo: "-" }\n'
            '      - { fecha: "2026-08-01", signo: "+" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        lista = result[0].lista
        assert lista[0].duro is True
        assert lista[1].duro is True
        assert lista[2].duro is False

    def test_cupo_duro_zero_all_soft(self, tmp_path):
        content = (
            "cupo_duro: 0\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "-" }\n'
            '      - { fecha: "2026-07-12", signo: "-" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        assert all(not e.duro for e in result[0].lista)

    def test_cupo_duro_override_parameter(self, tmp_path):
        content = (
            "cupo_duro: 1\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "-" }\n'
            '      - { fecha: "2026-07-12", signo: "-" }\n'
        )
        f = _write_yaml(tmp_path, content)
        # Override with cupo_duro=2 — both should be duro
        result = load_preferencias(f, cupo_duro=2)
        assert result[0].lista[0].duro is True
        assert result[0].lista[1].duro is True

    def test_cupo_duro_larger_than_list_all_duro(self, tmp_path):
        content = (
            "cupo_duro: 10\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "-" }\n'
            '      - { fecha: "2026-07-12", signo: "-" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        assert all(e.duro for e in result[0].lista)

    def test_duras_and_blandas_properties(self, tmp_path):
        content = (
            "cupo_duro: 2\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "-" }\n'
            '      - { fecha: "2026-07-12", signo: "+" }\n'
            '      - { fecha: "2026-08-01", signo: "-" }\n'
        )
        f = _write_yaml(tmp_path, content)
        result = load_preferencias(f)
        pp = result[0]
        assert len(pp.duras) == 2
        assert len(pp.blandas) == 1


# ---------------------------------------------------------------------------
# load_preferencias — validation errors
# ---------------------------------------------------------------------------

class TestLoadPreferenciasValidation:
    def test_invalid_signo_raises(self, tmp_path):
        content = (
            "cupo_duro: 1\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-07-05", signo: "?" }\n'
        )
        f = _write_yaml(tmp_path, content)
        with pytest.raises(ValueError, match="Signo inválido"):
            load_preferencias(f)

    def test_date_outside_window_raises(self, tmp_path):
        content = (
            "cupo_duro: 1\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-10-05", signo: "-" }\n'
        )
        f = _write_yaml(tmp_path, content)
        with pytest.raises(ValueError, match="fuera de ventana"):
            load_preferencias(f)

    def test_date_before_window_raises(self, tmp_path):
        content = (
            "cupo_duro: 1\n"
            "preferencias:\n"
            "  - persona: \"ANA GARCIA\"\n"
            "    lista:\n"
            '      - { fecha: "2026-06-30", signo: "-" }\n'
        )
        f = _write_yaml(tmp_path, content)
        with pytest.raises(ValueError, match="fuera de ventana"):
            load_preferencias(f)


# ---------------------------------------------------------------------------
# PersonPrefs — peso() method
# ---------------------------------------------------------------------------

class TestPersonPrefsPeso:
    def _make_pp(self, n: int) -> PersonPrefs:
        entries = [
            PrefEntry(fecha=date(2026, 7, i + 1), signo="-")
            for i in range(n)
        ]
        return PersonPrefs(persona="TEST PERSONA", lista=entries)

    def test_peso_first_entry_is_highest(self):
        pp = self._make_pp(5)
        assert pp.peso(pp.lista[0]) == 5

    def test_peso_last_entry_is_lowest(self):
        pp = self._make_pp(5)
        assert pp.peso(pp.lista[-1]) == 1

    def test_peso_decays_monotonically(self):
        pp = self._make_pp(5)
        weights = [pp.peso(e) for e in pp.lista]
        assert weights == sorted(weights, reverse=True)

    def test_peso_single_entry_is_one(self):
        pp = self._make_pp(1)
        assert pp.peso(pp.lista[0]) == 1

    def test_peso_not_in_list_returns_one(self):
        pp = self._make_pp(3)
        orphan = PrefEntry(fecha=date(2026, 9, 30), signo="-")
        assert pp.peso(orphan) == 1


# ---------------------------------------------------------------------------
# PersonPrefs — negativas / positivas properties
# ---------------------------------------------------------------------------

class TestPersonPrefsSignFilters:
    def test_negativas_filtered(self):
        lista = [
            PrefEntry(fecha=date(2026, 7, 1), signo="-"),
            PrefEntry(fecha=date(2026, 7, 2), signo="+"),
            PrefEntry(fecha=date(2026, 7, 3), signo="-"),
        ]
        pp = PersonPrefs(persona="TEST", lista=lista)
        assert len(pp.negativas) == 2
        assert len(pp.positivas) == 1


# ---------------------------------------------------------------------------
# deduplicate_preferencias
# ---------------------------------------------------------------------------

class TestDeduplicatePreferencias:
    def test_duplicate_fecha_keeps_first(self):
        lista = [
            PrefEntry(fecha=date(2026, 7, 5), signo="-"),
            PrefEntry(fecha=date(2026, 7, 5), signo="+"),  # duplicate, should be removed
            PrefEntry(fecha=date(2026, 7, 6), signo="-"),
        ]
        pp = PersonPrefs(persona="ANA GARCIA", lista=lista)
        result = deduplicate_preferencias([pp])
        assert len(result[0].lista) == 2
        assert result[0].lista[0].signo == "-"

    def test_no_duplicates_unchanged(self):
        lista = [
            PrefEntry(fecha=date(2026, 7, 5), signo="-"),
            PrefEntry(fecha=date(2026, 7, 6), signo="+"),
        ]
        pp = PersonPrefs(persona="ANA GARCIA", lista=lista)
        result = deduplicate_preferencias([pp])
        assert len(result[0].lista) == 2

    def test_multiple_people_deduped_independently(self):
        lista1 = [
            PrefEntry(fecha=date(2026, 7, 5), signo="-"),
            PrefEntry(fecha=date(2026, 7, 5), signo="+"),
        ]
        lista2 = [
            PrefEntry(fecha=date(2026, 8, 1), signo="-"),
        ]
        pps = [
            PersonPrefs(persona="ANA", lista=lista1),
            PersonPrefs(persona="PEDRO", lista=lista2),
        ]
        result = deduplicate_preferencias(pps)
        assert len(result[0].lista) == 1
        assert len(result[1].lista) == 1


# ---------------------------------------------------------------------------
# clip_to_cupo
# ---------------------------------------------------------------------------

class TestClipToCupo:
    def test_clips_to_max(self):
        lista = [PrefEntry(fecha=date(2026, 7, i + 1), signo="-") for i in range(5)]
        pp = PersonPrefs(persona="ANA", lista=lista)
        result = clip_to_cupo([pp], cupo_max=3)
        assert len(result[0].lista) == 3

    def test_shorter_than_max_unchanged(self):
        lista = [PrefEntry(fecha=date(2026, 7, 1), signo="-")]
        pp = PersonPrefs(persona="ANA", lista=lista)
        result = clip_to_cupo([pp], cupo_max=5)
        assert len(result[0].lista) == 1

    def test_preserves_first_entries(self):
        lista = [PrefEntry(fecha=date(2026, 7, i + 1), signo="-") for i in range(5)]
        pp = PersonPrefs(persona="ANA", lista=lista)
        result = clip_to_cupo([pp], cupo_max=2)
        assert result[0].lista[0].fecha == date(2026, 7, 1)
        assert result[0].lista[1].fecha == date(2026, 7, 2)


# ---------------------------------------------------------------------------
# validate_preferencias
# ---------------------------------------------------------------------------

class TestValidatePreferencias:
    def test_persona_not_in_pool_warns(self):
        pp = PersonPrefs(
            persona="DESCONOCIDO XX",
            lista=[PrefEntry(fecha=date(2026, 7, 5), signo="-")],
        )
        warnings = validate_preferencias([pp], POOL)
        assert any("no está en el pool" in w for w in warnings)

    def test_persona_in_pool_no_warning(self):
        pp = PersonPrefs(
            persona="ANA GARCIA",
            lista=[PrefEntry(fecha=date(2026, 7, 5), signo="-")],
        )
        warnings = validate_preferencias([pp], POOL)
        assert not any("no está en el pool" in w for w in warnings)

    def test_negativa_on_blocked_day_warns(self):
        blocked = {"ANA GARCIA": {date(2026, 8, 15)}}
        pp = PersonPrefs(
            persona="ANA GARCIA",
            lista=[PrefEntry(fecha=date(2026, 8, 15), signo="-")],
        )
        warnings = validate_preferencias([pp], POOL, blocked)
        assert any("bloqueada" in w for w in warnings)

    def test_positiva_on_blocked_day_warns(self):
        blocked = {"ANA GARCIA": {date(2026, 8, 15)}}
        pp = PersonPrefs(
            persona="ANA GARCIA",
            lista=[PrefEntry(fecha=date(2026, 8, 15), signo="+")],
        )
        warnings = validate_preferencias([pp], POOL, blocked)
        assert any("bloqueada" in w for w in warnings)

    def test_duplicate_fecha_warns(self):
        lista = [
            PrefEntry(fecha=date(2026, 7, 5), signo="-"),
            PrefEntry(fecha=date(2026, 7, 5), signo="+"),
        ]
        pp = PersonPrefs(persona="ANA GARCIA", lista=lista)
        warnings = validate_preferencias([pp], POOL)
        assert any("duplicada" in w for w in warnings)

    def test_no_pool_no_persona_warning(self):
        pp = PersonPrefs(
            persona="ANYONE",
            lista=[PrefEntry(fecha=date(2026, 7, 5), signo="-")],
        )
        # Empty pool → no warnings about membership
        warnings = validate_preferencias([pp], set())
        assert not any("no está en el pool" in w for w in warnings)

    def test_multiple_people_independent_validation(self):
        blocked = {
            "ANA GARCIA": {date(2026, 8, 15)},
            "PEDRO LOPEZ": set(),
        }
        pps = [
            PersonPrefs(
                persona="ANA GARCIA",
                lista=[PrefEntry(fecha=date(2026, 8, 15), signo="-")],
            ),
            PersonPrefs(
                persona="PEDRO LOPEZ",
                lista=[PrefEntry(fecha=date(2026, 7, 5), signo="+")],
            ),
        ]
        warnings = validate_preferencias(pps, POOL, blocked)
        # Only ANA has a warning
        assert len(warnings) == 1
        assert "ANA GARCIA" in warnings[0]


# ---------------------------------------------------------------------------
# parse_csv_to_yaml — basic ingestion
# ---------------------------------------------------------------------------

class TestParseCsvToYaml:
    def _make_row(self, nombre: str, fecha: str, tipo: str) -> dict:
        return {
            COL_NOMBRE: nombre,
            COL_FECHA: fecha,
            COL_TIPO: tipo,
        }

    def test_single_negativa_row(self, tmp_path):
        rows = [self._make_row("ANA GARCIA", "2026-07-05", NEG_VALUE)]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=io.StringIO(),
        )
        assert len(result) == 1
        assert result[0].persona == "ANA GARCIA"
        assert result[0].lista[0].signo == "-"
        assert result[0].lista[0].fecha == date(2026, 7, 5)

    def test_single_positiva_row(self, tmp_path):
        rows = [self._make_row("PEDRO LOPEZ", "2026-08-10", POS_VALUE)]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=io.StringIO(),
        )
        assert result[0].lista[0].signo == "+"

    def test_multiple_rows_same_person_merged(self, tmp_path):
        rows = [
            self._make_row("ANA GARCIA", "2026-07-05", NEG_VALUE),
            self._make_row("ANA GARCIA", "2026-08-20", POS_VALUE),
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=io.StringIO(),
        )
        assert len(result) == 1
        assert len(result[0].lista) == 2

    def test_multiple_people(self, tmp_path):
        rows = [
            self._make_row("ANA GARCIA", "2026-07-05", NEG_VALUE),
            self._make_row("PEDRO LOPEZ", "2026-08-10", POS_VALUE),
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=io.StringIO(),
        )
        assert len(result) == 2

    def test_nombre_normalized_uppercase(self, tmp_path):
        rows = [self._make_row("ana garcia", "2026-07-05", NEG_VALUE)]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=io.StringIO(),
        )
        assert result[0].persona == "ANA GARCIA"

    def test_cupo_duro_applied(self, tmp_path):
        rows = [
            self._make_row("ANA GARCIA", "2026-07-05", NEG_VALUE),
            self._make_row("ANA GARCIA", "2026-07-12", NEG_VALUE),
            self._make_row("ANA GARCIA", "2026-07-19", POS_VALUE),
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=2,
            warn_stream=io.StringIO(),
        )
        lista = result[0].lista
        assert lista[0].duro is True
        assert lista[1].duro is True
        assert lista[2].duro is False

    def test_cupo_max_clips_list(self, tmp_path):
        rows = [
            self._make_row("ANA GARCIA", f"2026-07-{5 + i:02d}", NEG_VALUE)
            for i in range(5)
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=2,
            cupo_max=3,
            warn_stream=io.StringIO(),
        )
        assert len(result[0].lista) == 3

    def test_duplicate_fecha_deduplicated(self, tmp_path):
        rows = [
            self._make_row("ANA GARCIA", "2026-07-05", NEG_VALUE),
            self._make_row("ANA GARCIA", "2026-07-05", POS_VALUE),  # dup
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=2,
            warn_stream=io.StringIO(),
        )
        assert len(result[0].lista) == 1
        assert result[0].lista[0].signo == "-"  # first kept

    def test_out_of_window_date_skipped(self, tmp_path):
        rows = [
            self._make_row("ANA GARCIA", "2026-10-05", NEG_VALUE),
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        warn_buf = io.StringIO()
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=warn_buf,
        )
        assert result == []
        assert "fuera de ventana" in warn_buf.getvalue()

    def test_invalid_date_skipped_with_warning(self, tmp_path):
        rows = [
            self._make_row("ANA GARCIA", "not-a-date", NEG_VALUE),
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        warn_buf = io.StringIO()
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=warn_buf,
        )
        assert result == []
        assert "fecha inválida" in warn_buf.getvalue()

    def test_unknown_signo_skipped_with_warning(self, tmp_path):
        rows = [
            self._make_row("ANA GARCIA", "2026-07-05", "SIGNO_RARO"),
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        warn_buf = io.StringIO()
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=warn_buf,
        )
        assert result == []
        assert "signo desconocido" in warn_buf.getvalue()

    def test_empty_row_skipped_with_warning(self, tmp_path):
        rows = [{COL_NOMBRE: "", "Fecha": "", "Tipo de preferencia": ""}]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        warn_buf = io.StringIO()
        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=warn_buf,
        )
        assert result == []
        assert "campo vacío" in warn_buf.getvalue()

    def test_output_yaml_written(self, tmp_path):
        rows = [self._make_row("ANA GARCIA", "2026-07-05", NEG_VALUE)]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        out_yaml = tmp_path / "out.yaml"
        parse_csv_to_yaml(
            csv_path,
            out_yaml,
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=io.StringIO(),
        )
        assert out_yaml.exists()
        content = yaml.safe_load(out_yaml.read_text(encoding="utf-8"))
        assert content["cupo_duro"] == 3
        assert len(content["preferencias"]) == 1

    def test_unknown_person_warns(self, tmp_path):
        rows = [self._make_row("DESCONOCIDO XX", "2026-07-05", NEG_VALUE)]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        warn_buf = io.StringIO()
        parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=warn_buf,
        )
        assert "no está en el pool" in warn_buf.getvalue()

    def test_empty_csv_produces_empty_yaml(self, tmp_path):
        csv_path = _write_csv(tmp_path, [], [COL_NOMBRE, COL_FECHA, COL_TIPO])
        out_yaml = tmp_path / "out.yaml"
        result = parse_csv_to_yaml(
            csv_path,
            out_yaml,
            pool_nombres=POOL,
            cupo_duro=3,
            warn_stream=io.StringIO(),
        )
        assert result == []
        content = yaml.safe_load(out_yaml.read_text(encoding="utf-8"))
        assert content.get("preferencias") is None or content["preferencias"] == []


# ---------------------------------------------------------------------------
# parse_csv_to_yaml — custom column_map
# ---------------------------------------------------------------------------

class TestParseCsvToYamlCustomColumns:
    def test_custom_column_map(self, tmp_path):
        custom_col = {
            "nombre": "Persona",
            "fecha": "Día",
            "signo": "Tipo",
            "signo_positiva_value": "Positiva",
            "signo_negativa_value": "Negativa",
        }
        rows = [{"Persona": "ANA GARCIA", "Día": "2026-07-05", "Tipo": "Negativa"}]
        csv_path = tmp_path / "custom.csv"
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["Persona", "Día", "Tipo"])
            writer.writeheader()
            writer.writerows(rows)

        result = parse_csv_to_yaml(
            csv_path,
            tmp_path / "out.yaml",
            pool_nombres=POOL,
            cupo_duro=2,
            column_map=custom_col,
            warn_stream=io.StringIO(),
        )
        assert result[0].persona == "ANA GARCIA"
        assert result[0].lista[0].signo == "-"


# ---------------------------------------------------------------------------
# parse_csv_to_yaml — wide layout (10 fixed blocks, one row per person)
# ---------------------------------------------------------------------------

def _write_wide_csv(tmp_path: Path, persons: list, n_blocks: int = 10) -> Path:
    """Write a CSV matching the REAL Google Forms wide export.

    Headers are REPEATED (not numbered): 'Marca temporal', 'Nombre completo',
    then n_blocks repeats of (Fecha, Tipo de preferencia, ¿Cuánto te importa...).
    Each person is one of `persons`: dict with keys 'nombre', 'ts', and 'blocks'
    (list of (fecha, tipo) tuples; importance left blank).
    """
    IMP = "¿Cuánto te importa esta preferencia?"
    header = ["Marca temporal", COL_NOMBRE]
    for _ in range(n_blocks):
        header += [COL_FECHA, COL_TIPO, IMP]
    f = tmp_path / "wide.csv"
    with open(f, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for p in persons:
            row = [p.get("ts", ""), p["nombre"]]
            blocks = p["blocks"]
            for i in range(n_blocks):
                if i < len(blocks):
                    fecha, tipo = blocks[i]
                    row += [fecha, tipo, ""]
                else:
                    row += ["", "", ""]
            w.writerow(row)
    return f


class TestParseCsvToYamlWide:
    """Wide CSV with REPEATED column titles, as Google Forms actually exports.

    The form has 10 fixed (Fecha, Tipo de preferencia, Importancia) blocks; Forms
    emits the same header text 10 times rather than numbering them. The parser
    must read positionally because csv.DictReader collapses duplicate headers.
    """

    def test_single_person_two_blocks(self, tmp_path):
        csv_path = _write_wide_csv(tmp_path, [{
            "nombre": "ANA GARCIA", "ts": "2026/05/22 10:00:00",
            "blocks": [("2026-07-05", NEG_VALUE), ("2026-08-20", POS_VALUE)],
        }])
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=io.StringIO(),
        )
        assert len(result) == 1
        assert result[0].persona == "ANA GARCIA"
        assert [(e.fecha, e.signo) for e in result[0].lista] == [
            (date(2026, 7, 5), "-"), (date(2026, 8, 20), "+"),
        ]

    def test_block_order_is_priority_order(self, tmp_path):
        csv_path = _write_wide_csv(tmp_path, [{
            "nombre": "ANA GARCIA", "ts": "2026/05/22 10:00:00",
            "blocks": [
                ("2026-09-01", NEG_VALUE),
                ("2026-07-10", NEG_VALUE),
                ("2026-08-05", POS_VALUE),
            ],
        }])
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=2, warn_stream=io.StringIO(),
        )
        lista = result[0].lista
        assert [e.fecha for e in lista] == [
            date(2026, 9, 1), date(2026, 7, 10), date(2026, 8, 5)
        ]
        assert [e.duro for e in lista] == [True, True, False]

    def test_empty_blocks_skipped_silently(self, tmp_path):
        csv_path = _write_wide_csv(tmp_path, [{
            "nombre": "ANA GARCIA", "ts": "2026/05/22 10:00:00",
            "blocks": [("2026-07-05", NEG_VALUE)],
        }])
        warn_buf = io.StringIO()
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=warn_buf,
        )
        assert len(result[0].lista) == 1
        assert "campo vacío" not in warn_buf.getvalue()

    def test_multiple_people_one_row_each(self, tmp_path):
        csv_path = _write_wide_csv(tmp_path, [
            {"nombre": "ANA GARCIA", "ts": "2026/05/22 10:00:00",
             "blocks": [("2026-07-05", NEG_VALUE)]},
            {"nombre": "PEDRO LOPEZ", "ts": "2026/05/22 10:01:00",
             "blocks": [("2026-08-10", POS_VALUE), ("2026-09-02", NEG_VALUE)]},
        ])
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=io.StringIO(),
        )
        assert len(result) == 2
        ana = next(p for p in result if p.persona == "ANA GARCIA")
        pedro = next(p for p in result if p.persona == "PEDRO LOPEZ")
        assert len(ana.lista) == 1
        assert len(pedro.lista) == 2

    def test_wide_detection_logged(self, tmp_path):
        csv_path = _write_wide_csv(tmp_path, [{
            "nombre": "ANA GARCIA", "ts": "2026/05/22 10:00:00",
            "blocks": [("2026-07-05", NEG_VALUE)],
        }])
        warn_buf = io.StringIO()
        parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=warn_buf,
        )
        assert "formato wide" in warn_buf.getvalue()

    def test_wide_out_of_window_skipped(self, tmp_path):
        csv_path = _write_wide_csv(tmp_path, [{
            "nombre": "ANA GARCIA", "ts": "2026/05/22 10:00:00",
            "blocks": [("2026-10-05", NEG_VALUE), ("2026-07-05", POS_VALUE)],
        }])
        warn_buf = io.StringIO()
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=warn_buf,
        )
        assert len(result[0].lista) == 1
        assert result[0].lista[0].fecha == date(2026, 7, 5)
        assert "fuera de ventana" in warn_buf.getvalue()

    def test_wide_full_10_blocks_clipped(self, tmp_path):
        blocks = [(f"2026-07-{i:02d}", NEG_VALUE) for i in range(1, 11)]
        csv_path = _write_wide_csv(tmp_path, [{
            "nombre": "ANA GARCIA", "ts": "2026/05/22 10:00:00", "blocks": blocks,
        }])
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, cupo_max=10, warn_stream=io.StringIO(),
        )
        assert len(result[0].lista) == 10
        assert sum(1 for e in result[0].lista if e.duro) == 5

    def test_repeated_titles_read_positionally(self, tmp_path):
        # The core regression: 3 blocks with IDENTICAL headers must all be read,
        # not collapsed to the last by DictReader.
        csv_path = _write_wide_csv(tmp_path, [{
            "nombre": "ANA GARCIA", "ts": "2026/05/22 10:00:00",
            "blocks": [
                ("2026-07-05", NEG_VALUE),
                ("2026-07-12", NEG_VALUE),
                ("2026-07-19", POS_VALUE),
            ],
        }])
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=io.StringIO(),
        )
        assert len(result[0].lista) == 3

    def test_latest_submission_wins(self, tmp_path):
        # Same person submits twice; the later timestamp replaces the earlier.
        csv_path = _write_wide_csv(tmp_path, [
            {"nombre": "ANA GARCIA", "ts": "2026/05/22 10:32:00",
             "blocks": [("2026-08-22", NEG_VALUE)]},
            {"nombre": "ANA GARCIA", "ts": "2026/05/22 11:04:00",
             "blocks": [("2026-08-16", NEG_VALUE), ("2026-08-17", NEG_VALUE)]},
        ])
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=io.StringIO(),
        )
        assert len(result) == 1
        # The 8-22 entry from the older submission must be gone.
        assert [e.fecha for e in result[0].lista] == [
            date(2026, 8, 16), date(2026, 8, 17),
        ]

    def test_older_submission_after_newer_ignored(self, tmp_path):
        # Defensive: if CSV order puts the newer row first, the older is ignored.
        csv_path = _write_wide_csv(tmp_path, [
            {"nombre": "ANA GARCIA", "ts": "2026/05/22 11:04:00",
             "blocks": [("2026-08-16", NEG_VALUE)]},
            {"nombre": "ANA GARCIA", "ts": "2026/05/22 10:32:00",
             "blocks": [("2026-08-22", NEG_VALUE)]},
        ])
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=io.StringIO(),
        )
        assert [e.fecha for e in result[0].lista] == [date(2026, 8, 16)]

    def test_latest_wins_spanish_am_pm_format(self, tmp_path):
        # Regression: real Google Forms exports timestamps in 12h Spanish format
        # ("8:40:13 a. m. EEST" / "4:28:57 p. m. EEST") using a narrow no-break
        # space ( ) between the hour and "a.m./p.m.". Lexicographic string
        # comparison breaks AM/PM ordering because "4" < "8", treating the PM
        # submission as older than the AM one and silently dropping it.
        csv_path = _write_wide_csv(tmp_path, [
            {"nombre": "ANA GARCIA",
             "ts": "2026/05/22 8:40:13 a. m. EEST",
             "blocks": [("2026-08-17", NEG_VALUE)]},
            {"nombre": "ANA GARCIA",
             "ts": "2026/05/22 4:28:57 p. m. EEST",
             "blocks": [
                 ("2026-07-04", NEG_VALUE),
                 ("2026-07-05", NEG_VALUE),
                 ("2026-07-25", NEG_VALUE),
             ]},
        ])
        result = parse_csv_to_yaml(
            csv_path, tmp_path / "out.yaml",
            pool_nombres=POOL, cupo_duro=5, warn_stream=io.StringIO(),
        )
        assert len(result) == 1
        # PM submission must win: 3 entries from the afternoon, not the lone AM one.
        assert [e.fecha for e in result[0].lista] == [
            date(2026, 7, 4), date(2026, 7, 5), date(2026, 7, 25),
        ]


# ---------------------------------------------------------------------------
# Round-trip: write YAML, read back via load_preferencias
# ---------------------------------------------------------------------------

class TestRoundTrip:
    def test_csv_to_yaml_to_load(self, tmp_path):
        rows = [
            {COL_NOMBRE: "ANA GARCIA", COL_FECHA: "2026-07-05", COL_TIPO: NEG_VALUE},
            {COL_NOMBRE: "ANA GARCIA", COL_FECHA: "2026-08-15", COL_TIPO: POS_VALUE},
            {COL_NOMBRE: "PEDRO LOPEZ", COL_FECHA: "2026-09-01", COL_TIPO: NEG_VALUE},
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        out_yaml = tmp_path / "prefs.yaml"
        parse_csv_to_yaml(
            csv_path,
            out_yaml,
            pool_nombres=POOL,
            cupo_duro=2,
            warn_stream=io.StringIO(),
        )
        loaded = load_preferencias(out_yaml)
        assert len(loaded) == 2
        ana = next(p for p in loaded if p.persona == "ANA GARCIA")
        assert len(ana.lista) == 2
        assert ana.lista[0].duro is True   # rank 0 < cupo_duro=2
        assert ana.lista[1].duro is True   # rank 1 < cupo_duro=2


# ---------------------------------------------------------------------------
# match_persona — tolerant name matching with candidate suggestion
# ---------------------------------------------------------------------------

class TestMatchPersona:
    POOL_REAL = {
        "MARIA FERNANDEZ",
        "ZAIRA MONZÓ",
        "ENRIQUE MADRID",
        "ALEJANDRO MADRID",
        "JULIA DIAZ",
        "ELENA DIAZ",
        "AITOR GARCIA NAVARRO",
        "JOSE DANIEL ROMERO",
        "TOÑO ABENGOECHEA",
    }

    def test_exact_match(self):
        canon, sugg = match_persona("MARIA FERNANDEZ", self.POOL_REAL)
        assert canon == "MARIA FERNANDEZ"
        assert sugg is None

    def test_case_insensitive(self):
        canon, sugg = match_persona("maria fernandez", self.POOL_REAL)
        assert canon == "MARIA FERNANDEZ"
        assert sugg is None

    def test_accent_insensitive(self):
        # User omits the accent on MONZÓ
        canon, sugg = match_persona("ZAIRA MONZO", self.POOL_REAL)
        assert canon == "ZAIRA MONZÓ"
        assert sugg is None

    def test_enie_insensitive(self):
        canon, sugg = match_persona("tono abengoechea", self.POOL_REAL)
        assert canon == "TOÑO ABENGOECHEA"
        assert sugg is None

    def test_double_spaces_collapsed(self):
        canon, sugg = match_persona("MARIA   FERNANDEZ", self.POOL_REAL)
        assert canon == "MARIA FERNANDEZ"
        assert sugg is None

    def test_leading_trailing_whitespace(self):
        canon, sugg = match_persona("  MARIA FERNANDEZ  ", self.POOL_REAL)
        assert canon == "MARIA FERNANDEZ"

    def test_extra_apellido_matches_on_prefix(self):
        # User adds a second surname not in the canonical name
        canon, sugg = match_persona("MARIA FERNANDEZ LOPEZ", self.POOL_REAL)
        assert canon == "MARIA FERNANDEZ"
        assert sugg is None

    def test_missing_second_apellido_matches_on_prefix(self):
        # Form asks for name + first surname; canonical has a second surname.
        canon, sugg = match_persona("AITOR GARCIA", self.POOL_REAL)
        assert canon == "AITOR GARCIA NAVARRO"
        assert sugg is None

    def test_first_name_only_does_not_match_multitoken_pool(self):
        # A single token must not match a multi-token canonical (too ambiguous).
        canon, _ = match_persona("AITOR", self.POOL_REAL)
        assert canon is None

    def test_no_match_returns_suggestion(self):
        # Typo: FERNANDES instead of FERNANDEZ
        canon, sugg = match_persona("MARIA FERNANDES", self.POOL_REAL)
        assert canon is None
        assert sugg == "MARIA FERNANDEZ"

    def test_ambiguous_surname_disambiguated_by_first_name(self):
        # Two MADRID in pool; first name disambiguates
        canon, sugg = match_persona("enrique madrid", self.POOL_REAL)
        assert canon == "ENRIQUE MADRID"

    def test_completely_unknown_no_false_positive(self):
        canon, sugg = match_persona("PERSONA INEXISTENTE XYZ", self.POOL_REAL)
        assert canon is None

    def test_empty_pool_returns_none(self):
        canon, sugg = match_persona("MARIA FERNANDEZ", set())
        assert canon is None
        assert sugg is None


class TestValidatePreferenciasSuggestion:
    def test_unknown_persona_warning_includes_suggestion(self):
        pool = {"MARIA FERNANDEZ", "PEDRO LOPEZ"}
        pp = PersonPrefs(
            persona="MARIA FERNANDES",  # typo
            lista=[PrefEntry(fecha=date(2026, 7, 5), signo="-")],
        )
        warnings = validate_preferencias([pp], pool)
        joined = " ".join(warnings)
        assert "no está en el pool" in joined
        assert "MARIA FERNANDEZ" in joined  # suggestion surfaced


class TestParseCsvTolerantMatching:
    def test_csv_name_normalized_to_canonical(self, tmp_path):
        pool = {"MARIA FERNANDEZ", "ZAIRA MONZÓ"}
        rows = [
            {COL_NOMBRE: "maria fernandez", COL_FECHA: "2026-07-05", COL_TIPO: NEG_VALUE},
            {COL_NOMBRE: "Zaira Monzo", COL_FECHA: "2026-08-10", COL_TIPO: POS_VALUE},
        ]
        csv_path = _write_csv(tmp_path, rows, [COL_NOMBRE, COL_FECHA, COL_TIPO])
        out_yaml = tmp_path / "prefs.yaml"
        parse_csv_to_yaml(
            csv_path, out_yaml, pool_nombres=pool, cupo_duro=2,
            warn_stream=io.StringIO(),
        )
        loaded = load_preferencias(out_yaml)
        names = {p.persona for p in loaded}
        assert names == {"MARIA FERNANDEZ", "ZAIRA MONZÓ"}
