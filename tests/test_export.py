"""Tests for src/export.py: file creation, structure and basic content."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import openpyxl
import pytest
from ortools.sat.python import cp_model

from src.calendar_data import build_calendar
from src.export import export_all, write_csv, write_equity_report, write_xlsx
from src.model import build_model, _person_id
from src.overrides import load_overrides
from src.parse_excel import parse_pool
from src.solve import extract_schedule, solve_lexicographic

EXCEL_PATH = "input/VACACIONES 2026 PARA GUARDIAS.xlsx"


# ── shared fixtures (solver run once per module) ──────────────────────────────

@pytest.fixture(scope="module")
def pool():
    return parse_pool(EXCEL_PATH)


@pytest.fixture(scope="module")
def calendar():
    return build_calendar()


@pytest.fixture(scope="module")
def solved(pool, calendar):
    sched = build_model(pool, calendar)
    solver, status = solve_lexicographic(sched, time_limit_s=60, random_seed=42)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), "solver failed during export tests"
    schedule = extract_schedule(solver, sched)
    return solver, sched, schedule


@pytest.fixture(scope="module")
def export_paths(solved, tmp_path_factory):
    solver, sched, schedule = solved
    out = tmp_path_factory.mktemp("output")
    paths = export_all(schedule, solver, sched, out)
    return paths, schedule, sched, solver


# ── xlsx tests ────────────────────────────────────────────────────────────────

class TestXlsx:
    def test_file_created(self, export_paths):
        paths, *_ = export_paths
        assert paths.xlsx.exists(), "xlsx not created"

    def test_sheet_name(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        assert "Cuadrante" in wb.sheetnames

    def test_row_count(self, export_paths, calendar):
        """Header + 92 data rows."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Cuadrante"]
        assert ws.max_row == 1 + len(calendar)

    def test_header_columns(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Cuadrante"]
        headers = [ws.cell(1, c).value for c in range(1, 9)]
        assert headers == ["Fecha", "Día", "G1", "G2", "G3", "G4", "G5", "Tipo"]

    def test_five_names_per_day(self, export_paths):
        """Every data row has exactly 5 non-empty name cells (cols 3-7)."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Cuadrante"]
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            names = [row[i].value for i in range(2, 7) if row[i].value]
            assert len(names) == 5, f"Row {row[0].value}: expected 5 names, got {len(names)}"

    def test_holiday_row_has_tipo(self, export_paths):
        """15-ago row has 'Festivo' in the Tipo column."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Cuadrante"]
        holiday_str = "15/08/2026"
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
            if row[0] == holiday_str:
                assert row[7] == "Festivo", f"Expected 'Festivo', got '{row[7]}'"
                break
        else:
            pytest.fail("Row for 15/08/2026 not found in xlsx")

    def test_weekend_row_has_fds_tipo(self, export_paths):
        """A known Saturday (2026-07-04) has 'FdS' tipo."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Cuadrante"]
        # 2026-07-04 is a Saturday
        saturday = "04/07/2026"
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
            if row[0] == saturday:
                assert row[7] == "FdS", f"Expected 'FdS', got '{row[7]}'"
                break
        else:
            pytest.fail("Row for 04/07/2026 not found in xlsx")

    def test_cuadrante_has_autofilter(self, export_paths):
        """Cuadrante sheet has Excel autofilter enabled on the header row."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Cuadrante"]
        assert ws.auto_filter.ref is not None, "Cuadrante sheet missing autofilter"

    def test_cuadrante_has_freeze_panes(self, export_paths):
        """Cuadrante sheet has the header row frozen."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Cuadrante"]
        assert ws.freeze_panes == "A2"


class TestXlsxMultiSheet:
    """Tests for the new multi-sheet layout (Cuadrante, Por persona, Long, Resumen)."""

    def test_has_four_sheets(self, export_paths):
        """xlsx contains all five required sheets in order."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        assert wb.sheetnames == ["Cuadrante", "Por persona", "Long", "Resumen", "Viernes-Sab-Dom"]

    # ---- Por persona ------------------------------------------------------
    def test_por_persona_sheet_exists(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        assert "Por persona" in wb.sheetnames

    def test_por_persona_header(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Por persona"]
        headers = [ws.cell(1, c).value for c in range(1, 8)]
        assert headers == [
            "Persona", "Total", "FdS", "Festivos", "Disponibles", "Ratio", "Fechas",
        ]

    def test_por_persona_row_count(self, export_paths, pool):
        """One row per person in the pool."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Por persona"]
        assert ws.max_row == 1 + len(pool)

    def test_por_persona_totals_match_schedule(self, export_paths, solved):
        """The Total column matches the schedule (count of assignments)."""
        from src.display import display_name
        paths, *_ = export_paths
        _, _, schedule_data = solved
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Por persona"]
        expected_by_person: dict[str, int] = {}
        for d, names in schedule_data.items():
            for n in names:
                expected_by_person[n] = expected_by_person.get(n, 0) + 1
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
            persona, total = row[0], row[1]
            assert total == expected_by_person.get(persona, 0), (
                f"{persona}: Por persona says {total}, schedule says "
                f"{expected_by_person.get(persona, 0)}"
            )

    def test_por_persona_has_autofilter(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Por persona"]
        assert ws.auto_filter.ref is not None

    # ---- Long -------------------------------------------------------------
    def test_long_sheet_exists(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        assert "Long" in wb.sheetnames

    def test_long_header(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Long"]
        headers = [ws.cell(1, c).value for c in range(1, 6)]
        assert headers == ["Fecha", "Día", "Mes", "Tipo", "Persona"]

    def test_long_row_count_matches_assignments(self, export_paths, solved, calendar):
        """One row per (day, person) assignment = 92 × 5 = 460 in normal case."""
        paths, *_ = export_paths
        _, _, schedule_data = solved
        total_assignments = sum(len(names) for names in schedule_data.values())
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Long"]
        assert ws.max_row == 1 + total_assignments

    def test_long_has_autofilter(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Long"]
        assert ws.auto_filter.ref is not None

    def test_long_each_person_count_matches(self, export_paths, solved):
        """Counting rows per persona in Long equals total assignments per persona."""
        paths, *_ = export_paths
        _, _, schedule_data = solved
        expected: dict[str, int] = {}
        for names in schedule_data.values():
            for n in names:
                expected[n] = expected.get(n, 0) + 1
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Long"]
        counted: dict[str, int] = {}
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
            persona = row[4]
            counted[persona] = counted.get(persona, 0) + 1
        assert counted == expected

    # ---- Resumen ----------------------------------------------------------
    def test_resumen_sheet_exists(self, export_paths):
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        assert "Resumen" in wb.sheetnames

    def test_resumen_has_key_metrics(self, export_paths):
        """Resumen sheet mentions the four core metrics."""
        paths, *_ = export_paths
        wb = openpyxl.load_workbook(paths.xlsx)
        ws = wb["Resumen"]
        all_values = " ".join(
            str(cell.value)
            for row in ws.iter_rows()
            for cell in row
            if cell.value is not None
        ).lower()
        assert "total" in all_values
        assert "fines de semana" in all_values or "fds" in all_values
        assert "festivos" in all_values
        assert "ratio" in all_values


# ── csv tests ─────────────────────────────────────────────────────────────────

class TestCsv:
    def test_file_created(self, export_paths):
        paths, *_ = export_paths
        assert paths.csv.exists()

    def test_row_count(self, export_paths, pool):
        """Header + one row per person."""
        paths, *_ = export_paths
        with open(paths.csv, encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        assert len(rows) == 1 + len(pool)

    def test_column_count(self, export_paths, calendar):
        """Persona column + 92 date columns."""
        paths, *_ = export_paths
        with open(paths.csv, encoding="utf-8") as fh:
            header = next(csv.reader(fh))
        assert len(header) == 1 + len(calendar)

    def test_header_first_cell(self, export_paths):
        paths, *_ = export_paths
        with open(paths.csv, encoding="utf-8") as fh:
            header = next(csv.reader(fh))
        assert header[0] == "Persona"

    def test_binary_values(self, export_paths, pool):
        """All data cells are '0' or '1'."""
        paths, *_ = export_paths
        with open(paths.csv, encoding="utf-8") as fh:
            reader = csv.reader(fh)
            next(reader)  # skip header
            for row in reader:
                for val in row[1:]:
                    assert val in ("0", "1"), f"Unexpected csv value: {val!r}"

    def test_row_sums_match_schedule(self, export_paths, solved):
        """Each person's total assignments in csv matches the schedule."""
        paths, schedule, sched, solver = export_paths
        _, _, schedule_data = solved
        with open(paths.csv, encoding="utf-8") as fh:
            reader = csv.reader(fh)
            header = next(reader)
            date_cols = [date.fromisoformat(h) for h in header[1:]]
            for row in reader:
                pid = row[0]
                assigned_count = sum(int(v) for v in row[1:])
                expected = sum(1 for d in date_cols if pid in schedule_data.get(d, []))
                assert assigned_count == expected, (
                    f"{pid}: csv says {assigned_count}, schedule says {expected}"
                )


# ── markdown report tests ─────────────────────────────────────────────────────

class TestEquityReport:
    def test_file_created(self, export_paths):
        paths, *_ = export_paths
        assert paths.report.exists()

    def test_has_all_person_names(self, export_paths, pool):
        from src.display import display_name
        paths, *_ = export_paths
        text = paths.report.read_text(encoding="utf-8")
        for p in pool:
            pid = display_name(_person_id(p))
            assert pid in text, f"Person '{pid}' not found in equity report"

    def test_has_summary_section(self, export_paths):
        paths, *_ = export_paths
        text = paths.report.read_text(encoding="utf-8")
        assert "## Resumen estadístico" in text

    def test_has_table_headers(self, export_paths):
        paths, *_ = export_paths
        text = paths.report.read_text(encoding="utf-8")
        assert "| Persona |" in text
        assert "| Total |" in text

    def test_spread_fds_in_report(self, export_paths):
        """The report mentions 'Fines de semana' spread."""
        paths, *_ = export_paths
        text = paths.report.read_text(encoding="utf-8")
        assert "Fines de semana" in text

    def test_report_is_utf8(self, export_paths):
        paths, *_ = export_paths
        # Should not raise
        paths.report.read_text(encoding="utf-8")


class TestCsvNamesMatchPool:
    """Every name in the output CSV must match a display_name from the full pool
    (Excel + nuevos-integrantes.yaml). Catches silent mismatches between export
    and audit/verification scripts that use parse_pool_extended as source of truth.

    Uses the real output-v2 CSV (produced by solve_v2) instead of the v1 fixture,
    because only solve_v2 includes the new pool members from nuevos-integrantes.yaml.
    The test is skipped if the CSV hasn't been generated yet (CI without a prior solve run).
    """

    NUEVOS_PATH = "nuevos-integrantes.yaml"
    CSV_GLOB = "output-v2/cuadrante-final-por-persona-*.csv"

    @pytest.fixture
    def latest_csv(self):
        from pathlib import Path
        candidates = sorted(Path(".").glob(self.CSV_GLOB))
        if not candidates:
            pytest.skip("No output-v2 CSV found — run solve_v2 first")
        return candidates[-1]

    def _pool_display(self):
        from src.display import display_name
        from src.parse_excel import parse_pool_extended
        full_pool = parse_pool_extended(EXCEL_PATH, self.NUEVOS_PATH)
        return {display_name(f"{p.nombre} {p.apellido}".strip()) for p in full_pool}

    def test_csv_names_subset_of_pool(self, latest_csv):
        pool_display = self._pool_display()
        with open(latest_csv, encoding="utf-8") as fh:
            csv_names = [row["Persona"] for row in csv.DictReader(fh)]
        unknown = [n for n in csv_names if n not in pool_display]
        assert not unknown, (
            f"Nombres en CSV sin correspondencia en pool (posible cambio de display_name): {unknown}"
        )

    def test_pool_names_subset_of_csv(self, latest_csv):
        pool_display = self._pool_display()
        with open(latest_csv, encoding="utf-8") as fh:
            csv_names = {row["Persona"] for row in csv.DictReader(fh)}
        missing = pool_display - csv_names
        assert not missing, (
            f"Personas del pool ausentes en CSV (nueva persona sin aparecer en output): {missing}"
        )
