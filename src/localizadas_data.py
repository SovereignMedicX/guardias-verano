"""Slots de guardia localizada de fin de semana (HSA / DIVAS).

Feature paralelo y aislado del cuadrante presencial (ver plan
~/.claude/plans/tenemos-que-a-adir-un-refactored-rain.md).

Reglas de servicio (input/reglas-localizadas.txt, confirmadas con el usuario):
  - DIVAS: en TODOS los días de fin de semana de la ventana (cada V/S/D).
  - HSA:   solo en los 7 findes "conflictivos" listados (20 días-servicio).
  - 16-ago (domingo del finde del festivo) es DIVAS-only.

Los slots se generan desde el calendario: no se hardcodea el conjunto de
findes, solo el conjunto de días con HSA.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from src.calendar_data import CalendarDay

DIVAS = "DIVAS"
HSA = "HSA"

# Días con HSA = los 14 paréntesis "HSA Y DIVAS" del fichero de reglas,
# expandidos a los 20 días-servicio (cada finde listado, V/S/D salvo 16-ago).
LISTED_HSA_DAYS: frozenset[date] = frozenset({
    # Julio
    date(2026, 7, 3), date(2026, 7, 4), date(2026, 7, 5),
    date(2026, 7, 10), date(2026, 7, 11), date(2026, 7, 12),
    # Julio 31 → Agosto 2
    date(2026, 7, 31), date(2026, 8, 1), date(2026, 8, 2),
    date(2026, 8, 7), date(2026, 8, 8), date(2026, 8, 9),
    # Finde del festivo: solo V14 y S15 llevan HSA (D16 es DIVAS-only)
    date(2026, 8, 14), date(2026, 8, 15),
    # Septiembre
    date(2026, 9, 4), date(2026, 9, 5), date(2026, 9, 6),
    date(2026, 9, 11), date(2026, 9, 12), date(2026, 9, 13),
})


@dataclass(frozen=True)
class Slot:
    """Una localizada concreta: una fecha y un servicio."""

    fecha: date
    servicio: str  # DIVAS | HSA


def is_localizada_weekend_day(d: date) -> bool:
    """True si d es viernes, sábado o domingo (los días con localizada de finde)."""
    return d.weekday() in (4, 5, 6)  # 4=V, 5=S, 6=D


def build_slots(days: list[CalendarDay]) -> list[Slot]:
    """Genera los slots de localizada de fin de semana para la ventana.

    Por cada día de finde (V/S/D) → un slot DIVAS; si además el día está en
    LISTED_HSA_DAYS → un slot HSA. Días entre semana no generan slots.
    """
    slots: list[Slot] = []
    for day in days:
        if not is_localizada_weekend_day(day.date):
            continue
        slots.append(Slot(day.date, DIVAS))
        if day.date in LISTED_HSA_DAYS:
            slots.append(Slot(day.date, HSA))
    return slots


@dataclass(frozen=True)
class Weekend:
    """Un fin de semana V/S/D. Cualquier día puede ser None en semanas de borde."""

    vie: date | None
    sab: date | None
    dom: date | None

    @property
    def dias(self) -> list[date]:
        return [d for d in (self.vie, self.sab, self.dom) if d is not None]


def build_weekends(days: list[CalendarDay]) -> list[Weekend]:
    """Agrupa los días en findes V/S/D, anclando en cada viernes de la ventana.

    Para la ventana 1-jul–30-sep 2026 todos los findes son completos (el viernes
    de cada uno cae dentro de ventana). Días fuera de ventana → None.
    """
    in_window = {d.date for d in days}
    fridays = sorted(d.date for d in days if d.date.weekday() == 4)
    weekends: list[Weekend] = []
    for fri in fridays:
        sab = fri + timedelta(days=1)
        dom = fri + timedelta(days=2)
        weekends.append(Weekend(
            vie=fri if fri in in_window else None,
            sab=sab if sab in in_window else None,
            dom=dom if dom in in_window else None,
        ))
    return weekends
