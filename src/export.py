"""Export schedule results to xlsx, csv and a markdown equity report.

Public API:
    export_all(schedule, solver, sched, output_dir) → ExportPaths
"""

from __future__ import annotations

import csv
import math
import statistics
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.calendar_data import CalendarDay
from src.model import ScheduleModel, _person_id
from src.parse_excel import Person

# ── colours (vivid but professional palette) ──────────────────────────────────
_FILL_WEEKEND = PatternFill(fill_type="solid", fgColor="C6E0B4")   # soft green
_FILL_HOLIDAY = PatternFill(fill_type="solid", fgColor="F4B084")   # warm orange
_FILL_HEADER  = PatternFill(fill_type="solid", fgColor="1F3864")   # deep navy
_FILL_ZEBRA   = PatternFill(fill_type="solid", fgColor="F2F6FB")   # very pale blue
_FILL_SUBHEADER = PatternFill(fill_type="solid", fgColor="D9E1F2")  # light blue
_FONT_HEADER  = Font(bold=True, color="FFFFFF", size=11)
_FONT_BOLD    = Font(bold=True)
_BORDER_THIN  = Border(
    left=Side(style="thin", color="BFBFBF"),
    right=Side(style="thin", color="BFBFBF"),
    top=Side(style="thin", color="BFBFBF"),
    bottom=Side(style="thin", color="BFBFBF"),
)

