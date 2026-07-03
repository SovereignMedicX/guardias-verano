"""CP-SAT model for the guardias-verano scheduling problem.

Build the model from parsed data; do NOT call solve here — solve.py does that.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ortools.sat.python import cp_model

from src.calendar_data import CalendarDay
from src.parse_excel import Person


@dataclass
class ScheduleModel:
    """Container for the CP-SAT model and all named variables."""

    model: cp_model.CpModel
    people: list[Person]
    days: list[CalendarDay]

    # x[p_idx, d_idx] = 1 iff person p works on day d
    x: dict[tuple[int, int], cp_model.IntVar]

    # Aggregate per-person metrics (IntVar for solver, indexed by person idx)
    total_guardias: list[cp_model.IntVar]
    total_fds: list[cp_model.IntVar]
    total_festivos: list[cp_model.IntVar]

    # Spread variables (max - min across people)
    spread_fds: cp_model.IntVar
    spread_festivos: cp_model.IntVar
    spread_total: cp_model.IntVar


def _person_id(p: Person) -> str:
    return f"{p.nombre} {p.apellido}".strip()


def _is_blocked(p: Person, d: date) -> bool:
    """Return True if person p cannot work on date d (hard constraint)."""
    if d < p.fecha_inicio:
        return True
    if any(r.start <= d <= r.end for r in p.vacaciones):
        return True
    if d in p.dias_comprometidos:
        return True
    return False


def build_model(
    people: list[Person],
    days: list[CalendarDay],
    overrides: dict | None = None,
) -> ScheduleModel:
    """Construct the CP-SAT model with all hard constraints and metrics.

    overrides: dict with optional keys 'pin' and 'forbid', each a list of
    {persona: str, fecha: date} dicts. Applied as additional hard constraints.
    """
    model = cp_model.CpModel()

    n_people = len(people)
    n_days = len(days)

    # --- Person name → index lookup for overrides ---
    name_to_idx: dict[str, int] = {_person_id(p).upper(): i for i, p in enumerate(people)}
    # Date → day index
    date_to_idx: dict[date, int] = {day.date: j for j, day in enumerate(days)}

    # ------------------------------------------------------------------ #
    # Decision variables x[p, d]                                          #
    # ------------------------------------------------------------------ #
    x: dict[tuple[int, int], cp_model.IntVar] = {}
    for i, p in enumerate(people):
        for j, day in enumerate(days):
            if _is_blocked(p, day.date):
                # Hard-block: literal 0, no variable needed — use constant
                x[i, j] = model.new_constant(0)
            else:
                x[i, j] = model.new_bool_var(f"x_{i}_{j}")

    # ------------------------------------------------------------------ #
    # Hard constraint 1: coverage — exactly 5 per day                    #
    # ------------------------------------------------------------------ #
    for j in range(n_days):
        model.add(sum(x[i, j] for i in range(n_people)) == 5)

    # ------------------------------------------------------------------ #
    # Hard constraint 2: no consecutive days (gap ≥ 1)                   #
    # ------------------------------------------------------------------ #
    for i in range(n_people):
        for j in range(n_days - 1):
            model.add(x[i, j] + x[i, j + 1] <= 1)

    # ------------------------------------------------------------------ #
    # Hard constraint 3: overrides (pins and forbids)                     #
    # ------------------------------------------------------------------ #
    if overrides:
        for pin in overrides.get("pin", []):
            persona_key = str(pin["persona"]).strip().upper()
            fecha = pin["fecha"] if isinstance(pin["fecha"], date) else date.fromisoformat(str(pin["fecha"]))
            i = name_to_idx.get(persona_key)
            j = date_to_idx.get(fecha)
            if i is not None and j is not None:
                model.add(x[i, j] == 1)

        for forbid in overrides.get("forbid", []):
            persona_key = str(forbid["persona"]).strip().upper()
            fecha = forbid["fecha"] if isinstance(forbid["fecha"], date) else date.fromisoformat(str(forbid["fecha"]))
            i = name_to_idx.get(persona_key)
            j = date_to_idx.get(fecha)
            if i is not None and j is not None:
                model.add(x[i, j] == 0)

    # ------------------------------------------------------------------ #
    # Aggregate metrics per person                                         #
    # ------------------------------------------------------------------ #
    # Upper bounds for variable domains
    max_guardias = n_days
    max_fds = sum(1 for d in days if d.is_weekend)
    max_festivos = sum(1 for d in days if d.is_holiday)

    weekend_indices = [j for j, d in enumerate(days) if d.is_weekend]
    holiday_indices = [j for j, d in enumerate(days) if d.is_holiday]

    total_guardias: list[cp_model.IntVar] = []
    total_fds: list[cp_model.IntVar] = []
    total_festivos: list[cp_model.IntVar] = []

    for i in range(n_people):
        tg = model.new_int_var(0, max_guardias, f"tg_{i}")
        model.add(tg == sum(x[i, j] for j in range(n_days)))
        total_guardias.append(tg)

        tf = model.new_int_var(0, max_fds, f"tf_{i}")
        model.add(tf == sum(x[i, j] for j in weekend_indices))
        total_fds.append(tf)

        th = model.new_int_var(0, max_festivos, f"th_{i}")
        model.add(th == sum(x[i, j] for j in holiday_indices))
        total_festivos.append(th)

    # ------------------------------------------------------------------ #
    # Spread variables (max - min)                                         #
    # ------------------------------------------------------------------ #
    max_fds_var = model.new_int_var(0, max_fds, "max_fds")
    min_fds_var = model.new_int_var(0, max_fds, "min_fds")
    model.add_max_equality(max_fds_var, total_fds)
    model.add_min_equality(min_fds_var, total_fds)
    spread_fds = model.new_int_var(0, max_fds, "spread_fds")
    model.add(spread_fds == max_fds_var - min_fds_var)

    max_festivos_var = model.new_int_var(0, max_festivos, "max_festivos")
    min_festivos_var = model.new_int_var(0, max_festivos, "min_festivos")
    model.add_max_equality(max_festivos_var, total_festivos)
    model.add_min_equality(min_festivos_var, total_festivos)
    spread_festivos = model.new_int_var(0, max_festivos, "spread_festivos")
    model.add(spread_festivos == max_festivos_var - min_festivos_var)

    max_total_var = model.new_int_var(0, max_guardias, "max_total")
    min_total_var = model.new_int_var(0, max_guardias, "min_total")
    model.add_max_equality(max_total_var, total_guardias)
    model.add_min_equality(min_total_var, total_guardias)
    spread_total = model.new_int_var(0, max_guardias, "spread_total")
    model.add(spread_total == max_total_var - min_total_var)

    return ScheduleModel(
        model=model,
        people=people,
        days=days,
        x=x,
        total_guardias=total_guardias,
        total_fds=total_fds,
        total_festivos=total_festivos,
        spread_fds=spread_fds,
        spread_festivos=spread_festivos,
        spread_total=spread_total,
    )
