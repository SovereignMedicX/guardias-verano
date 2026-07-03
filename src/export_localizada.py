"""Salidas del feature de localizadas: delta oficial↔interno, xlsx, csv, reporte.

Writers dedicados (no reusan export.py, que asume el modelo presencial de 5/día).
Las etiquetas de persona se renderizan con display_name para casar con el
cuadrante presencial.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from src.calendar_data import HOLIDAYS
from src.display import display_name
from src.export import (  # reutiliza el mismo estilo que el cuadrante presencial
    DAY_NAMES_ES,
    _BORDER_THIN,
    _FILL_HOLIDAY,
    _FILL_SUBHEADER,
    _FILL_WEEKEND,
    _FILL_ZEBRA,
    _FONT_BOLD,
    _style_header_row,
)
from src.localizadas_data import DIVAS, HSA, Slot
from src.model_v2 import _person_id
from src.parse_excel import Person
from src.presencial_input import PresencialSchedule, fds_presencial_counts

_DIAS = ["L", "M", "X", "J", "V", "S", "D"]


def _slot_key(s: Slot) -> tuple:
    return (s.fecha, s.servicio)


def _slot_label(s: Slot) -> str:
    return f"{s.fecha.isoformat()} {s.servicio}"


def compute_delta(
    oficial: dict[Slot, str], interno: dict[Slot, str]
) -> list[dict]:
    """Slots donde oficial e interno asignan personas distintas."""
    delta: list[dict] = []
    for slot in sorted(set(oficial) | set(interno), key=_slot_key):
        o = oficial.get(slot)
        i = interno.get(slot)
        if o != i:
            delta.append({"slot": slot, "oficial": o, "interno": i})
    return delta


# --------------------------------------------------------------------------- #
# Writers                                                                     #
# --------------------------------------------------------------------------- #
def write_localizada_csv(
    assignment: dict[Slot, str], slots: list[Slot], pool: list[Person], path
) -> None:
    """Matriz persona × slot (celdas 0/1)."""
    cols = sorted(slots, key=_slot_key)
    header = ["Persona"] + [_slot_label(s) for s in cols]
    lines = [",".join(header)]
    for p in pool:
        pid = _person_id(p)
        cells = ["1" if assignment.get(s) == pid else "0" for s in cols]
        lines.append(",".join([display_name(pid)] + cells))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_localizada_xlsx(
    assignment: dict[Slot, str],
    slots: list[Slot],
    path,
    *,
    sched: PresencialSchedule,
) -> None:
    """Libro estilo 'cuadrante full': hoja Cuadrante (día a día, con el presencial
    de cada día en la misma vista) + hoja Por persona."""
    wb = Workbook()
    wb.remove(wb.active)
    _write_loc_cuadrante(wb, assignment, slots, sched)
    _write_loc_por_persona(wb, assignment, slots)
    wb.save(path)


def _write_loc_cuadrante(wb, assignment, slots, sched) -> None:
    """Una fila por día de finde: localizadas (DIVAS/HSA) + los 5 de presencial."""
    ws = wb.create_sheet("Cuadrante")
    headers = [
        "Fecha", "Día", "DIVAS", "HSA",
        "Presencial 1", "Presencial 2", "Presencial 3", "Presencial 4", "Presencial 5",
        "Tipo",
    ]
    ws.append(headers)
    _style_header_row(ws, len(headers))
    ws.row_dimensions[1].height = 22

    by_fs = {(s.fecha, s.servicio): assignment.get(s) for s in slots}
    for d in sorted({s.fecha for s in slots}):
        festivo = d in HOLIDAYS
        fill = _FILL_HOLIDAY if festivo else _FILL_WEEKEND
        divas_pid = by_fs.get((d, DIVAS))
        hsa_pid = by_fs.get((d, HSA))
        pres = sorted(display_name(pid) for pid in sched.people_on(d))
        pres += [""] * (5 - len(pres))
        ws.append(
            [
                d.strftime("%d/%m/%Y"),
                DAY_NAMES_ES[d.weekday()],
                display_name(divas_pid) if divas_pid else "",
                display_name(hsa_pid) if hsa_pid else "",
            ]
            + pres[:5]
            + ["Festivo" if festivo else "FdS"]
        )
        r = ws.max_row
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = _BORDER_THIN
            cell.alignment = Alignment(horizontal="center", vertical="center")
            if c in (3, 4):  # bloque localizada (resaltado en azul claro)
                cell.fill = _FILL_SUBHEADER
                if cell.value:
                    cell.font = _FONT_BOLD
            else:  # bloque presencial + fecha + tipo (verde / naranja festivo)
                cell.fill = fill
        ws.cell(row=r, column=len(headers)).font = _FONT_BOLD
        ws.row_dimensions[r].height = 18

    ws.freeze_panes = "C2"  # fija Fecha+Día al desplazar hacia las columnas de presencial
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    for i, w in enumerate([12, 6, 24, 24, 22, 22, 22, 22, 22, 9], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _write_loc_por_persona(wb, assignment, slots) -> None:
    ws = wb.create_sheet("Por persona")
    headers = ["Persona", "Localizadas", "Fechas"]
    ws.append(headers)
    _style_header_row(ws, len(headers))
    ws.row_dimensions[1].height = 22

    by_person: dict[str, list[Slot]] = defaultdict(list)
    for s, pid in assignment.items():
        by_person[pid].append(s)
    for i, pid in enumerate(sorted(by_person, key=lambda p: display_name(p).lower())):
        ss = sorted(by_person[pid], key=_slot_key)
        ws.append([display_name(pid), len(ss), ", ".join(_slot_label(s) for s in ss)])
        fill = _FILL_ZEBRA if i % 2 == 1 else None
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=ws.max_row, column=c)
            cell.border = _BORDER_THIN
            cell.alignment = Alignment(
                horizontal="left" if c in (1, 3) else "center",
                vertical="center",
                wrap_text=(c == 3),
            )
            if fill:
                cell.fill = fill
        ws.cell(row=ws.max_row, column=1).font = _FONT_BOLD

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    for i, w in enumerate([28, 12, 90], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


# --------------------------------------------------------------------------- #
# Reporte markdown                                                            #
# --------------------------------------------------------------------------- #
def _counts(assignment: dict[Slot, str], pool: list[Person]) -> dict[str, int]:
    c = {_person_id(p): 0 for p in pool}
    for pid in assignment.values():
        c[pid] = c.get(pid, 0) + 1
    return c


def _spread_nonzero(counts: dict[str, int]) -> int:
    nz = [v for v in counts.values() if v > 0]
    return (max(nz) - min(nz)) if nz else 0


def build_localizada_report(
    oficial_res,
    interno_res,
    delta: list[dict],
    sched: PresencialSchedule,
    pool: list[Person],
    slots: list[Slot],
) -> str:
    """Reporte markdown: resumen, delta, degradación, carga + alivio por persona."""
    ofi = oficial_res.assignment
    inte = interno_res.assignment
    c_ofi = _counts(ofi, pool)
    c_int = _counts(inte, pool)
    fds = fds_presencial_counts(sched, pool)

    lines: list[str] = []
    lines.append("# Localizadas de fin de semana (HSA / DIVAS)")
    lines.append("")
    lines.append(
        f"Ventana 1-jul–30-sep 2026 · {len(slots)} slots de localizada de finde "
        f"({sum(1 for s in slots if s.servicio == 'DIVAS')} DIVAS + "
        f"{sum(1 for s in slots if s.servicio == 'HSA')} HSA)."
    )
    lines.append("")
    lines.append("## Resumen")
    lines.append("")
    lines.append(f"- Spread de localizadas (oficial): **{_spread_nonzero(c_ofi)}**")
    lines.append(f"- Spread de localizadas (interno): **{_spread_nonzero(c_int)}**")
    lines.append(f"- Slots que difieren oficial↔interno: **{len(delta)}** de {len(slots)}")
    lines.append(f"- Degradaciones en el cuadrante oficial: **{len(oficial_res.degradations)}**")
    lines.append("")

    # Delta
    lines.append("## Delta oficial ↔ interno")
    lines.append("")
    if delta:
        lines.append("| Fecha | Día | Servicio | Oficial | Interno |")
        lines.append("|---|---|---|---|---|")
        for d in delta:
            s = d["slot"]
            lines.append(
                f"| {s.fecha.isoformat()} | {_DIAS[s.fecha.weekday()]} | {s.servicio} "
                f"| {display_name(d['oficial']) if d['oficial'] else '—'} "
                f"| {display_name(d['interno']) if d['interno'] else '—'} |"
            )
    else:
        lines.append("_Sin diferencias: ambos cuadrantes coinciden._")
    lines.append("")

    # Degradación
    lines.append("## Degradación (cuadrante oficial)")
    lines.append("")
    if oficial_res.degradations:
        lines.append(
            "Slots donde la regla formal del domingo (alguien sin guardia el finde) "
            "no tenía candidatos suficientes y se relajó a la cohorte del finde:"
        )
        lines.append("")
        lines.append("| Fecha | Servicios | Estrictos | Tras relajar |")
        lines.append("|---|---|---|---|")
        for dg in sorted(oficial_res.degradations, key=lambda x: x["fecha"]):
            lines.append(
                f"| {dg['fecha'].isoformat()} | {', '.join(dg['servicios'])} "
                f"| {dg['candidatos_estrictos']} | {dg['candidatos_tras_relajar']} |"
            )
    else:
        lines.append("_Ninguna: el cuadrante oficial respeta las reglas formales._")
    lines.append("")

    # Carga + alivio por persona
    lines.append("## Carga de localizadas por persona")
    lines.append("")
    lines.append("`fds presencial` = nº de findes (sáb/dom) que la persona cubre de presencial.")
    lines.append("")
    lines.append("| Persona | Oficial | Interno | fds presencial |")
    lines.append("|---|---|---|---|")
    activos = sorted(
        {pid for pid, v in c_ofi.items() if v > 0} | {pid for pid, v in c_int.items() if v > 0},
        key=lambda pid: (-c_int.get(pid, 0), display_name(pid)),
    )
    for pid in activos:
        lines.append(
            f"| {display_name(pid)} | {c_ofi.get(pid, 0)} | {c_int.get(pid, 0)} "
            f"| {fds.get(pid, 0)} |"
        )
    lines.append("")
    return "\n".join(lines)
