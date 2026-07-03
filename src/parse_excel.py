"""Parse VACACIONES 2026 PARA GUARDIAS.xlsx into canonical Person structures."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

WINDOW_START = date(2026, 7, 1)
WINDOW_END = date(2026, 9, 30)

MONTHS_ES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}

_MONTH_PAT = "|".join(MONTHS_ES)
# "16 agosto al 15 septiembre"  /  "1 al 15 de agosto"  /  "16 al 30 septiembre"
_RANGE_RE = re.compile(
    rf"(\d{{1,2}})\s*(?:de\s*)?({_MONTH_PAT})?\s+(?:al|a)\s+(\d{{1,2}})\s*(?:de\s*)?({_MONTH_PAT})",
    re.IGNORECASE,
)
# "16 julio al 15 agosto" — start month explicit, end month separate
_RANGE2_RE = re.compile(
    rf"(\d{{1,2}})\s+({_MONTH_PAT})\s+al\s+(\d{{1,2}})\s+({_MONTH_PAT})",
    re.IGNORECASE,
)
# "20 de julio al 15 agosto"
_RANGE3_RE = re.compile(
    rf"(\d{{1,2}})\s+de\s+({_MONTH_PAT})\s+al\s+(\d{{1,2}})\s+(?:de\s*)?({_MONTH_PAT})",
    re.IGNORECASE,
)


@dataclass
class DateRange:
    start: date
    end: date

    def contains(self, d: date) -> bool:
        return self.start <= d <= self.end


@dataclass
class Person:
    nombre: str
    apellido: str
    tipo: str  # "adjunto" | "aspirante" | "nuevo"
    vacaciones: list[DateRange] = field(default_factory=list)
    dias_comprometidos: list[date] = field(default_factory=list)
    fecha_inicio: date = WINDOW_START
    factor_carga: float = 1.0  # 1.0 = cuota completa; 2/3 = cuota reducida


def _parse_date_range(text: str) -> DateRange | None:
    """Return a DateRange from a Spanish date-range string, or None if unrecognised."""
    if not isinstance(text, str):
        return None
    t = text.strip().lower()

    for pat in (_RANGE3_RE, _RANGE2_RE, _RANGE_RE):
        m = pat.search(t)
        if m:
            d1, m1, d2, m2 = m.group(1), m.group(2), m.group(3), m.group(4)
            # If start month missing, reuse end month (e.g. "1 al 15 de agosto")
            if m1 is None:
                m1 = m2
            month1 = MONTHS_ES[m1.lower()]
            month2 = MONTHS_ES[m2.lower()]
            start = date(2026, month1, int(d1))
            end = date(2026, month2, int(d2))
            return DateRange(start, end)
    return None


def _parse_committed_days(text: str) -> list[date]:
    """Extract individual no-guardia dates from a free-text cell."""
    if not isinstance(text, str):
        return []
    t = text.lower()

    days: list[date] = []

    # Pattern: "no guardia 11 y 12 julio"  /  "no guardias del 1 al 6 de septiembre"
    range_m = re.search(
        rf"(\d{{1,2}})\s*(?:al|a)\s*(\d{{1,2}})\s+(?:de\s*)?({_MONTH_PAT})", t, re.IGNORECASE
    )
    if range_m:
        d1, d2, mon = int(range_m.group(1)), int(range_m.group(2)), range_m.group(3).lower()
        month = MONTHS_ES[mon]
        for day in range(d1, d2 + 1):
            days.append(date(2026, month, day))
        return days

    # Pattern: "11 y 12 julio"
    multi_m = re.search(
        rf"(\d{{1,2}})(?:\s*[,y]\s*(\d{{1,2}}))+\s+(?:de\s*)?({_MONTH_PAT})", t, re.IGNORECASE
    )
    if multi_m:
        mon = re.search(rf"({_MONTH_PAT})", t, re.IGNORECASE)
        nums = re.findall(r"\d+", t.split("julio")[0] if "julio" in t else t.split(list(MONTHS_ES.keys())[6])[0])
        # fallback: extract all numbers + month
        all_nums = re.findall(r"\d+", t)
        month_m = re.search(rf"({_MONTH_PAT})", t, re.IGNORECASE)
        if month_m:
            month = MONTHS_ES[month_m.group(1).lower()]
            for n in all_nums:
                d = int(n)
                if 1 <= d <= 31:
                    days.append(date(2026, month, d))
        return days

    # "no guardia 1,2 y 5 octubre" — outside window, still parse but caller filters
    month_m = re.search(rf"({_MONTH_PAT})", t, re.IGNORECASE)
    if month_m:
        month = MONTHS_ES[month_m.group(1).lower()]
        for n in re.findall(r"\d+", t):
            d = int(n)
            if 1 <= d <= 31:
                try:
                    days.append(date(2026, month, d))
                except ValueError:
                    pass

    return days


def _normalize_label(val) -> str:
    if isinstance(val, str):
        return val.strip().upper()
    return ""


def parse_pool(path: str | Path) -> list[Person]:
    """Read the Excel and return a list of Person objects."""
    df = pd.read_excel(path, sheet_name="Hoja1", header=None)

    # Data starts at row index 3 (header row=2, 0-indexed)
    data = df.iloc[3:].reset_index(drop=True)
    # Columns: 3=NOMBRE, 4=APELLIDO, 5=VACACIONES1, 6=VACACIONES2, 7=DIAS COMPROMETIDOS

    persons: list[Person] = []

    for _, row in data.iterrows():
        raw_nombre = row.iloc[3]
        raw_apellido = row.iloc[4]
        raw_vac1 = row.iloc[5]
        raw_vac2 = row.iloc[6]
        raw_comp = row.iloc[7]

        nombre_str = _normalize_label(raw_nombre)
        apellido_str = _normalize_label(raw_apellido)

        # Skip if both nombre and apellido are empty
        if not nombre_str and not apellido_str:
            continue

        # Detect aspirante rows: apellido is A1..A10 (possibly with suffix)
        is_aspirante = bool(re.match(r"A\s*\d+", apellido_str))
        if is_aspirante:
            tipo = "aspirante"
            nombre = apellido_str  # e.g. "A1", "A9 JORGE", "A 10 LAURA"
            apellido = ""
            # Normalise label: strip spaces inside "A 10" → "A10"
            nombre = re.sub(r"A\s+(\d+)", r"A\1", nombre)
            # Keep suffix (JORGE, LAURA) for readability; strip trailing whitespace
            nombre = nombre.strip()
        else:
            tipo = "adjunto"
            nombre = nombre_str
            apellido = apellido_str

        # Vacation periods
        vacaciones: list[DateRange] = []

        vac1_str = str(raw_vac1).strip() if isinstance(raw_vac1, str) else ""
        vac2_str = str(raw_vac2).strip() if isinstance(raw_vac2, str) else ""

        # Special cases: not a date range — encode availability constraints
        fecha_inicio = WINDOW_START

        if "GUARDIAS SOLO EN JULIO" in vac1_str.upper():
            # Available only July; Aug+Sep = unavailable
            vacaciones.append(DateRange(date(2026, 8, 1), date(2026, 9, 30)))
        elif "A PARTIR DEL 1 DE JULIO" in vac1_str.upper():
            fecha_inicio = date(2026, 7, 1)  # already default, explicit
        elif "A PARTIR DEL 1 DE AGOSTO" in vac1_str.upper():
            fecha_inicio = date(2026, 8, 1)
            # July = unavailable
            vacaciones.append(DateRange(date(2026, 7, 1), date(2026, 7, 31)))
        else:
            dr1 = _parse_date_range(vac1_str)
            if dr1:
                vacaciones.append(dr1)
            dr2 = _parse_date_range(vac2_str)
            if dr2:
                vacaciones.append(dr2)

        # Committed days — filter to window only
        committed_raw = _parse_committed_days(str(raw_comp) if isinstance(raw_comp, str) else "")
        dias_comprometidos = [
            d for d in committed_raw
            if WINDOW_START <= d <= WINDOW_END
        ]

        persons.append(Person(
            nombre=nombre,
            apellido=apellido,
            tipo=tipo,
            vacaciones=vacaciones,
            dias_comprometidos=dias_comprometidos,
            fecha_inicio=fecha_inicio,
        ))

    return persons


def load_nuevos_integrantes(path: str | Path) -> list[Person]:
    """Load extra pool members from nuevos-integrantes.yaml (outside the Excel)."""
    import yaml  # local import — only needed when merging
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    persons: list[Person] = []
    for entry in data.get("integrantes", []):
        nombre = entry["nombre"].strip().upper()
        apellido = entry.get("apellido", "").strip().upper()
        factor = float(entry.get("factor_carga", 1.0))
        fecha_inicio_raw = entry.get("fecha_inicio", None)
        fecha_inicio = (
            date.fromisoformat(str(fecha_inicio_raw))
            if fecha_inicio_raw
            else WINDOW_START
        )
        vacaciones: list[DateRange] = []
        for vac in entry.get("vacaciones", []):
            vacaciones.append(DateRange(
                date.fromisoformat(str(vac["start"])),
                date.fromisoformat(str(vac["end"])),
            ))
        dias_comprometidos = [
            date.fromisoformat(str(d))
            for d in entry.get("dias_comprometidos", [])
            if WINDOW_START <= date.fromisoformat(str(d)) <= WINDOW_END
        ]
        persons.append(Person(
            nombre=nombre,
            apellido=apellido,
            tipo=entry.get("tipo", "nuevo"),
            vacaciones=vacaciones,
            dias_comprometidos=dias_comprometidos,
            fecha_inicio=fecha_inicio,
            factor_carga=factor,
        ))
    return persons


def parse_pool_extended(
    excel_path: str | Path,
    nuevos_path: str | Path | None = None,
) -> list[Person]:
    """Return merged pool: 42 from Excel + optional extras from nuevos-integrantes.yaml."""
    pool = parse_pool(excel_path)
    if nuevos_path is not None:
        pool.extend(load_nuevos_integrantes(nuevos_path))
    return pool


def apply_vacaciones_override(
    pool: list[Person],
    vacaciones_override: list[dict],
) -> list[Person]:
    """Reemplaza Person.vacaciones para personas listadas en vacaciones_override.

    Cada entrada debe tener 'persona' (str canónico "NOMBRE APELLIDO") y
    'vacaciones' (list[DateRange]). Sustituye por completo la lista existente;
    lista vacía → la persona pierde TODAS sus vacaciones.
    Si la persona no existe en el pool, lanza ValueError (fail-loud).
    Devuelve el mismo pool con Person mutado in-place.
    """
    if not vacaciones_override:
        return pool

    by_name = {f"{p.nombre} {p.apellido}".strip(): p for p in pool}
    for entry in vacaciones_override:
        nombre_canonico = entry["persona"]
        if nombre_canonico not in by_name:
            raise ValueError(
                f"vacaciones_override: persona '{nombre_canonico}' no está en el pool. "
                f"Verifica el nombre canónico (MAYÚSCULAS, sin dobles espacios)."
            )
        by_name[nombre_canonico].vacaciones = list(entry["vacaciones"])
    return pool


if __name__ == "__main__":
    import json
    persons = parse_pool("input/VACACIONES 2026 PARA GUARDIAS.xlsx")
    out = []
    for p in persons:
        out.append({
            "nombre": p.nombre,
            "apellido": p.apellido,
            "tipo": p.tipo,
            "fecha_inicio": p.fecha_inicio.isoformat(),
            "vacaciones": [{"start": v.start.isoformat(), "end": v.end.isoformat()} for v in p.vacaciones],
            "dias_comprometidos": [d.isoformat() for d in p.dias_comprometidos],
        })
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"\nTotal personas: {len(persons)}")
