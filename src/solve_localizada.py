"""CLI orquestador del feature de guardias localizadas (HSA / DIVAS) de finde.

Lee el cuadrante presencial fijo, resuelve las localizadas en dos versiones
(oficial para Gerencia + interno operativo, anclado al oficial), calcula el
delta y escribe los artefactos en output-localizadas/.

No modifica nada del solver presencial: solo lee su CSV y el pool canónico.

    uv run python3 -m src.solve_localizada
    uv run python3 -m src.solve_localizada --presencial-csv <ruta> --out output-localizadas
"""

from __future__ import annotations

import argparse
import glob
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import yaml

from src.calendar_data import build_calendar
from src.export_localizada import (
    build_localizada_report,
    compute_delta,
    write_localizada_csv,
    write_localizada_xlsx,
)
from src.localizadas_data import build_slots, build_weekends
from src.model_localizada import MODO_INTERNO, MODO_OFICIAL
from src.model_localizada import solve_localizada as _solve
from src.overrides import load_overrides
from src.parse_excel import apply_vacaciones_override, parse_pool_extended
from src.presencial_input import load_presencial

_DEFAULT_INPUT = "input/VACACIONES 2026 PARA GUARDIAS.xlsx"
_PRESENCIAL_GLOB = "output-v2/cuadrante-final-por-persona-*.csv"


def _latest_presencial_csv() -> str:
    csvs = sorted(glob.glob(_PRESENCIAL_GLOB))
    if not csvs:
        raise FileNotFoundError(
            f"No hay CSV presencial en {_PRESENCIAL_GLOB}. "
            f"Corre primero el solver presencial (src.solve_v2)."
        )
    return csvs[-1]


def _build_pool(input_path: str, config_path: str, overrides_path: str):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8")) or {}
    nuevos = config.get("nuevos_integrantes_yaml") or None
    pool = parse_pool_extended(input_path, nuevos)
    overrides = load_overrides(overrides_path)
    vac_overrides = overrides.get("vacaciones_override", [])
    if vac_overrides:
        apply_vacaciones_override(pool, vac_overrides)
    return pool


def run(
    presencial_csv: str | None = None,
    *,
    input_path: str = _DEFAULT_INPUT,
    config_path: str = "config.yaml",
    overrides_path: str = "overrides.yaml",
    out_dir: str = "output-localizadas",
    time_limit: float = 30.0,
    seed: int = 42,
    stamp: str | None = None,
) -> SimpleNamespace:
    """Resuelve ambas versiones, calcula el delta y escribe los artefactos."""
    pool = _build_pool(input_path, config_path, overrides_path)
    csv_path = presencial_csv or _latest_presencial_csv()
    sched = load_presencial(csv_path, pool)

    days = build_calendar()
    weekends = build_weekends(days)
    slots = build_slots(days)

    oficial = _solve(slots, pool, sched, weekends, MODO_OFICIAL, time_limit=time_limit, seed=seed)
    interno = _solve(
        slots, pool, sched, weekends, MODO_INTERNO,
        anchor=oficial.assignment, time_limit=time_limit, seed=seed,
    )
    delta = compute_delta(oficial.assignment, interno.assignment)

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = stamp or date.today().isoformat()
    paths = {
        "xlsx_oficial": out / f"cuadrante-localizadas-oficial-{stamp}.xlsx",
        "xlsx_interno": out / f"cuadrante-localizadas-interno-{stamp}.xlsx",
        "csv_oficial": out / f"cuadrante-localizadas-oficial-{stamp}.csv",
        "csv_interno": out / f"cuadrante-localizadas-interno-{stamp}.csv",
        "reporte": out / f"reporte-localizadas-{stamp}.md",
    }
    write_localizada_xlsx(oficial.assignment, slots, paths["xlsx_oficial"], sched=sched)
    write_localizada_xlsx(interno.assignment, slots, paths["xlsx_interno"], sched=sched)
    write_localizada_csv(oficial.assignment, slots, pool, paths["csv_oficial"])
    write_localizada_csv(interno.assignment, slots, pool, paths["csv_interno"])
    paths["reporte"].write_text(
        build_localizada_report(oficial, interno, delta, sched, pool, slots),
        encoding="utf-8",
    )

    return SimpleNamespace(
        oficial=oficial, interno=interno, delta=delta, slots=slots,
        pool=pool, sched=sched, csv_path=csv_path, paths=paths,
    )


def _print_summary(result: SimpleNamespace) -> None:
    from src.export_localizada import _counts, _spread_nonzero

    print(f"Pool: {len(result.pool)} personas · presencial: {result.csv_path}")
    print(f"Slots de localizada de finde: {len(result.slots)}")
    print(
        f"Spread oficial={_spread_nonzero(_counts(result.oficial.assignment, result.pool))} · "
        f"interno={_spread_nonzero(_counts(result.interno.assignment, result.pool))}"
    )
    print(f"Degradaciones (oficial): {len(result.oficial.degradations)}")
    print(f"Slots que difieren oficial↔interno: {len(result.delta)} de {len(result.slots)}")
    print("Artefactos:")
    for k, v in result.paths.items():
        print(f"  {k}: {v}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solver de guardias localizadas (HSA/DIVAS) de fin de semana"
    )
    parser.add_argument("--presencial-csv", default=None, help="CSV presencial (por persona)")
    parser.add_argument("--input", default=_DEFAULT_INPUT)
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--overrides", default="overrides.yaml")
    parser.add_argument("--out", default="output-localizadas")
    parser.add_argument("--time-limit", type=float, default=30.0)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    result = run(
        args.presencial_csv,
        input_path=args.input,
        config_path=args.config,
        overrides_path=args.overrides,
        out_dir=args.out,
        time_limit=args.time_limit,
        seed=args.seed,
    )
    _print_summary(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