DAY_NAMES_ES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MONTH_NAMES_ES = [
    "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]
MONTH_ABBR_ES = ["", "ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _fmt_short_date(d: date) -> str:
    """Format a date as 'DD-mmm' in Spanish (e.g. '15-ago')."""
    return f"{d.day:02d}-{MONTH_ABBR_ES[d.month]}"


def _style_header_row(ws, n_cols: int) -> None:
    """Apply header styling to the first row of a sheet."""
    for c in range(1, n_cols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = _FILL_HEADER
        cell.font = _FONT_HEADER
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = _BORDER_THIN


@dataclass
class ExportPaths:
    xlsx: Path
    csv: Path
    report: Path


# ── helpers ──────────────────────────────────────────────────────────────────

def _today_stamp() -> str:
    return datetime.today().strftime("%Y-%m-%d")


def _availability(p: Person, days: list[CalendarDay]) -> int:
    """Number of days the person is not blocked in the window."""
    return sum(
        1 for day in days
        if not (
            day.date < p.fecha_inicio
            or any(r.start <= day.date <= r.end for r in p.vacaciones)
            or day.date in p.dias_comprometidos
        )
    )


# ── xlsx ─────────────────────────────────────────────────────────────────────

def write_xlsx(
    schedule: dict[date, list[str]],
    days: list[CalendarDay],
    path: Path,
    *,
    people: list[Person] | None = None,
    totals: dict[str, dict] | None = None,
) -> None:
    """Write a 4-sheet workbook: Cuadrante · Por persona · Long · Resumen.

    Args:
        schedule: dict[date, [5 names]] from extract_schedule.
        days: calendar days in the planning window.
        path: output xlsx path.
        people: pool list (needed for Por persona / availability columns). Optional
            for backwards compatibility; if None, those sheets degrade to a minimal
            form derived only from the schedule.
        totals: per-person aggregates {persona: {total, fds, festivos, avail, ratio}}.
            If None, derived from the schedule + days.
    """
    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # we'll create our own sheets in order

    per_person_totals = totals or _compute_per_person_totals(schedule, days, people)

    _write_sheet_cuadrante(wb, schedule, days)
    _write_sheet_por_persona(wb, schedule, days, per_person_totals)
    _write_sheet_long(wb, schedule, days)
    _write_sheet_resumen(wb, per_person_totals)
    _write_sheet_fds_detalle(wb, schedule, days)

    wb.save(path)


def _compute_per_person_totals(
    schedule: dict[date, list[str]],
    days: list[CalendarDay],
    people: list[Person] | None,
) -> dict[str, dict]:
    """Aggregate per-person metrics from the schedule (used when no explicit totals)."""
    weekend_dates = {day.date for day in days if day.is_weekend}
    holiday_dates = {day.date for day in days if day.is_holiday}
    name_to_avail: dict[str, int] = {}
    if people is not None:
        from src.display import display_name
        for p in people:
            name_to_avail[display_name(_person_id(p))] = _availability(p, days)

    counts: dict[str, dict] = {}
    for d, names in schedule.items():
        for n in names:
            row = counts.setdefault(n, {"total": 0, "fds": 0, "festivos": 0})
            row["total"] += 1
            if d in weekend_dates:
                row["fds"] += 1
            if d in holiday_dates:
                row["festivos"] += 1

    # Add availability + ratio
    for name, row in counts.items():
        avail = name_to_avail.get(name, len(days))
        row["avail"] = avail
        row["ratio"] = round(row["total"] / avail, 3) if avail > 0 else 0.0

    # People who never got assigned still deserve a row
    for name, avail in name_to_avail.items():
        if name not in counts:
            counts[name] = {"total": 0, "fds": 0, "festivos": 0, "avail": avail, "ratio": 0.0}

    return counts


def _write_sheet_cuadrante(wb, schedule, days) -> None:
    ws = wb.create_sheet("Cuadrante")
    headers = ["Fecha", "Día", "G1", "G2", "G3", "G4", "G5", "Tipo"]
    ws.append(headers)
    _style_header_row(ws, len(headers))
    ws.row_dimensions[1].height = 22

    zebra_idx = 0
    for day in days:
        d = day.date
        names = schedule.get(d, [])
        day_label = DAY_NAMES_ES[d.weekday()]
        if day.is_holiday:
            tipo, fill = "Festivo", _FILL_HOLIDAY
        elif day.is_weekend:
            tipo, fill = "FdS", _FILL_WEEKEND
        else:
            tipo = ""
            fill = _FILL_ZEBRA if zebra_idx % 2 == 0 else None
            zebra_idx += 1

        row_data = [d.strftime("%d/%m/%Y"), day_label] + names + [""] * (5 - len(names)) + [tipo]
        ws.append(row_data)
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=ws.max_row, column=c)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = _BORDER_THIN
            if fill:
                cell.fill = fill
        # Bold the tipo column when it has a value
        if tipo:
            ws.cell(row=ws.max_row, column=len(headers)).font = _FONT_BOLD
        ws.row_dimensions[ws.max_row].height = 18

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    for i, w in enumerate([12, 6, 26, 26, 26, 26, 26, 10], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _write_sheet_por_persona(wb, schedule, days, totals) -> None:
    ws = wb.create_sheet("Por persona")
    headers = ["Persona", "Total", "FdS", "Festivos", "Disponibles", "Ratio", "Fechas"]
    ws.append(headers)
    _style_header_row(ws, len(headers))

    weekend_dates = {day.date for day in days if day.is_weekend}
    holiday_dates = {day.date for day in days if day.is_holiday}

    # Build per-person list of dates from the schedule
    by_person: dict[str, list[date]] = {}
    for d, names in schedule.items():
        for n in names:
            by_person.setdefault(n, []).append(d)
    for v in by_person.values():
        v.sort()

    def _fmt_dates(name: str) -> str:
        labels = []
        for d in by_person.get(name, []):
            label = _fmt_short_date(d)
            if d in holiday_dates:
                label += " (Festivo)"
            elif d in weekend_dates:
                label += " (FdS)"
            labels.append(label)
        return " · ".join(labels)

    ws.row_dimensions[1].height = 22
    sorted_names = sorted(totals.keys(), key=str.lower)
    for i, name in enumerate(sorted_names):
        row = totals[name]
        ws.append([
            name,
            row["total"],
            row["fds"],
            row["festivos"],
            row["avail"],
            row["ratio"],
            _fmt_dates(name),
        ])
        fill = _FILL_ZEBRA if i % 2 == 1 else None
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=ws.max_row, column=c)
            cell.border = _BORDER_THIN
            cell.alignment = Alignment(
                horizontal="left" if c in (1, 7) else "center",
                vertical="center",
                wrap_text=(c == 7),
            )
            if fill:
                cell.fill = fill
        ws.cell(row=ws.max_row, column=1).font = _FONT_BOLD
        ws.cell(row=ws.max_row, column=6).number_format = "0.000"

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    for i, w in enumerate([28, 8, 6, 10, 13, 8, 110], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _write_sheet_long(wb, schedule, days) -> None:
    ws = wb.create_sheet("Long")
    headers = ["Fecha", "Día", "Mes", "Tipo", "Persona"]
    ws.append(headers)
    _style_header_row(ws, len(headers))

    weekend_dates = {day.date for day in days if day.is_weekend}
    holiday_dates = {day.date for day in days if day.is_holiday}

    ws.row_dimensions[1].height = 22
    zebra_day = 0
    for day in days:
        d = day.date
        names = schedule.get(d, [])
        day_label = DAY_NAMES_ES[d.weekday()]
        mes = MONTH_NAMES_ES[d.month]
        if d in holiday_dates:
            tipo, fill = "Festivo", _FILL_HOLIDAY
        elif d in weekend_dates:
            tipo, fill = "FdS", _FILL_WEEKEND
        else:
            tipo = "—"
            fill = _FILL_ZEBRA if zebra_day % 2 == 0 else None
            zebra_day += 1

        for persona in names:
            ws.append([d.strftime("%d/%m/%Y"), day_label, mes, tipo, persona])
            for c in range(1, len(headers) + 1):
                cell = ws.cell(row=ws.max_row, column=c)
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = _BORDER_THIN
                if fill:
                    cell.fill = fill
            if tipo in ("FdS", "Festivo"):
                ws.cell(row=ws.max_row, column=4).font = _FONT_BOLD

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    for i, w in enumerate([12, 6, 12, 10, 28], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _write_sheet_resumen(wb, totals) -> None:
    ws = wb.create_sheet("Resumen")
    headers = ["Métrica", "Mín", "Máx", "Spread (max−min)", "Media", "Desv. típica"]
    ws.append(headers)
    _style_header_row(ws, len(headers))

    def _stats(vals: list[float]) -> tuple[float, float, float, float, float]:
        if not vals:
            return 0, 0, 0, 0.0, 0.0
        mn = min(vals); mx = max(vals)
        mean = sum(vals) / len(vals)
        if len(vals) > 1:
            std = statistics.stdev(vals)
        else:
            std = 0.0
        return mn, mx, mx - mn, mean, std

    totales   = [r["total"]    for r in totals.values()]
    fds       = [r["fds"]      for r in totals.values()]
    festivos  = [r["festivos"] for r in totals.values()]
    ratios    = [r["ratio"]    for r in totals.values()]

    ws.row_dimensions[1].height = 24
    blocks = [
        ("Total guardias",        totales,  "int"),
        ("Fines de semana (FdS)", fds,      "int"),
        ("Festivos",              festivos, "int"),
        ("Ratio carga/disponibles", ratios, "float"),
    ]
    for i, (label, vals, kind) in enumerate(blocks):
        mn, mx, sp, mean, std = _stats(vals)
        if kind == "int":
            ws.append([label, mn, mx, sp, round(mean, 2), round(std, 2)])
        else:
            ws.append([label, round(mn, 3), round(mx, 3), round(sp, 3), round(mean, 3), round(std, 3)])
        fill = _FILL_ZEBRA if i % 2 == 1 else None
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=ws.max_row, column=c)
            cell.border = _BORDER_THIN
            cell.alignment = Alignment(
                horizontal="left" if c == 1 else "center",
                vertical="center",
            )
            if fill:
                cell.fill = fill
        ws.cell(row=ws.max_row, column=1).font = _FONT_BOLD

    ws.append([])
    sub_row = ws.max_row + 1
    ws.append(["Pool total", len(totals), "", "", "", ""])
    ws.append(["Cobertura", "5 personas/día", "", "", "", ""])
    for r in (sub_row, sub_row + 1):
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=r, column=c)
            cell.fill = _FILL_SUBHEADER
            cell.border = _BORDER_THIN
            cell.alignment = Alignment(
                horizontal="left" if c == 1 else "center",
                vertical="center",
            )
        ws.cell(row=r, column=1).font = _FONT_BOLD

    for i, w in enumerate([30, 12, 12, 20, 12, 14], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


def _write_sheet_fds_detalle(wb, schedule, days) -> None:
    """Sheet 'FdS/Festivos' — one row per person with their Fri/Sat/Sun assignments."""
    ws = wb.create_sheet("Viernes-Sab-Dom")

    # Classify days
    friday_dates  = {day.date for day in days if day.date.weekday() == 4}
    saturday_dates = {day.date for day in days if day.date.weekday() == 5}
    sunday_dates  = {day.date for day in days if day.date.weekday() == 6}
    holiday_dates = {day.date for day in days if day.is_holiday}

    # Build per-person assignment sets
    by_person: dict[str, list[date]] = {}
    for d, names in schedule.items():
        for n in names:
            by_person.setdefault(n, []).append(d)
    for v in by_person.values():
        v.sort()

    # Aggregate fri/sat/sun dates per person
    def _fds_dates(name: str) -> tuple[list[date], list[date], list[date]]:
        assigned = by_person.get(name, [])
        fris = [d for d in assigned if d in friday_dates]
        sats = [d for d in assigned if d in saturday_dates]
        suns = [d for d in assigned if d in sunday_dates]
        return fris, sats, suns

    def _fmt_list(dates: list[date]) -> str:
        labels = []
        for d in dates:
            label = _fmt_short_date(d)
            if d in holiday_dates:
                label += "✦"
            labels.append(label)
        return "  ·  ".join(labels) if labels else "—"

    headers = [
        "Persona",
        "Viernes (n)", "Viernes",
        "Sábados (n)", "Sábados",
        "Domingos (n)", "Domingos",
        "Total V+S+D",
    ]
    ws.append(headers)
    _style_header_row(ws, len(headers))
    ws.row_dimensions[1].height = 22

    sorted_names = sorted(by_person.keys(), key=str.lower)
    for idx, name in enumerate(sorted_names):
        fris, sats, suns = _fds_dates(name)
        total_vsd = len(fris) + len(sats) + len(suns)
        ws.append([
            name,
            len(fris), _fmt_list(fris),
            len(sats), _fmt_list(sats),
            len(suns), _fmt_list(suns),
            total_vsd,
        ])
        fill = _FILL_ZEBRA if idx % 2 == 1 else None
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=ws.max_row, column=c)
            cell.border = _BORDER_THIN
            is_list_col = c in (3, 5, 7)
            cell.alignment = Alignment(
                horizontal="left" if is_list_col or c == 1 else "center",
                vertical="center",
                wrap_text=is_list_col,
            )
            if fill:
                cell.fill = fill
        ws.cell(row=ws.max_row, column=1).font = _FONT_BOLD

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    for i, w in enumerate([28, 12, 55, 12, 55, 13, 55, 12], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


# ── csv ──────────────────────────────────────────────────────────────────────

def write_csv(
    schedule: dict[date, list[str]],
    days: list[CalendarDay],
    people: list[Person],
    path: Path,
) -> None:
    """Person × day matrix: 1 if assigned, 0 otherwise."""
    from src.display import display_name

    # Schedule values are already display names (extract_schedule applies it).
    # We must match the row label against the schedule entries, so both go
    # through display_name to stay aligned.
    person_ids = [display_name(_person_id(p)) for p in people]
    date_list = [day.date for day in days]

    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Persona"] + [d.isoformat() for d in date_list])
        for pid in person_ids:
            row = [pid] + [
                1 if pid in schedule.get(d, []) else 0
                for d in date_list
            ]
            writer.writerow(row)


# ── markdown equity report ────────────────────────────────────────────────────

def write_equity_report(
    solver,
    sched: ScheduleModel,
    path: Path,
) -> None:
    """Generate reporte-equidad.md with per-person metrics and summary stats."""
    from ortools.sat.python import cp_model  # local import to avoid circular

    @dataclass
    class Row:
        name: str
        total: int
        fds: int
        festivos: int
        avail: int
        ratio: float  # guardias / disponibles

    from src.display import display_name

    rows: list[Row] = []
    for i, p in enumerate(sched.people):
        name = display_name(_person_id(p))
        total = solver.value(sched.total_guardias[i])
        fds = solver.value(sched.total_fds[i])
        festivos = solver.value(sched.total_festivos[i])
        avail = _availability(p, sched.days)
        ratio = round(total / avail, 3) if avail > 0 else 0.0
        rows.append(Row(name, total, fds, festivos, avail, ratio))

    rows.sort(key=lambda r: r.name)

    lines: list[str] = []
    stamp = _today_stamp()

    lines.append(f"# Reporte de Equidad — Cuadrante Guardias Verano 2026")
    lines.append(f"")
    lines.append(f"Generado: {stamp}  |  Ventana: 1-jul a 30-sep 2026 (92 días)  |  Cobertura: 5 personas/día")
    lines.append(f"")

    # ── per-person table ──────────────────────────────────────────────────────
    lines.append("## Carga por persona")
    lines.append("")
    lines.append("| Persona | Total | FdS | Festivos | Disponibles | Ratio |")
    lines.append("|---------|------:|----:|---------:|------------:|------:|")
    for r in rows:
        lines.append(
            f"| {r.name} | {r.total} | {r.fds} | {r.festivos} | {r.avail} | {r.ratio:.3f} |"
        )
    lines.append("")

    # ── summary stats ─────────────────────────────────────────────────────────
    totals    = [r.total    for r in rows]
    fdss      = [r.fds      for r in rows]
    festivos  = [r.festivos for r in rows]
    ratios    = [r.ratio    for r in rows]

    def _stats(vals: list[int | float]) -> tuple:
        mn = min(vals)
        mx = max(vals)
        spread = mx - mn
        std = statistics.stdev(vals) if len(vals) > 1 else 0.0
        return mn, mx, spread, std

    t_mn, t_mx, t_sp, t_sd = _stats(totals)
    f_mn, f_mx, f_sp, f_sd = _stats(fdss)
    h_mn, h_mx, h_sp, h_sd = _stats(festivos)
    r_mn, r_mx, r_sp, r_sd = _stats(ratios)

    lines.append("## Resumen estadístico")
    lines.append("")
    lines.append("| Métrica | Mín | Máx | Spread (max-min) | SD |")
    lines.append("|---------|----:|----:|----------------:|---:|")
    lines.append(f"| Total guardias | {t_mn} | {t_mx} | {t_sp} | {t_sd:.2f} |")
    lines.append(f"| Fines de semana | {f_mn} | {f_mx} | {f_sp} | {f_sd:.2f} |")
    lines.append(f"| Festivos | {h_mn} | {h_mx} | {h_sp} | {h_sd:.2f} |")
    lines.append(f"| Ratio guardias/disponibles | {r_mn:.3f} | {r_mx:.3f} | {r_sp:.3f} | {r_sd:.3f} |")
    lines.append("")

    # ── interpretation note ───────────────────────────────────────────────────
    lines.append("## Notas")
    lines.append("")
    lines.append(
        "- **Spread** = max − min. Objetivo: spread FdS ≤ 2, spread festivos ≤ 1."
    )
    lines.append(
        "- **Ratio** = guardias asignadas / días disponibles en ventana. "
        "Normaliza por vacaciones individuales; cuanto más cercano entre personas, más justo."
    )
    lines.append(
        "- **Disponibles** = días de ventana (92) − días de vacaciones − días comprometidos "
        "− días antes de fecha de incorporación."
    )
    lines.append("")
    lines.append("---")
    lines.append("_Cuadrante generado con solver CP-SAT (OR-Tools). Reproducible con semilla fija._")

    path.write_text("\n".join(lines), encoding="utf-8")


# ── public entry point ────────────────────────────────────────────────────────

def export_all(
    schedule: dict[date, list[str]],
    solver,
    sched: ScheduleModel,
    output_dir: str | Path,
) -> ExportPaths:
    """Write all three artefacts and return their paths."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    stamp = _today_stamp()
    xlsx_path   = out / f"cuadrante-final-{stamp}.xlsx"
    csv_path    = out / f"cuadrante-final-por-persona-{stamp}.csv"
    report_path = out / f"reporte-equidad-final-{stamp}.md"

    # Build per-person totals from the solver (authoritative source).
    from src.display import display_name
    totals: dict[str, dict] = {}
    for i, p in enumerate(sched.people):
        name = display_name(_person_id(p))
        total = solver.value(sched.total_guardias[i])
        fds = solver.value(sched.total_fds[i])
        festivos = solver.value(sched.total_festivos[i])
        avail = _availability(p, sched.days)
        ratio = round(total / avail, 3) if avail > 0 else 0.0
        totals[name] = {
            "total": total, "fds": fds, "festivos": festivos,
            "avail": avail, "ratio": ratio,
        }

    write_xlsx(schedule, sched.days, xlsx_path, people=sched.people, totals=totals)
    write_csv(schedule, sched.days, sched.people, csv_path)
    write_equity_report(solver, sched, report_path)

    return ExportPaths(xlsx=xlsx_path, csv=csv_path, report=report_path)
