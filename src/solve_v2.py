"""CLI orchestrator v2: parse → build model v2 → solve (4-pass lexicographic) → report.

The first 3 passes are identical to v1 (equity: spread_fds → spread_festivos →
spread_total). The 4th pass minimises the soft welfare objective (B1 + B2) without
degrading the equity achieved in passes 1-3.

Output goes to output-v2/. v1 (output/) is never touched.

Usage:
    python -m src.solve_v2
    python -m src.solve_v2 --input "input/VACACIONES 2026 PARA GUARDIAS.xlsx" \\
                           --config config.yaml --overrides overrides.yaml \\
                           --output output-v2/
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml
from ortools.sat.python import cp_model

from src.calendar_data import build_calendar
from src.export import export_all, _availability
from src.model_v2 import ScheduleModel, build_model, build_weekend_map, _person_id, _is_blocked
from src.overrides import load_overrides
from src.parse_excel import Person, apply_vacaciones_override, parse_pool_extended
from src.parse_preferencias import PersonPrefs, load_preferencias
# Reuse pure functions from v1 that don't depend on model internals
from src.solve import extract_schedule, print_schedule, print_equity_report


def _load_config(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _make_solver(time_limit_s: int = 300, random_seed: int = 42) -> cp_model.CpSolver:
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.random_seed = random_seed
    return solver


def solve_lexicographic_v2(
    sched: ScheduleModel,
    time_limit_s: int = 300,
    random_seed: int = 42,
    pesos_soft: dict | None = None,
    m1_config: dict | None = None,
    densidad_config: dict | None = None,
    gap_config: dict | None = None,
    intra_config: dict | None = None,
) -> tuple[cp_model.CpSolver, int]:
    """Seven-pass lexicographic optimisation.

    Pass 1: minimise spread_fds.
    Pass 2: fix spread_fds ≤ best1, minimise spread_festivos.
    Pass 2.5 (optional, M1): fix spread_absoluto ≤ max_spread for people with disp > min_disp.
             Controlled by m1_config = {"enabled": bool, "max_spread": int, "min_disp": int}.
             If infeasible, retries without M1 + emits warning.
    Pass 3: fix spread_festivos ≤ best2, minimise spread_total.
    Pass 4: fix spread_total ≤ best3, minimise soft welfare (B1/B2).
            Skipped if no soft variables were built (all flags off).
    Pass 4.5 (optional): fix pass-4 result, minimise max 7-day density across all people.
            Controlled by densidad_config = {"enabled": bool}.
            If the minimised density equals what was already achieved, adds no constraint.
            If infeasible, skips with warning (reversible).
    Pass 5: fix pass-4/4.5 result, minimise obj5 (weighted soft pref violations).
            Skipped if obj5 is None (no prefs_config).
    Pass 6: fix obj5 ≤ best5, minimise spread_insat (equity of satisfaction).
            Skipped if spread_insat is None (< 2 people with soft prefs).
    Pass 6.5 (optional): fix pass-5/6 result, minimise intra-monthly spread excess per person.
            excess[i] = max(0, spread_monthly[i] - 2). Only people with ≥2 months having ≥15
            available days contribute. Controlled by intra_config = {"enabled": bool}.
            If infeasible, skips with warning (reversible).
    Pass 6.75 (optional): fix pass-5/6/6.5 result, minimise count of available people with
            0 guards in a user-defined period. Built in build_model() via period_coverage_config.
            Runs after preferences are fixed so 98%+ satisfaction cannot be degraded.
            If infeasible, skips with warning (reversible).
    Pass 7 (optional): fix pass-5/6/6.5 result, minimise sliding-window gap violations.
            Controlled by gap_config = {"enabled": bool, "ventana_dias": int (default 21)}.
            Counts windows of W calendar days where a person is available but has no shift.
            Minimises the total count. Placed AFTER preferences so even soft prefs have
            priority over gap optimisation (obj5 and spread_insat are hard caps before gap).
            If infeasible, skips with warning (reversible).

    Returns (solver, status) from the final pass executed.
    """
    model = sched.model

    # Pass 1: spread of weekend guardias
    print("  [Pass 1/4] Minimizando spread de fines de semana...", flush=True)
    model.minimize(sched.spread_fds)
    solver = _make_solver(time_limit_s, random_seed)
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"  ERROR: no se encontró solución factible (status={solver.status_name(status)})")
        return solver, status

    best_fds = int(solver.objective_value)
    print(f"  → spread FdS = {best_fds}  (tiempo: {solver.wall_time:.1f}s)", flush=True)

    # Pass 2: fix spread_fds, minimise spread_festivos
    print("  [Pass 2/4] Minimizando spread de festivos...", flush=True)
    model.add(sched.spread_fds <= best_fds)
    model.minimize(sched.spread_festivos)
    solver = _make_solver(time_limit_s, random_seed)
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"  ERROR: no se encontró solución en pass 2 (status={solver.status_name(status)})")
        return solver, status

    best_festivos = int(solver.objective_value)
    print(f"  → spread festivos = {best_festivos}  (tiempo: {solver.wall_time:.1f}s)", flush=True)

    # Pass 2.5 (M1): optional hard spread constraint on total guardias (nivel 2.5).
    # Pre-checks feasibility on a deepcopy before committing to main model.
    import copy as _copy
    m1_active = m1_config is not None and m1_config.get("enabled", False)
    if m1_active:
        max_spread_m1 = m1_config.get("max_spread", 2)
        min_disp_m1 = m1_config.get("min_disp", 50)
        eligible_idxs = [
            i for i, p in enumerate(sched.people)
            if _availability(p, sched.days) > min_disp_m1
            and p.factor_carga >= 1.0
            and i not in sched.total_target_indices
        ]
        if len(eligible_idxs) >= 2:
            probe = _copy.deepcopy(model)
            probe.add(probe.get_int_var_from_proto_index(sched.spread_festivos.index) <= best_festivos)
            p_vars = [probe.get_int_var_from_proto_index(sched.total_guardias[i].index) for i in eligible_idxs]
            p_max = probe.new_int_var(0, len(sched.days), "pm1_max")
            p_min = probe.new_int_var(0, len(sched.days), "pm1_min")
            probe.add_max_equality(p_max, p_vars)
            probe.add_min_equality(p_min, p_vars)
            p_spread = probe.new_int_var(0, len(sched.days), "pm1_spread")
            probe.add(p_spread == p_max - p_min)
            probe.add(p_spread <= max_spread_m1)
            probe_solver = _make_solver(30, random_seed)  # quick probe, 30s limit
            probe_status = probe_solver.solve(probe)
            if probe_status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                m1_vars = [sched.total_guardias[i] for i in eligible_idxs]
                m1_max = model.new_int_var(0, len(sched.days), "m1_max")
                m1_min = model.new_int_var(0, len(sched.days), "m1_min")
                model.add_max_equality(m1_max, m1_vars)
                model.add_min_equality(m1_min, m1_vars)
                m1_spread_var = model.new_int_var(0, len(sched.days), "m1_spread")
                model.add(m1_spread_var == m1_max - m1_min)
                model.add(m1_spread_var <= max_spread_m1)
                print(
                    f"  [M1] spread_absoluto ≤{max_spread_m1} aplicado "
                    f"({len(eligible_idxs)} personas con disp>{min_disp_m1}d)",
                    flush=True,
                )
            else:
                print(
                    f"  [M1] ADVERTENCIA: spread_absoluto ≤{max_spread_m1} no factible "
                    f"— M1 ignorado (reintentando sin restricción)",
                    flush=True,
                )

    # Pass 3: fix spread_fds + spread_festivos, minimise spread_total
    print("  [Pass 3/4] Minimizando spread de total de guardias...", flush=True)
    model.add(sched.spread_festivos <= best_festivos)
    model.minimize(sched.spread_total)
    solver = _make_solver(time_limit_s, random_seed)
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"  ERROR: no se encontró solución en pass 3 (status={solver.status_name(status)})")
        return solver, status

    best_total = int(solver.objective_value)
    print(f"  → spread total   = {best_total}  (tiempo: {solver.wall_time:.1f}s)", flush=True)

    # Pass 3.5: minimise spread_sabados — only if flag equilibrar_sabados is on
    has_sabados = sched.spread_sabados is not None
    if has_sabados:
        model.add(sched.spread_total <= best_total)
        model.minimize(sched.spread_sabados)
        solver = _make_solver(time_limit_s, random_seed)
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            print("  WARN: spread_sabados infeasible, saltando paso 3.5")
        else:
            best_sab = int(solver.objective_value)
            print(f"  → spread sábados = {best_sab}  (tiempo: {solver.wall_time:.1f}s)", flush=True)
            model.add(sched.spread_sabados <= best_sab)

    # Pass 3.6: minimise spread_domingos — only if flag equilibrar_domingos is on
    has_domingos = sched.spread_domingos is not None
    if has_domingos:
        if not has_sabados:
            model.add(sched.spread_total <= best_total)
        model.minimize(sched.spread_domingos)
        solver = _make_solver(time_limit_s, random_seed)
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            print("  WARN: spread_domingos infeasible, saltando paso 3.6")
        else:
            best_dom = int(solver.objective_value)
            print(f"  → spread domingos = {best_dom}  (tiempo: {solver.wall_time:.1f}s)", flush=True)
            model.add(sched.spread_domingos <= best_dom)

    # Pass 3.7: minimise spread_viernes — only if flag equilibrar_viernes is on
    has_viernes = sched.spread_viernes is not None
    if has_viernes:
        if not has_sabados and not has_domingos:
            model.add(sched.spread_total <= best_total)
        model.minimize(sched.spread_viernes)
        solver = _make_solver(time_limit_s, random_seed)
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            print("  WARN: spread_viernes infeasible, saltando paso 3.7")
        else:
            best_vie = int(solver.objective_value)
            print(f"  → spread viernes = {best_vie}  (tiempo: {solver.wall_time:.1f}s)", flush=True)
            model.add(sched.spread_viernes <= best_vie)

    # Pass 4: soft welfare (B1/B2) — only if variables were built
    has_welfare = sched.n_findes_tocados is not None or sched.pen_findes_consecutivos is not None
    has_prefs = sched.obj5 is not None
    _gap_enabled = gap_config is not None and gap_config.get("enabled", False)
    _has_early = sched.early_period_uncovered is not None
    _intra_enabled = (
        intra_config is not None
        and intra_config.get("enabled", True)
        and bool(sched.excess_vars)
    )

    n_total_passes = (
        3
        + (1 if has_sabados else 0)
        + (1 if has_domingos else 0)
        + (1 if has_viernes else 0)
        + (1 if has_welfare else 0)
        + (1 if _gap_enabled else 0)
        + (1 if has_prefs else 0)
        + (1 if has_prefs and sched.spread_insat is not None else 0)
        + (1 if _intra_enabled else 0)
        + (1 if _has_early else 0)
    )
    pass_num = 3 + (1 if has_sabados else 0) + (1 if has_domingos else 0) + (1 if has_viernes else 0)

    if has_welfare:
        pass_num += 1
        print(f"  [Pass {pass_num}/{n_total_passes}] Optimizando bienestar de fin de semana...", flush=True)
        model.add(sched.spread_total <= best_total)

        pesos_soft = pesos_soft or {}
        w_concentrar = pesos_soft.get("concentrar_findes", 3)
        w_consec = pesos_soft.get("evitar_findes_consecutivos", 1)

        terms = []
        if sched.n_findes_tocados is not None:
            terms.append(w_concentrar * sched.n_findes_tocados)
        if sched.pen_findes_consecutivos is not None:
            terms.append(w_consec * sched.pen_findes_consecutivos)

        model.minimize(sum(terms))
        solver = _make_solver(time_limit_s, random_seed)
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            print(f"  ERROR: sin solución en pass {pass_num}")
            return solver, status

        best_welfare = solver.objective_value
        print(f"  → objetivo bienestar = {best_welfare:.0f}", flush=True)
        model.add(sum(terms) <= int(best_welfare))

    # Pass 4.5: minimise max 7-day density — only if densidad_config enabled
    _dens_enabled = densidad_config is not None and densidad_config.get("enabled", False)
    if _dens_enabled:
        # Ensure spread_total is fixed before this pass regardless of whether Pass 4 ran.
        if not has_welfare:
            model.add(sched.spread_total <= best_total)
        n_days_d = len(sched.days)
        n_people_d = len(sched.people)
        window_d = 7
        # Add density variables directly to the live model (already has all prior constraints).
        # We compute the minimised value via a solve, then fix it as a hard cap.
        dens_max_var = model.new_int_var(0, window_d, "dens_max")
        for pi in range(n_people_d):
            for start in range(n_days_d - window_d + 1):
                end = start + window_d
                win_sum = model.new_int_var(0, window_d, f"d_w_{pi}_{start}")
                model.add(win_sum == sum(sched.x[pi, j] for j in range(start, end)))
                model.add(dens_max_var >= win_sum)
        model.minimize(dens_max_var)
        solver_d = _make_solver(min(60, time_limit_s), random_seed)
        status_d = solver_d.solve(model)
        if status_d in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            best_dens = int(solver_d.objective_value)
            pass_num += 1
            print(
                f"  [Pass {pass_num}] Densidad máxima 7d minimizada → {best_dens} guardias/semana",
                flush=True,
            )
            model.add(dens_max_var <= best_dens)
            solver = solver_d
            status = status_d
        else:
            print(
                "  WARN: Pass 4.5 densidad sin solución — saltando (cuadrante no afectado)",
                flush=True,
            )

    # Pass 5: minimise obj5 (weighted soft preference violations)
    if has_prefs:
        pass_num += 1
        print(f"  [Pass {pass_num}/{n_total_passes}] Optimizando preferencias individuales (nivel 5)...", flush=True)
        if not has_welfare and not _dens_enabled:
            model.add(sched.spread_total <= best_total)
        model.minimize(sched.obj5)
        solver = _make_solver(time_limit_s, random_seed)
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            print(f"  ERROR: sin solución en pass {pass_num}")
            return solver, status
        best_obj5 = int(solver.objective_value)
        print(f"  → obj5 (violaciones ponderadas) = {best_obj5}", flush=True)
        model.add(sched.obj5 <= best_obj5)  # fix before gap runs

        # Pass 6: fix obj5, minimise spread_insat (equity of satisfaction)
        if sched.spread_insat is not None:
            pass_num += 1
            print(f"  [Pass {pass_num}/{n_total_passes}] Equidad de satisfacción (nivel 6)...", flush=True)
            model.minimize(sched.spread_insat)
            solver_6 = _make_solver(time_limit_s, random_seed)
            status_6 = solver_6.solve(model)
            if status_6 in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                best_insat = int(solver_6.objective_value)
                model.add(sched.spread_insat <= best_insat)  # fix before gap runs
                solver = solver_6
                status = status_6
                print(f"  → spread_insat = {solver_6.objective_value:.0f}", flush=True)
            else:
                print(
                    "  WARN: spread_insat sin solución en tiempo límite — usando solución de pass 5",
                    flush=True,
                )

    # Pass 6.5 (intra-mensual): minimise intra-monthly excess across people — AFTER prefs.
    # excess[i] = max(0, monthly_spread[i] - 2). Controlled by intra_config.
    if _intra_enabled:
        pass_num += 1
        print(
            f"  [Pass {pass_num}/{n_total_passes}] Equidad intra-mensual por persona...",
            flush=True,
        )
        if not has_prefs and not has_welfare and not _dens_enabled and not (has_sabados or has_domingos or has_viernes):
            model.add(sched.spread_total <= best_total)
        obj_intra = sum(sched.excess_vars)
        model.minimize(obj_intra)
        solver_intra = _make_solver(min(90, time_limit_s), random_seed)
        status_intra = solver_intra.solve(model)
        if status_intra in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            intra_value = int(solver_intra.objective_value)
            model.add(obj_intra <= intra_value)
            solver = solver_intra
            status = status_intra
            print(f"  → exceso intra-mensual total = {intra_value}", flush=True)
        else:
            print(
                "  WARN: Pass 6.5 intra-mensual sin solución — saltando (cuadrante no afectado)",
                flush=True,
            )

    # Pass 6.75: minimise early-period uncovered people — AFTER fixing preferences.
    # early_period_uncovered is only non-None when period_coverage_config was passed to
    # build_model(). By running after obj5/spread_insat are capped, this pass cannot
    # degrade preference satisfaction.
    if _has_early:
        pass_num += 1
        print(
            f"  [Pass {pass_num}/{n_total_passes}] Cobertura período temprano "
            f"(min personas sin guardia en período)...",
            flush=True,
        )
        if not has_prefs and not has_welfare and not _dens_enabled and not (has_sabados or has_domingos or has_viernes):
            model.add(sched.spread_total <= best_total)
        model.minimize(sched.early_period_uncovered)
        solver_ep = _make_solver(min(90, time_limit_s), random_seed)
        status_ep = solver_ep.solve(model)
        if status_ep in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            best_ep = int(solver_ep.objective_value)
            model.add(sched.early_period_uncovered <= best_ep)
            solver = solver_ep
            status = status_ep
            print(f"  → personas sin guardia en período = {best_ep}", flush=True)
        else:
            print(
                "  WARN: Pass 6.5 sin solución — saltando (cuadrante no afectado)",
                flush=True,
            )

    # Pass 7 (previously 4.6): minimise sliding-window gap violations — AFTER preferences.
    # obj5 ≤ best_obj5 and spread_insat ≤ best_insat are hard caps in the model before this
    # pass, so gap optimisation cannot degrade preference satisfaction.
    if _gap_enabled:
        if not has_prefs and not has_welfare and not _dens_enabled:
            model.add(sched.spread_total <= best_total)
        W = int(gap_config.get("ventana_dias", 21))  # type: ignore[union-attr]
        n_days_g = len(sched.days)
        n_people_g = len(sched.people)

        gap_viol_terms = []
        for pi in range(n_people_g):
            avail = {j for j, cal in enumerate(sched.days) if not _is_blocked(sched.people[pi], cal.date)}
            for start in range(n_days_g - W + 1):
                win_avail = [j for j in range(start, start + W) if j in avail]
                if not win_avail:
                    continue  # person fully blocked in window — no violation possible
                shift_sum = sum(sched.x[pi, j] for j in win_avail)
                viol = model.new_bool_var(f"gv_{pi}_{start}")
                model.add(shift_sum >= 1).only_enforce_if(~viol)
                gap_viol_terms.append(viol)

        if gap_viol_terms:
            obj_gap = model.new_int_var(0, len(gap_viol_terms), "obj_gap")
            model.add(obj_gap == sum(gap_viol_terms))
            model.minimize(obj_gap)
            solver_g = _make_solver(min(90, time_limit_s), random_seed)
            status_g = solver_g.solve(model)
            if status_g in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                best_gap = int(solver_g.objective_value)
                pass_num += 1
                print(
                    f"  [Pass {pass_num}] Gap {W}d: {best_gap} ventanas sin guardia"
                    f" (de {len(gap_viol_terms)} totales)",
                    flush=True,
                )
                model.add(obj_gap <= best_gap)
                solver = solver_g
                status = status_g
            else:
                print(
                    "  WARN: Pass gap sin solución — saltando (cuadrante no afectado)",
                    flush=True,
                )

    return solver, status


# ------------------------------------------------------------------ #
# Utility: hard quota application                                      #
# ------------------------------------------------------------------ #

def apply_hard_quota(prefs: list[PersonPrefs], cupo_duro: int) -> list[PersonPrefs]:
    """Set duro=True on the first cupo_duro entries per person."""
    result = []
    for pp in prefs:
        for rank_0, entry in enumerate(pp.lista):
            entry.duro = rank_0 < cupo_duro
        result.append(pp)
    return result


# ------------------------------------------------------------------ #
# Utility: pre-check factibilidad + degradación de duros              #
# ------------------------------------------------------------------ #

def check_feasibility_hard_prefs(
    prefs: list[PersonPrefs],
    people: list[Person],
    coverage: int = 5,
    margin: int = 1,
) -> tuple[list[PersonPrefs], list[dict]]:
    """Pre-check hard preferences for feasibility; demote lowest-priority hard entries
    on any day that would have fewer than (coverage + margin) available people.

    Demotes hard negativas (forbids) when too many would leave <5 available people.
    Demotes hard positivas (pins) when more than coverage are pinned on the same day.

    Returns:
        (modified_prefs, degradation_log)
        degradation_log entries: {persona, fecha, signo, razon}
    """
    from src.calendar_data import CalendarDay
    from src.model_v2 import _is_blocked

    log: list[dict] = []

    # Count total available people per day (ignoring any preferences)
    # We only need WINDOW_START..WINDOW_END coverage; build a quick set.
    from src.calendar_data import WINDOW_START, WINDOW_END
    all_dates: set[date] = set()
    d = WINDOW_START
    while d <= WINDOW_END:
        all_dates.add(d)
        d += timedelta(days=1)

    available_count: dict[date, int] = {}
    for d in all_dates:
        available_count[d] = sum(1 for p in people if not _is_blocked(p, d))

    # Gather hard negativas by date: list of (priority_rank, persona_name, entry_ref)
    # priority_rank = index in the person's lista (lower = higher priority)
    hard_forbids_by_date: dict[date, list[tuple[int, str, object]]] = {}
    hard_pins_by_date: dict[date, list[tuple[int, str, object]]] = {}

    for pp in prefs:
        for rank_0, entry in enumerate(pp.lista):
            if not entry.duro:
                continue
            if entry.fecha not in all_dates:
                continue
            if entry.signo == "-":
                hard_forbids_by_date.setdefault(entry.fecha, []).append(
                    (rank_0, pp.persona, entry)
                )
            else:
                hard_pins_by_date.setdefault(entry.fecha, []).append(
                    (rank_0, pp.persona, entry)
                )

    # Check hard negativas: if applying all forbids on a day leaves < coverage available,
    # demote lowest-priority ones (highest rank_0) until margin is restored.
    for d, forbid_list in hard_forbids_by_date.items():
        avail = available_count.get(d, 0)
        # Effective available after applying these forbids
        effective_avail = avail - len(forbid_list)
        if effective_avail < coverage:
            # Sort by rank_0 descending (lowest priority first) to demote
            sorted_forbids = sorted(forbid_list, key=lambda t: -t[0])
            for rank_0, persona, entry in sorted_forbids:
                if effective_avail >= coverage:
                    break
                entry.duro = False
                effective_avail += 1
                log.append({
                    "persona": persona,
                    "fecha": d,
                    "signo": "-",
                    "razon": (
                        f"Degradada a blanda: sólo {avail} disponibles el {d}; "
                        f"demasiados forbids duros reducirían cobertura a <{coverage}."
                    ),
                })

    # Check hard positivas: if >coverage pins on the same day, demote lowest-priority.
    for d, pin_list in hard_pins_by_date.items():
        if len(pin_list) <= coverage:
            continue
        sorted_pins = sorted(pin_list, key=lambda t: -t[0])
        excess = len(pin_list) - coverage
        for rank_0, persona, entry in sorted_pins[:excess]:
            entry.duro = False
            log.append({
                "persona": persona,
                "fecha": d,
                "signo": "+",
                "razon": (
                    f"Degradada a blanda: {len(pin_list)} pins duros en {d} "
                    f"superan la cobertura de {coverage}."
                ),
            })

    return prefs, log


# ------------------------------------------------------------------ #
# Hardness index: compute functions (ex-post audit, no solver impact) #
# ------------------------------------------------------------------ #

def compute_max_density(
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
    window: int = 7,
) -> dict[int, int]:
    """Return {person_idx: max guardias in any sliding window of `window` days}.

    Uses calendar-index positions (not calendar dates), so the window slides
    one day at a time over sched.days.
    """
    n_days = len(sched.days)
    result: dict[int, int] = {}
    for i in range(len(sched.people)):
        worked = [solver.value(sched.x[i, j]) for j in range(n_days)]
        max_count = 0
        for start in range(n_days):
            end = min(start + window, n_days)
            count = sum(worked[start:end])
            if count > max_count:
                max_count = count
        result[i] = max_count
    return result


def _borda_ranks(values: list[float], descending: bool = True) -> list[float]:
    """Compute averaged (tied) Borda ranks for a list of metric values.

    With descending=True, higher value → lower rank (rank 1 = most burdened).
    Ties share the average of the positions they would occupy.
    """
    n = len(values)
    if n == 0:
        return []
    sorted_vals = sorted(values, reverse=descending)
    ranks: list[float] = []
    for v in values:
        positions = [idx + 1 for idx, sv in enumerate(sorted_vals) if sv == v]
        ranks.append(sum(positions) / len(positions))
    return ranks


def compute_hardness(
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
    prefs: list,
) -> dict:
    """Compute per-person hardness index (Borda ranking, ex-post audit).

    Metrics included (4, or 3 if no prefs):
      - densidad: max guardias in any 7-day sliding window
      - ratio:    total_guardias / available_days
      - consec:   consecutive weekend pairs (from _count_consec)
      - prefs_viol: soft-pref violations / total soft prefs (0 if no prefs)

    Returns:
      {
        "per_person": [
          {
            "persona": str,
            "densidad": int,
            "ratio": float,
            "consec": int,
            "prefs_viol": int,       # omitted from ranking if no prefs
            "ranks": {"densidad": float, ...},
            "indice": float,         # mean of Borda ranks (1 = most burdened)
          }, ...
        ],  # sorted ascending by indice
        "summary": {"n_people": int, "has_prefs": bool},
      }
    """
    people = sched.people
    days = sched.days
    n = len(people)

    # --- Availability & total guardias ---
    weekend_map = build_weekend_map(days)
    density_map = compute_max_density(solver, sched)

    name_to_idx: dict[str, int] = {
        _person_id(p).upper(): i for i, p in enumerate(people)
    }
    date_to_idx: dict[date, int] = {day.date: j for j, day in enumerate(days)}

    # Build prefs lookup keyed by canonical name
    prefs_by_name: dict[str, "PersonPrefs"] = {}
    for pp in prefs:
        prefs_by_name[pp.persona.upper()] = pp

    has_prefs = bool(prefs)

    has_findes = bool(sched.toca_finde)

    rows = []
    for i, p in enumerate(people):
        nombre = f"{p.nombre} {p.apellido}".strip()

        total_g = sum(solver.value(sched.x[i, j]) for j in range(len(days)))
        avail = _availability(p, days)
        ratio = total_g / avail if avail > 0 else 0.0

        consec = _count_consec(solver, sched, i, weekend_map)

        if has_findes:
            findes_tocados = sum(
                solver.value(sched.toca_finde[i, k])
                for (pi, k) in sched.toca_finde
                if pi == i
            )
        else:
            findes_tocados = 0

        pp = prefs_by_name.get(nombre.upper())
        if pp is not None and has_prefs:
            _c, violadas = _count_pref_violations(solver, sched, pp, date_to_idx, i)
            blandas_count = sum(1 for e in pp.lista if not e.duro)
            prefs_viol = violadas
        else:
            prefs_viol = 0

        rows.append({
            "persona": nombre,
            "densidad": density_map[i],
            "ratio": ratio,
            "consec": consec,
            "findes_tocados": findes_tocados,
            "prefs_viol": prefs_viol,
        })

    # --- Borda ranks ---
    metrics_to_rank = ["densidad", "ratio", "consec"]
    if has_findes:
        metrics_to_rank.append("findes_tocados")
    if has_prefs:
        metrics_to_rank.append("prefs_viol")

    rank_lists: dict[str, list[float]] = {}
    for metric in metrics_to_rank:
        values = [row[metric] for row in rows]
        rank_lists[metric] = _borda_ranks(values, descending=True)

    for i, row in enumerate(rows):
        row["ranks"] = {m: rank_lists[m][i] for m in metrics_to_rank}
        row["indice"] = sum(row["ranks"].values()) / len(metrics_to_rank)

    rows.sort(key=lambda r: r["indice"])

    return {
        "per_person": rows,
        "summary": {"n_people": n, "has_prefs": has_prefs},
    }


# ------------------------------------------------------------------ #
# Hardness index: markdown report section                             #
# ------------------------------------------------------------------ #

def build_hardness_section(hardness: dict) -> str:
    """Build a markdown section for the hardness index (ex-post audit).

    Receives the dict returned by compute_hardness. Generates a table ordered
    ascending by indice (1 = most burdened). The prefs column is included only
    when hardness["summary"]["has_prefs"] is True.
    """
    per_person = hardness["per_person"]
    has_prefs = hardness["summary"].get("has_prefs", False)
    has_findes = any("findes_tocados" in (row.get("ranks") or {}) for row in per_person)

    findes_h = " Findes tocados |" if has_findes else ""
    findes_s = "---------------:|" if has_findes else ""
    prefs_h = " Prefs incumpl. |" if has_prefs else ""
    prefs_s = "---------------:|" if has_prefs else ""

    header = (
        f"| Persona | Densidad 7d | Ratio carga | Findes consec. |"
        f"{findes_h}{prefs_h} Índice (rank medio) |"
    )
    sep = (
        f"|---------|------------:|------------:|---------------:|"
        f"{findes_s}{prefs_s}--------------------:|"
    )

    metric_count = 3 + (1 if has_findes else 0) + (1 if has_prefs else 0)

    lines = [
        "",
        "---",
        "",
        "## Índice de dureza (auditoría)",
        "",
        "Esta sección es una auditoría *ex-post* del cuadrante generado. "
        "**No modifica el solver ni el cuadrante.** "
        "Permite identificar quién queda objetivamente más cargado más allá de la "
        "equidad agregada de fines de semana y festivos.",
        "",
        f"**Métricas** ({metric_count} columnas):",
        "",
        "- **Densidad 7d**: máximo nº de guardias en cualquier ventana deslizante de 7 días.",
        "- **Ratio carga**: `total_guardias / días_disponibles`.",
        "- **Findes consec.**: pares de fines de semana consecutivos trabajados.",
        *(["- **Findes tocados**: nº de fines de semana-calendario distintos con al menos una guardia."] if has_findes else []),
        *(["- **Prefs incumpl.**: preferencias blandas no satisfechas."] if has_prefs else []),
        "",
        "**Índice (rank medio)**: promedio de los puestos Borda en cada métrica. "
        "Menor = más perjudicado. No hay pesos arbitrarios: cada métrica vale igual.",
        "",
        header,
        sep,
    ]

    from src.display import display_name

    for row in per_person:
        ratio_str = f"{row['ratio']:.3f}"
        indice_str = f"{row['indice']:.1f}"
        persona = display_name(row['persona'])
        middle = ""
        if has_findes:
            middle += f" {row.get('findes_tocados', 0)} |"
        if has_prefs:
            middle += f" {row['prefs_viol']} |"
        lines.append(
            f"| {persona} | {row['densidad']} | {ratio_str} "
            f"| {row['consec']} |{middle} {indice_str} |"
        )

    lines += [
        "",
        "> **Lectura**: índice 1 = persona más cargada según el ranking compuesto. "
        "Esta información es orientativa para una eventual segunda ronda de ajustes.",
    ]

    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ #
# Utility: markdown preferences report section                        #
# ------------------------------------------------------------------ #

def _count_pref_violations(
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
    pp: "PersonPrefs",
    date_to_idx: "dict[date, int]",
    person_idx: "int | None",
) -> tuple[int, int]:
    """Return (cumplidas, violadas) for the soft preferences of a single person.

    Only considers blandas (non-duro entries). Days outside the window are skipped.
    """
    blandas = [e for e in pp.lista if not e.duro]
    cumplidas = 0
    violadas = 0
    for entry in blandas:
        j = date_to_idx.get(entry.fecha)
        if j is None:
            continue
        val = solver.value(sched.x[person_idx, j]) if person_idx is not None else 0
        if entry.signo == "-":
            if val == 0:
                cumplidas += 1
            else:
                violadas += 1
        else:
            if val == 1:
                cumplidas += 1
            else:
                violadas += 1
    return cumplidas, violadas


def build_preferences_section(
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
    prefs: list[PersonPrefs],
    degradation_log: list[dict],
) -> str:
    """Build a markdown section summarising preference satisfaction per person."""
    if not prefs:
        return ""

    # Per-person stats: cumplidas, violadas, tasa
    name_to_idx: dict[str, int] = {
        _person_id(p).upper(): i for i, p in enumerate(sched.people)
    }
    date_to_idx: dict[date, int] = {day.date: j for j, day in enumerate(sched.days)}

    rows: list[tuple[str, int, int, int, float]] = []
    for pp in prefs:
        i = name_to_idx.get(pp.persona.upper())
        blandas = [e for e in pp.lista if not e.duro]
        if not blandas:
            continue
        cumplidas, violadas = _count_pref_violations(solver, sched, pp, date_to_idx, i)
        total_b = cumplidas + violadas
        tasa = cumplidas / total_b if total_b > 0 else 1.0
        rows.append((pp.persona, len(pp.duras), total_b, cumplidas, tasa))

    rows.sort(key=lambda r: r[4])  # ascending by satisfaction rate

    lines = [
        "",
        "---",
        "",
        "## Preferencias individuales (v2.1)",
        "",
        "Cada persona puede indicar días preferidos (positivas) o no preferidos "
        "(negativas). Los primeros N del cupo duro se aplican como restricciones "
        "duras; el resto entra como objetivo blando del nivel 5.",
        "",
        "### Tasa de satisfacción por persona",
        "",
        "| Persona | Duros | Blandas | Cumplidas | Tasa |",
        "|---------|------:|--------:|----------:|-----:|",
    ]
    from src.display import display_name

    for persona, n_duras, n_blandas, cumplidas, tasa in rows:
        pct = f"{tasa*100:.0f}%"
        lines.append(f"| {display_name(persona)} | {n_duras} | {n_blandas} | {cumplidas} | {pct} |")

    if rows:
        media_tasa = sum(r[4] for r in rows) / len(rows)
        lines += [
            "",
            f"**Media de satisfacción blanda:** {media_tasa*100:.1f}%",
        ]

    if degradation_log:
        lines += [
            "",
            "### Preferencias degradadas de dura a blanda",
            "",
            "Los siguientes días duros se degradaron automáticamente al pre-chequeo "
            "de factibilidad:",
            "",
            "| Persona | Fecha | Signo | Razón |",
            "|---------|-------|-------|-------|",
        ]
        for entry in degradation_log:
            signo_label = "negativa (−)" if entry["signo"] == "-" else "positiva (+)"
            lines.append(
                f"| {display_name(entry['persona'])} | {entry['fecha']} | {signo_label} | {entry['razon']} |"
            )

    return "\n".join(lines) + "\n"


def audit_finde_patterns(
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
    days: list,
) -> dict:
    """Post-solve audit of the emergent rule "Sunday ⟹ previous Friday".

    The model concentrates weekend damage into single V-S-D slots as a side
    effect of B1 + the gap constraint; it does not enforce it. This audit
    surfaces any case where that emergent property breaks, so a future change
    cannot silently scatter a person's weekend load.

    Two violation types per person per weekend-slot:
      - dom_sin_vie: Sunday worked while the slot's Friday is free.
      - vie_solo:    Friday worked as the only day of an otherwise-free slot.

    A vacation-blocked Friday is NOT a violation: if the person could not have
    worked that Friday, pairing was impossible and no fairness is lost.

    Returns: {dom_sin_vie: [...], vie_solo: [...], n_dom_sin_vie, n_vie_solo}
      each list entry: {persona, fecha (the Sunday or lonely Friday)}.
    """
    weekend_map = build_weekend_map(days)
    dom_sin_vie: list[dict] = []
    vie_solo: list[dict] = []

    for i, p in enumerate(sched.people):
        nombre = _person_id(p)
        for wk in weekend_map:
            jv, js, jd = wk["idx_vie"], wk["idx_sab"], wk["idx_dom"]
            v = solver.value(sched.x[i, jv]) if jv is not None else 0
            s = solver.value(sched.x[i, js]) if js is not None else 0
            dm = solver.value(sched.x[i, jd]) if jd is not None else 0

            # dom_sin_vie: worked Sunday, free Friday — but only if the Friday
            # was actually available (a blocked Friday cannot be paired).
            if dm == 1 and v == 0 and jv is not None and not _is_blocked(p, days[jv].date):
                dom_sin_vie.append({"persona": nombre, "fecha": days[jd].date})

            # vie_solo: Friday is the only day touched in this slot.
            if v == 1 and s == 0 and dm == 0:
                vie_solo.append({"persona": nombre, "fecha": days[jv].date})

    return {
        "dom_sin_vie": dom_sin_vie,
        "vie_solo": vie_solo,
        "n_dom_sin_vie": len(dom_sin_vie),
        "n_vie_solo": len(vie_solo),
    }


def _count_consec(
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
    i: int,
    weekend_map: list,
) -> int:
    """Count consecutive-weekend pairs for person i using the solved toca_finde vars."""
    ks = [wk["k"] for wk in weekend_map]
    return sum(
        1
        for k in ks[:-1]
        if (i, k) in sched.toca_finde
        and (i, k + 1) in sched.toca_finde
        and solver.value(sched.toca_finde[i, k])
        and solver.value(sched.toca_finde[i, k + 1])
    )


def _append_welfare_section(
    report_path: str | Path,
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
    people: list,
    days: list,
    soft_config: dict,
) -> None:
    """Append welfare (B1/B2) and F2 sections to the equity report after export."""
    weekend_map = build_weekend_map(days)
    n_wk = len(weekend_map)

    # Compute per-person welfare metrics
    per_person = []
    for i, p in enumerate(people):
        nombre = f"{p.nombre} {p.apellido}".strip()
        toca = sum(
            solver.value(sched.toca_finde[i, wk["k"]])
            for wk in weekend_map
            if (i, wk["k"]) in sched.toca_finde
        )
        consec = _count_consec(solver, sched, i, weekend_map)
        per_person.append((nombre, toca, consec))

    total_toca = sum(t for _, t, _ in per_person)
    total_consec = sum(c for _, _, c in per_person)
    obj = 3 * total_toca + total_consec
    media = total_toca / len(per_person) if per_person else 0.0

    # Summarise distribution
    max_toca = max(t for _, t, _ in per_person)
    min_toca = min(t for _, t, _ in per_person)
    outliers = [(n, t, c) for n, t, c in per_person if t > min_toca or c > 0]
    outliers.sort(key=lambda x: (-x[1], -x[2], x[0]))
    rest_count = len(per_person) - len(outliers)

    b1_on = soft_config.get("concentrar_findes", False)
    b2_on = soft_config.get("evitar_findes_consecutivos", False)
    f2_on = soft_config.get("finde_libre_post_vacaciones", False)

    # F2 beneficiaries: people whose last vacation ends on Friday
    f2_beneficiaries = []
    if f2_on:
        date_set = {d.date for d in days}
        for p in people:
            nombre = f"{p.nombre} {p.apellido}".strip()
            for vac in p.vacaciones:
                if vac.end.weekday() != 4:
                    continue
                sab = vac.end + timedelta(days=1)
                if sab <= p.fecha_inicio:
                    continue
                sun = vac.end + timedelta(days=2)
                # Both days in window?
                if sab in date_set or sun in date_set:
                    f2_beneficiaries.append((nombre, vac.end, sab, sun))

    # Build markdown section
    lines = [
        "",
        "---",
        "",
        "## Bienestar de fin de semana (variante v2)",
        "",
        "Esta variante añade un 4º nivel lexicográfico de optimización tras fijar los spreads "
        "de equidad: minimiza los **fines de semana-calendario tocados por persona** (B1) y "
        "penaliza los fines de semana consecutivos con guardia (B2). "
        "La equidad de recuento (spread FdS/festivos/total = 1) es idéntica a la v1.",
        "",
        "### Resultado",
        "",
        "| Métrica | Valor |",
        "|---------|------:|",
        f"| Fins-calendario en ventana (jul–sep 2026) | {n_wk} |",
        f"| Fins tocados (total {len(per_person)} personas) | {total_toca} |",
        f"| Media fins tocados por persona | {media:.2f} de {n_wk} |",
        f"| Fins consecutivos con guardia | {total_consec} |",
        f"| Objetivo bienestar (3·fins + 1·consec) | {obj} |",
        "",
        "**Distribución fins tocados por persona:**",
        "",
        "| Persona | Fins tocados | Consec. |",
        "|---------|-------------:|--------:|",
    ]
    from src.display import display_name

    for nombre, t, c in outliers:
        lines.append(f"| {display_name(nombre)} | {t} | {c} |")
    if rest_count > 0:
        lines.append(f"| Resto ({rest_count} personas) | {min_toca} | 0 |")

    lines += [
        "",
        "### Preferencias activas",
        "",
        f"- **B1 — Concentrar fins** (fins-calendario distintos con guardia): {'activo, peso 3' if b1_on else 'desactivado'}",
        f"- **B2 — Evitar fins consecutivos**: {'activo, peso 1' if b2_on else 'desactivado'}",
        "",
    ]

    if f2_on and f2_beneficiaries:
        lines += [
            "---",
            "",
            "## Preferencia F2 — Fin de semana libre tras vacación que termina en viernes",
            "",
            "**Regla:** si las vacaciones de una persona terminan en viernes, los sábado y "
            "domingo siguientes quedan protegidos (guardia = 0, restricción dura). Razón: "
            "sería injusto que alguien que regresa de vacaciones ese fin de semana deba trabajar "
            "inmediatamente.",
            "",
            "**Beneficiarios:**",
            "",
            "| Persona | Fin vacación | Fin de semana protegido |",
            "|---------|-------------|------------------------|",
        ]
        _MES_ES = {
            1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun",
            7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic",
        }
        for nombre, vac_end, sab, sun in sorted(f2_beneficiaries, key=lambda x: x[0]):
            def _fmt(d: date) -> str:
                return f"{d.day}-{_MES_ES[d.month]}"
            lines.append(
                f"| {display_name(nombre)} | vie {_fmt(vac_end)} | "
                f"sáb {_fmt(sab)} + dom {_fmt(sun)} |"
            )
        lines += [
            "",
            "**Exclusión — A10 LAURA:** aunque su placeholder de vacaciones termina también "
            "el 31-jul, su fecha de incorporación es el 1-ago. El criterio de exclusión es "
            "`(fin_vacación + 1) ≤ fecha_incorporación`: su ausencia previa no es descanso "
            "ganado en el periodo, sino pre-incorporación. F2 no aplica y puede trabajar "
            "con normalidad el finde 1-2 ago.",
        ]

    # --- Auditoría post-solve: regla emergente "domingo ⟹ viernes previo" ---
    audit = audit_finde_patterns(solver, sched, days)
    lines += [
        "",
        "---",
        "",
        "## Auditoría de patrón de fin de semana (post-solve)",
        "",
        "Regla emergente del bienestar: si una persona hace guardia un **domingo**, "
        "debería hacer también el **viernes previo** del mismo fin de semana-calendario "
        "(V-S-D), para concentrar el desgaste en un solo finde en lugar de esparcirlo. "
        "No es una restricción dura del modelo: emerge de B1 + el gap mínimo. Esta "
        "auditoría la verifica para que ningún cambio futuro (desactivar B1, cargar "
        "preferencias reales, overrides manuales) la rompa en silencio. Un viernes "
        "bloqueado por vacaciones no cuenta como violación: si no podía emparejarse, "
        "no hay injusticia.",
        "",
        "| Comprobación | Casos |",
        "|--------------|------:|",
        f"| Domingos con guardia sin el viernes previo (disponible) | {audit['n_dom_sin_vie']} |",
        f"| Viernes con guardia como único día de un finde libre | {audit['n_vie_solo']} |",
        "",
    ]
    if audit["n_dom_sin_vie"] == 0 and audit["n_vie_solo"] == 0:
        lines.append(
            "**Resultado: limpio.** Todos los domingos van emparejados con su viernes "
            "previo y no hay viernes sueltos. La regla se cumple al 100%."
        )
    else:
        if audit["dom_sin_vie"]:
            lines += [
                "**Domingos sin viernes previo:**",
                "",
                "| Persona | Domingo |",
                "|---------|---------|",
            ]
            for v in sorted(audit["dom_sin_vie"], key=lambda x: (x["persona"], x["fecha"])):
                lines.append(f"| {display_name(v['persona'])} | {v['fecha'].isoformat()} |")
            lines.append("")
        if audit["vie_solo"]:
            lines += [
                "**Viernes sueltos (único día del finde):**",
                "",
                "| Persona | Viernes |",
                "|---------|---------|",
            ]
            for v in sorted(audit["vie_solo"], key=lambda x: (x["persona"], x["fecha"])):
                lines.append(f"| {display_name(v['persona'])} | {v['fecha'].isoformat()} |")
            lines.append("")

    with open(report_path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Solver v2 — cuadrante con bienestar de fines de semana")
    parser.add_argument("--input", default="input/VACACIONES 2026 PARA GUARDIAS.xlsx")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--overrides", default="overrides.yaml")
    parser.add_argument("--output", default="output-v2/")
    args = parser.parse_args(argv)

    config = _load_config(args.config)
    time_limit = config.get("solver_time_limit_s", 300)
    seed = config.get("random_seed", 42)

    # Read soft preferences from config (all default to False if block absent)
    prefs = config.get("preferencias_soft", {})
    soft_config = {
        "concentrar_findes": prefs.get("concentrar_findes", False),
        "evitar_findes_consecutivos": prefs.get("evitar_findes_consecutivos", False),
        "finde_libre_post_vacaciones": prefs.get("finde_libre_post_vacaciones", False),
        "libranza_diferida_viernes": prefs.get("libranza_diferida_viernes", False),
        "vispera_libre_16ago": prefs.get("vispera_libre_16ago", False),
        "equilibrar_viernes": prefs.get("equilibrar_viernes", False),
        "equilibrar_sabados": prefs.get("equilibrar_sabados", False),
        "equilibrar_domingos": prefs.get("equilibrar_domingos", False),
        "libranza_no_perdida_pre_vac": prefs.get("libranza_no_perdida_pre_vac", True),
    }
    pesos_soft = prefs.get("pesos", {})

    nuevos_path = config.get("nuevos_integrantes_yaml") or None
    print(f"Cargando pool desde: {args.input}")
    people = parse_pool_extended(args.input, nuevos_path)
    print(f"  → {len(people)} personas ({sum(1 for p in people if p.tipo == 'nuevo')} nuevos)")

    print("Construyendo calendario...")
    days = build_calendar()
    print(f"  → {len(days)} días (ventana 1-jul a 30-sep 2026)")

    print(f"Cargando overrides desde: {args.overrides}")
    overrides = load_overrides(args.overrides)
    n_pins = len(overrides.get("pin", []))
    n_forbids = len(overrides.get("forbid", []))
    print(f"  → {n_pins} pins, {n_forbids} forbids")

    vacaciones_overrides = overrides.get("vacaciones_override", [])
    if vacaciones_overrides:
        people = apply_vacaciones_override(people, vacaciones_overrides)
        for entry in vacaciones_overrides:
            ranges_str = ", ".join(
                f"{r.start.isoformat()}→{r.end.isoformat()}" for r in entry["vacaciones"]
            ) or "(sin vacaciones)"
            print(f"  → vacaciones_override: {entry['persona']} = {ranges_str}")

    active_prefs = [k for k, v in soft_config.items() if v]
    print(f"Preferencias soft activas: {active_prefs or ['ninguna']}")

    # Load individual preferences (v2.1)
    pref_config_block = config.get("preferencias_individuales", {})
    prefs_activas = pref_config_block.get("activas", False)
    prefs_yaml_path = pref_config_block.get("preferencias_yaml", "preferencias.yaml")
    cupo_duro = pref_config_block.get("cupo_duro", 3)
    cupo_max = pref_config_block.get("cupo_max", None)

    user_prefs: list[PersonPrefs] = []
    degradation_log: list[dict] = []

    if prefs_activas:
        print(f"Cargando preferencias individuales desde: {prefs_yaml_path}")
        user_prefs = load_preferencias(prefs_yaml_path, cupo_duro=cupo_duro)
        from src.parse_preferencias import clip_to_cupo
        if cupo_max is not None:
            user_prefs = clip_to_cupo(user_prefs, cupo_max)
        n_personas_con_prefs = len(user_prefs)
        n_total_entries = sum(len(pp.lista) for pp in user_prefs)
        print(f"  → {n_personas_con_prefs} personas con preferencias, {n_total_entries} entradas")
        print(f"  → cupo_duro={cupo_duro}, pre-verificando factibilidad...")
        user_prefs, degradation_log = check_feasibility_hard_prefs(user_prefs, people)
        if degradation_log:
            print(f"  → {len(degradation_log)} preferencias duras degradadas a blandas (ver reporte)")
        else:
            print("  → Ninguna degradación necesaria.")
    else:
        print("Preferencias individuales: desactivadas.")

    period_cov_block = config.get("cobertura_periodo_temprano", {})
    period_coverage_config = period_cov_block if period_cov_block.get("enabled", False) else None
    if period_coverage_config:
        print(
            f"Pass 6.5 activo: cobertura período temprano "
            f"{period_coverage_config.get('start')} → {period_coverage_config.get('end')}"
        )

    global_cap = config.get("cap_global_guardias", None)
    if global_cap is not None:
        print(f"Cap global de guardias: ≤{global_cap} por persona (excluye total_target)")

    cap_mes = config.get("cap_global_mes", None)
    if cap_mes is not None:
        print(f"Cap mensual global: ≤{cap_mes} guardias/mes por persona")

    mes_target_block = config.get("mes_target_por_total", {})
    mes_target_config = mes_target_block if mes_target_block.get("enabled", False) else None
    if mes_target_config:
        print(
            f"mes_target_por_total activo: total=={mes_target_config['total']} "
            f"→ {mes_target_config['count']} en mes {mes_target_config['mes']}"
        )

    spacing_config = config.get("espaciado_personalizado", None) or None

    print("Construyendo modelo CP-SAT v2...")
    sched = build_model(
        people, days, overrides, soft_config,
        prefs_config=user_prefs or None,
        period_coverage_config=period_coverage_config,
        global_cap_guardias=global_cap,
        cap_global_mes=cap_mes,
        mes_target_config=mes_target_config,
        spacing_config=spacing_config,
    )

    m1_block = config.get("m1_spread_absoluto", {})
    m1_config = m1_block if m1_block.get("enabled", False) else None
    if m1_config:
        print(
            f"M1 activo: spread_absoluto ≤{m1_config.get('max_spread',2)} "
            f"para personas con disp>{m1_config.get('min_disp',50)}d"
        )

    dens_block = config.get("minimizar_densidad_7d", {})
    densidad_config = dens_block if dens_block.get("enabled", False) else None
    if densidad_config:
        print("Pass 4.5 activo: minimizar densidad máxima en ventana 7d")

    gap_block = config.get("minimizar_gap_21d", {})
    gap_config = gap_block if gap_block.get("enabled", False) else None
    if gap_config:
        W_disp = gap_config.get("ventana_dias", 21)
        print(f"Pass 4.6 activo: minimizar ventanas de {W_disp}d sin guardia")

    intra_block = config.get("equidad_intra_mensual", {})
    intra_config = intra_block if intra_block.get("enabled", True) else None
    if intra_config:
        print("Pass 6.5 activo: equidad intra-mensual por persona (tolerancia 2)")

    print(f"Resolviendo (lexicografico-v2, límite {time_limit}s)...")
    solver, status = solve_lexicographic_v2(
        sched, time_limit, seed, pesos_soft,
        m1_config=m1_config, densidad_config=densidad_config, gap_config=gap_config,
        intra_config=intra_config,
    )

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"\nNo se encontró solución (status={solver.status_name(status)})")
        return 1

    schedule = extract_schedule(solver, sched)

    coverage_ok = all(len(v) == 5 for v in schedule.values())
    print(f"\nCobertura 5 personas/día: {'OK' if coverage_ok else 'FALLO'}")

    print_schedule(schedule, days)
    print_equity_report(solver, sched)

    # Export artefacts to output-v2/
    print(f"\nExportando artefactos a: {args.output}")
    paths = export_all(schedule, solver, sched, args.output)
    print(f"  → {paths.xlsx}")
    print(f"  → {paths.csv}")
    print(f"  → {paths.report}")

    # Append welfare and F2 sections if any soft preferences are active
    if any(soft_config.values()):
        _append_welfare_section(paths.report, solver, sched, people, days, soft_config)
        print(f"  → sección bienestar/F2 añadida a {paths.report}")

    # Append individual preferences section if prefs are active
    if prefs_activas and user_prefs:
        prefs_section = build_preferences_section(solver, sched, user_prefs, degradation_log)
        with open(paths.report, "a", encoding="utf-8") as f:
            f.write(prefs_section)
        print(f"  → sección preferencias individuales añadida a {paths.report}")

    # Append hardness index section (ex-post audit, always on unless disabled in config)
    if config.get("report_hardness", True):
        hardness = compute_hardness(solver, sched, user_prefs if prefs_activas else [])
        with open(paths.report, "a", encoding="utf-8") as f:
            f.write(build_hardness_section(hardness))
        print(f"  → sección índice de dureza añadida a {paths.report}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
