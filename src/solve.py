"""CLI orchestrator: parse → build model → solve (lexicographic) → report.

Usage:
    python -m src.solve
    python -m src.solve --input "input/VACACIONES 2026 PARA GUARDIAS.xlsx" \
                        --config config.yaml --overrides overrides.yaml \
                        --output output/
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml
from ortools.sat.python import cp_model

from src.calendar_data import build_calendar
from src.export import export_all
from src.model import ScheduleModel, build_model, _person_id
from src.overrides import load_overrides
from src.parse_excel import parse_pool


def _load_config(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def solve_lexicographic(
    sched: ScheduleModel,
    time_limit_s: int = 300,
    random_seed: int = 42,
) -> tuple[cp_model.CpSolver, int]:
    """Three-pass lexicographic optimization.

    Pass 1: minimize spread_fds.
    Pass 2: fix spread_fds ≤ best1, minimize spread_festivos.
    Pass 3: fix spread_festivos ≤ best2, minimize spread_total.

    Returns (solver, status) from the final pass.
    """
    model = sched.model

    def _make_solver() -> cp_model.CpSolver:
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_s
        solver.parameters.random_seed = random_seed
        return solver

    # Pass 1: spread of weekend guardias
    print("  [Pass 1/3] Minimizando spread de fines de semana...", flush=True)
    model.minimize(sched.spread_fds)
    solver = _make_solver()
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"  ERROR: no se encontró solución factible (status={solver.status_name(status)})")
        return solver, status

    best_fds = int(solver.objective_value)
    print(f"  → spread FdS = {best_fds}  (tiempo: {solver.wall_time:.1f}s)", flush=True)

    # Pass 2: fix spread_fds, minimize spread_festivos
    print("  [Pass 2/3] Minimizando spread de festivos...", flush=True)
    model.add(sched.spread_fds <= best_fds)
    model.minimize(sched.spread_festivos)
    solver = _make_solver()
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"  ERROR: no se encontró solución en pass 2 (status={solver.status_name(status)})")
        return solver, status

    best_festivos = int(solver.objective_value)
    print(f"  → spread festivos = {best_festivos}  (tiempo: {solver.wall_time:.1f}s)", flush=True)

    # Pass 3: fix spread_fds + spread_festivos, minimize spread_total
    print("  [Pass 3/3] Minimizando spread de total de guardias...", flush=True)
    model.add(sched.spread_festivos <= best_festivos)
    model.minimize(sched.spread_total)
    solver = _make_solver()
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"  ERROR: no se encontró solución en pass 3 (status={solver.status_name(status)})")
        return solver, status

    best_total = int(solver.objective_value)
    print(f"  → spread total   = {best_total}  (tiempo: {solver.wall_time:.1f}s)", flush=True)

    return solver, status


def solve_weighted(
    sched: ScheduleModel,
    pesos: dict,
    time_limit_s: int = 300,
    random_seed: int = 42,
) -> tuple[cp_model.CpSolver, int]:
    """Single-pass weighted-sum optimization."""
    model = sched.model
    w_fds = pesos.get("spread_fds", 1000)
    w_fest = pesos.get("spread_festivos", 100)
    w_total = pesos.get("spread_total", 1)

    model.minimize(
        w_fds * sched.spread_fds
        + w_fest * sched.spread_festivos
        + w_total * sched.spread_total
    )
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.random_seed = random_seed
    status = solver.solve(model)
    return solver, status


def extract_schedule(
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
) -> dict[date, list[str]]:
    """Return {date: [display_name, ...]} for all assigned guardias."""
    from src.display import display_name

    result: dict[date, list[str]] = {}
    n_people = len(sched.people)
    n_days = len(sched.days)

    for j, day in enumerate(sched.days):
        assigned = []
        for i, p in enumerate(sched.people):
            if solver.value(sched.x[i, j]) == 1:
                assigned.append(display_name(_person_id(p)))
        result[day.date] = assigned

    return result


def print_schedule(schedule: dict[date, list[str]], days_list) -> None:
    """Print the schedule to stdout in a readable format."""
    print("\n=== CUADRANTE DE GUARDIAS ===")
    print(f"{'Fecha':<14} {'Día':<12} {'Personas asignadas'}")
    print("-" * 80)
    day_names = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    for day in days_list:
        d = day.date
        names = schedule.get(d, [])
        tag = ""
        if day.is_holiday:
            tag = " [FESTIVO]"
        elif day.is_weekend:
            tag = " [FdS]"
        print(f"{d.isoformat():<14} {day_names[d.weekday()]:<12} {', '.join(names)}{tag}")


def print_equity_report(
    solver: cp_model.CpSolver,
    sched: ScheduleModel,
) -> None:
    """Print per-person equity metrics."""
    print("\n=== REPORTE DE EQUIDAD ===")
    header = f"{'Persona':<40} {'Total':>6} {'FdS':>5} {'Festivos':>9} {'Disponibles':>12}"
    print(header)
    print("-" * 75)

    rows = []
    for i, p in enumerate(sched.people):
        name = _person_id(p)
        total = solver.value(sched.total_guardias[i])
        fds = solver.value(sched.total_fds[i])
        festivos = solver.value(sched.total_festivos[i])
        # Available days in window
        avail = sum(
            1 for day in sched.days
            if not (day.date < p.fecha_inicio
                    or any(r.start <= day.date <= r.end for r in p.vacaciones)
                    or day.date in p.dias_comprometidos)
        )
        rows.append((name, total, fds, festivos, avail))

    for name, total, fds, festivos, avail in sorted(rows, key=lambda r: r[0]):
        print(f"{name:<40} {total:>6} {fds:>5} {festivos:>9} {avail:>12}")

    # Summary
    totals = [r[1] for r in rows]
    fdss = [r[2] for r in rows]
    festivos_list = [r[3] for r in rows]
    print("-" * 75)
    print(f"{'Spread (max-min)':<40} {max(totals)-min(totals):>6} {max(fdss)-min(fdss):>5} {max(festivos_list)-min(festivos_list):>9}")
    print(f"{'Min':<40} {min(totals):>6} {min(fdss):>5} {min(festivos_list):>9}")
    print(f"{'Max':<40} {max(totals):>6} {max(fdss):>5} {max(festivos_list):>9}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Solver de cuadrante de guardias verano 2026")
    parser.add_argument("--input", default="input/VACACIONES 2026 PARA GUARDIAS.xlsx")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--overrides", default="overrides.yaml")
    parser.add_argument("--output", default="output/")
    args = parser.parse_args(argv)

    config = _load_config(args.config)
    time_limit = config.get("solver_time_limit_s", 300)
    seed = config.get("random_seed", 42)
    estrategia = config.get("estrategia", "lexicografico")

    print(f"Cargando pool desde: {args.input}")
    people = parse_pool(args.input)
    print(f"  → {len(people)} personas")

    print("Construyendo calendario...")
    days = build_calendar()
    print(f"  → {len(days)} días (ventana 1-jul a 30-sep 2026)")

    print(f"Cargando overrides desde: {args.overrides}")
    overrides = load_overrides(args.overrides)
    n_pins = len(overrides.get("pin", []))
    n_forbids = len(overrides.get("forbid", []))
    print(f"  → {n_pins} pins, {n_forbids} forbids")

    print("Construyendo modelo CP-SAT...")
    sched = build_model(people, days, overrides)

    print(f"Resolviendo ({estrategia}, límite {time_limit}s)...")
    if estrategia == "weighted":
        solver, status = solve_weighted(sched, config.get("pesos", {}), time_limit, seed)
    else:
        solver, status = solve_lexicographic(sched, time_limit, seed)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"\nNo se encontró solución (status={solver.status_name(status)})")
        return 1

    schedule = extract_schedule(solver, sched)

    # Verify coverage
    coverage_ok = all(len(v) == 5 for v in schedule.values())
    print(f"\nCobertura 5 personas/día: {'OK' if coverage_ok else 'FALLO'}")

    print_schedule(schedule, days)
    print_equity_report(solver, sched)

    # Export artefacts
    print(f"\nExportando artefactos a: {args.output}")
    paths = export_all(schedule, solver, sched, args.output)
    print(f"  → {paths.xlsx}")
    print(f"  → {paths.csv}")
    print(f"  → {paths.report}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
