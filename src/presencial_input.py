"""Lectura del cuadrante presencial (entrada fija para las localizadas).

Lee el CSV por-persona generado por el solver presencial
(`output-v2/cuadrante-final-por-persona-*.csv`) y lo convierte en una estructura
consultable. Las etiquetas de fila del CSV son *display names* (nombres completos
tal cual; A1-A7 como "A1 MIKI VARGAS"); aquí se invierten al id canónico del pool
vía `display_name(_person_id(p))`, evitando parsing frágil de strings.

Módulo de solo-lectura: no modifica nada del cuadrante presencial.
"""

from __future__ import annotations

import csv as _csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from src.display import display_name
from src.localizadas_data import Weekend
from src.model_v2 import _person_id
from src.parse_excel import Person


@dataclass
class PresencialSchedule:
    """Asignación presencial fija, indexada por persona y por día."""

    dates: list[date]
    by_person: dict[str, set[date]]
    by_day: dict[date, set[str]]

    def people_on(self, d: date) -> set[str]:
        """Ids de las personas de presencial el día d."""
        return set(self.by_day.get(d, set()))

    def on_presencial(self, person_id: str, d: date) -> bool:
        return d in self.by_person.get(person_id, set())


def _build_inverse(pool: list[Person], display_path: str | Path | None = None) -> dict[str, str]:
    """display label → id canónico del pool."""
    inverse: dict[str, str] = {}
    for p in pool:
        pid = _person_id(p)
        inverse[display_name(pid, display_path)] = pid
    return inverse


def load_presencial(
    csv_path: str | Path,
    pool: list[Person],
    display_path: str | Path | None = None,
) -> PresencialSchedule:
    """Carga el CSV presencial. Falla con ValueError si una fila no mapea al pool."""
    inverse = _build_inverse(pool, display_path)

    by_person: dict[str, set[date]] = {}
    by_day: dict[date, set[str]] = {}

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = _csv.reader(f)
        header = next(reader)
        dates = [date.fromisoformat(col) for col in header[1:]]
        for d in dates:
            by_day[d] = set()

        for row in reader:
            if not row or not row[0].strip():
                continue
            label = row[0]
            pid = inverse.get(label)
            if pid is None:
                raise ValueError(
                    f"presencial CSV: etiqueta '{label}' no está en el pool "
                    f"({len(pool)} personas). ¿Cambió display_names.yaml o el pool?"
                )
            on: set[date] = set()
            for d, cell in zip(dates, row[1:]):
                if cell.strip() == "1":
                    on.add(d)
                    by_day[d].add(pid)
            by_person[pid] = on

    return PresencialSchedule(dates=dates, by_person=by_person, by_day=by_day)


def cohorts_for_weekend(sched: PresencialSchedule, weekend: Weekend) -> dict[str, set[str]]:
    """Cohortes de presencial del finde: por día (vie/sab/dom) y la unión (finde)."""
    vie = sched.people_on(weekend.vie) if weekend.vie else set()
    sab = sched.people_on(weekend.sab) if weekend.sab else set()
    dom = sched.people_on(weekend.dom) if weekend.dom else set()
    return {"vie": vie, "sab": sab, "dom": dom, "finde": vie | sab | dom}


def fds_presencial_counts(sched: PresencialSchedule, pool: list[Person]) -> dict[str, int]:
    """Nº de días de presencial en sábado+domingo por persona (peso del alivio)."""
    counts: dict[str, int] = {}
    for p in pool:
        pid = _person_id(p)
        dates = sched.by_person.get(pid, set())
        counts[pid] = sum(1 for d in dates if d.weekday() in (5, 6))
    return counts
