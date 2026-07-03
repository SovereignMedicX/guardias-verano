"""Modelo CP-SAT para las guardias localizadas de fin de semana (HSA / DIVAS).

Post-procesador del cuadrante presencial: lee la asignación presencial como
entrada fija (PresencialSchedule) y resuelve las localizadas encima. Dos modos:

  - interno: las localizadas del finde se reparten entre la cohorte presencial
    de ese finde (vie∪sáb∪dom); única regla dura extra = no presencial+localizada
    el mismo día.
  - oficial: reglas formales — viernes←presencial sábado, sábado←presencial
    domingo, domingo←sin guardia ese finde, + no-saliente. (Paso 4.)

Restricciones universales (ambos modos): cobertura (1/slot), disponibilidad
(vacaciones/incorporación/días comprometidos), no presencial+localizada el mismo
día, ≤1 servicio por persona y día. Objetivos: paso 5.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from ortools.sat.python import cp_model

from src.localizadas_data import Slot, Weekend
from src.model_v2 import _is_blocked, _person_id
from src.parse_excel import Person
from src.presencial_input import (
    PresencialSchedule,
    cohorts_for_weekend,
    fds_presencial_counts,
)

MODO_OFICIAL = "oficial"
MODO_INTERNO = "interno"


class LocalizadaInfeasible(RuntimeError):
    """El modelo de localizadas no tiene solución factible bajo las reglas dadas."""


# --------------------------------------------------------------------------- #
# Elegibilidad                                                                #
# --------------------------------------------------------------------------- #
def _date_to_weekend(weekends: list[Weekend]) -> dict[date, Weekend]:
    m: dict[date, Weekend] = {}
    for w in weekends:
        for d in w.dias:
            m[d] = w
    return m


def base_eligible(person: Person, slot: Slot, sched: PresencialSchedule) -> bool:
    """Reglas universales: disponible y no de presencial el mismo día."""
    if _is_blocked(person, slot.fecha):
        return False
    if sched.on_presencial(_person_id(person), slot.fecha):
        return False
    return True


def mode_eligible(
    person: Person,
    slot: Slot,
    sched: PresencialSchedule,
    cohorts: dict[str, set[str]],
    modo: str,
) -> bool:
    """Elegibilidad combinando reglas universales + cohorte según el modo."""
    if not base_eligible(person, slot, sched):
        return False
    pid = _person_id(person)
    if modo == MODO_INTERNO:
        return pid in cohorts["finde"]
    if modo == MODO_OFICIAL:
        wd = slot.fecha.weekday()
        if wd == 4 and pid not in cohorts["sab"]:        # viernes ← presencial sábado
            return False
        if wd == 5 and pid not in cohorts["dom"]:        # sábado ← presencial domingo
            return False
        if wd == 6 and pid in cohorts["finde"]:          # domingo ← sin guardia el finde
            return False
        # No-saliente: no localizada el día siguiente a un presencial.
        if sched.on_presencial(pid, slot.fecha - timedelta(days=1)):
            return False
        return True
    raise ValueError(f"modo desconocido: {modo!r}")


def compute_eligibility(
    slots: list[Slot],
    pool: list[Person],
    sched: PresencialSchedule,
    weekends: list[Weekend],
    modo: str,
) -> dict[tuple[int, Slot], bool]:
    """Mapa (índice de persona, slot) → bool elegible."""
    d2w = _date_to_weekend(weekends)
    cohort_cache = {w: cohorts_for_weekend(sched, w) for w in weekends}
    elig: dict[tuple[int, Slot], bool] = {}
    for i, p in enumerate(pool):
        for slot in slots:
            w = d2w.get(slot.fecha)
            elig[(i, slot)] = (
                w is not None and mode_eligible(p, slot, sched, cohort_cache[w], modo)
            )
    return elig


# --------------------------------------------------------------------------- #
# Modelo                                                                      #
# --------------------------------------------------------------------------- #
@dataclass
class LocalizadaModel:
    model: cp_model.CpModel
    y: dict[tuple[int, Slot], object]
    slots: list[Slot]
    pool: list[Person]
    eligible: dict[tuple[int, Slot], bool]


def build_localizada_model(
    slots: list[Slot],
    pool: list[Person],
    eligible: dict[tuple[int, Slot], bool],
) -> LocalizadaModel:
    model = cp_model.CpModel()
    n = len(pool)
    y: dict[tuple[int, Slot], object] = {}
    for i in range(n):
        for slot in slots:
            if eligible.get((i, slot), False):
                key = f"y_{i}_{slot.fecha.isoformat()}_{slot.servicio}"
                y[i, slot] = model.new_bool_var(key)
            else:
                y[i, slot] = model.new_constant(0)

    # Cobertura: exactamente 1 persona por slot.
    for slot in slots:
        model.add(sum(y[i, slot] for i in range(n)) == 1)

    # ≤1 servicio por persona y día (días listados tienen DIVAS y HSA).
    by_date: dict[date, list[Slot]] = defaultdict(list)
    for slot in slots:
        by_date[slot.fecha].append(slot)
    for i in range(n):
        for _, dslots in by_date.items():
            if len(dslots) > 1:
                model.add(sum(y[i, s] for s in dslots) <= 1)

    return LocalizadaModel(model=model, y=y, slots=slots, pool=pool, eligible=eligible)


def _oficial_eligibility_with_degradation(
    slots: list[Slot],
    pool: list[Person],
    sched: PresencialSchedule,
    weekends: list[Weekend],
) -> tuple[dict[tuple[int, Slot], bool], list[dict]]:
    """Elegibilidad oficial con degradación por fecha.

    La factibilidad descompone por fecha (todos los slots de un día comparten
    elegibilidad; las cohortes vie/sáb/dom son disjuntas). Si una fecha no tiene
    candidatos oficiales suficientes para cubrir sus slots, se relaja a la
    elegibilidad de cohorte del finde (como interno) y se registra. Si ni con la
    cohorte alcanza, se lanza LocalizadaInfeasible.
    """
    elig = compute_eligibility(slots, pool, sched, weekends, MODO_OFICIAL)
    d2w = _date_to_weekend(weekends)
    cohort_cache = {w: cohorts_for_weekend(sched, w) for w in weekends}

    by_date: dict[date, list[Slot]] = defaultdict(list)
    for s in slots:
        by_date[s.fecha].append(s)

    log: list[dict] = []
    n = len(pool)
    for d, dslots in by_date.items():
        ref = dslots[0]  # misma elegibilidad para todos los slots del día
        n_elig = sum(1 for i in range(n) if elig[(i, ref)])
        if n_elig >= len(dslots):
            continue
        # Degradar este día a elegibilidad de cohorte del finde.
        cohorts = cohort_cache[d2w[d]]
        for i, p in enumerate(pool):
            relaxed = base_eligible(p, ref, sched) and _person_id(p) in cohorts["finde"]
            for s in dslots:
                elig[(i, s)] = relaxed
        new_n = sum(1 for i in range(n) if elig[(i, ref)])
        log.append({
            "fecha": d,
            "servicios": [s.servicio for s in dslots],
            "motivo": "sin candidatos oficiales suficientes (regla 'sin guardia el finde')",
            "candidatos_estrictos": n_elig,
            "candidatos_tras_relajar": new_n,
        })
        if new_n < len(dslots):
            raise LocalizadaInfeasible(
                f"fecha {d.isoformat()}: ni con la cohorte del finde hay candidatos "
                f"suficientes ({new_n} < {len(dslots)})"
            )
    return elig, log


@dataclass
class LocalizadaResult:
    assignment: dict[Slot, str]  # slot → person_id
    status: str
    degradations: list = field(default_factory=list)


def _extract(solver: cp_model.CpSolver, lmodel: LocalizadaModel) -> dict[Slot, str]:
    out: dict[Slot, str] = {}
    for slot in lmodel.slots:
        for i, p in enumerate(lmodel.pool):
            if solver.value(lmodel.y[i, slot]) == 1:
                out[slot] = _person_id(p)
                break
    return out


def solve_localizada(
    slots: list[Slot],
    pool: list[Person],
    sched: PresencialSchedule,
    weekends: list[Weekend],
    modo: str,
    *,
    anchor: dict[Slot, str] | None = None,
    time_limit: float = 10.0,
    seed: int = 42,
) -> LocalizadaResult:
    """Resuelve las localizadas con objetivos lexicográficos.

    Pasos (freeze-and-descend, como solve_v2):
      1. spread_loc = max−min del nº de localizadas por persona (sobre el conjunto
         de personas elegibles para ≥1 slot).
      2. alivio = Σ fds_presencial[i]·L[i] — la carga cae en quien hizo menos
         findes de presencial (regla 5).
      3. (si hay anchor) distancia al anchor = nº de slots que no coinciden —
         hace que el interno sea el oficial "levemente modificado".

    En modo oficial aplica la degradación por fecha antes de modelar.
    """
    if modo == MODO_OFICIAL:
        eligible, degradations = _oficial_eligibility_with_degradation(
            slots, pool, sched, weekends
        )
    else:
        eligible = compute_eligibility(slots, pool, sched, weekends, modo)
        degradations = []

    lmodel = build_localizada_model(slots, pool, eligible)
    model = lmodel.model
    n = len(pool)
    n_slots = len(slots)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.random_seed = seed

    def _solve_or_raise() -> int:
        st = solver.solve(model)
        if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            raise LocalizadaInfeasible(
                f"modo={modo}: sin solución factible (status={solver.status_name(st)})"
            )
        return st

    # Carga por persona (L[i]) y conjunto participante (elegibles para ≥1 slot).
    participating = [i for i in range(n) if any(eligible.get((i, s), False) for s in slots)]
    load: dict[int, object] = {}
    for i in participating:
        li = model.new_int_var(0, n_slots, f"L_{i}")
        model.add(li == sum(lmodel.y[i, s] for s in slots))
        load[i] = li

    status: int | None = None

    if participating:
        # Pass 1: minimizar spread.
        lmax = model.new_int_var(0, n_slots, "Lmax")
        lmin = model.new_int_var(0, n_slots, "Lmin")
        model.add_max_equality(lmax, [load[i] for i in participating])
        model.add_min_equality(lmin, [load[i] for i in participating])
        spread = model.new_int_var(0, n_slots, "spread_loc")
        model.add(spread == lmax - lmin)
        model.minimize(spread)
        status = _solve_or_raise()
        model.add(spread <= int(solver.value(spread)))

        # Pass 2: minimizar alivio.
        fds = fds_presencial_counts(sched, pool)
        alivio = sum(int(fds.get(_person_id(pool[i]), 0)) * load[i] for i in participating)
        model.minimize(alivio)
        status = _solve_or_raise()
        model.add(alivio <= int(round(solver.objective_value)))
    else:
        status = _solve_or_raise()

    # Pass 3: minimizar distancia al anchor (interno "levemente modificado").
    if anchor is not None:
        pid_to_idx = {_person_id(p): i for i, p in enumerate(pool)}
        match_terms = []
        for s in slots:
            ia = pid_to_idx.get(anchor.get(s))
            if ia is not None and eligible.get((ia, s), False):
                match_terms.append(lmodel.y[ia, s])
        if match_terms:
            model.minimize(n_slots - sum(match_terms))
            status = _solve_or_raise()

    return LocalizadaResult(
        assignment=_extract(solver, lmodel),
        status=solver.status_name(status),
        degradations=degradations,
    )
