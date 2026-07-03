"""Parse overrides.yaml into a dict consumed by build_model()."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import yaml

from src.parse_excel import DateRange


def load_overrides(path: str | Path) -> dict[str, Any]:
    """Return parsed overrides dict with keys 'pin', 'forbid', 'caps_mensuales',
    'vacaciones_override', 'total_target', 'notes'.

    Each pin/forbid entry has 'persona' (str) and 'fecha' (date).
    Each caps_mensuales entry has 'persona' (str), 'mes' (int 1-12), 'max' (int).
    Each vacaciones_override entry has 'persona' (str) and 'vacaciones' (list[DateRange]);
    reemplaza por completo Person.vacaciones para esa persona (lista vacía → sin vacaciones).
    Each total_target entry has 'persona' (str) and 'total' (int); forces sum(x[i,*]) == total.
    Returns empty structure if file doesn't exist or is empty.
    """
    path = Path(path)
    if not path.exists():
        return {"pin": [], "forbid": [], "caps_mensuales": [], "vacaciones_override": [], "total_target": [], "notes": []}

    with path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if not raw:
        return {"pin": [], "forbid": [], "caps_mensuales": [], "vacaciones_override": [], "total_target": [], "notes": []}

    result: dict[str, Any] = {
        "pin": [],
        "forbid": [],
        "caps_mensuales": [],
        "vacaciones_override": [],
        "total_target": [],
        "notes": raw.get("notes", []),
    }

    for entry in raw.get("pin", []):
        result["pin"].append({
            "persona": str(entry["persona"]).strip().upper(),
            "fecha": _parse_fecha(entry["fecha"]),
        })

    for entry in raw.get("forbid", []):
        result["forbid"].append({
            "persona": str(entry["persona"]).strip().upper(),
            "fecha": _parse_fecha(entry["fecha"]),
        })

    for entry in raw.get("caps_mensuales", []):
        result["caps_mensuales"].append({
            "persona": str(entry["persona"]).strip().upper(),
            "mes": int(entry["mes"]),
            "max": int(entry["max"]),
        })

    for entry in raw.get("vacaciones_override", []):
        ranges = [
            DateRange(start=_parse_fecha(vac["start"]), end=_parse_fecha(vac["end"]))
            for vac in entry.get("vacaciones", [])
        ]
        result["vacaciones_override"].append({
            "persona": str(entry["persona"]).strip().upper(),
            "vacaciones": ranges,
        })

    for entry in raw.get("total_target", []):
        if "persona" not in entry or "total" not in entry:
            raise ValueError(f"total_target entry missing 'persona' or 'total': {entry}")
        result["total_target"].append({
            "persona": str(entry["persona"]).strip().upper(),
            "total": int(entry["total"]),
        })

    return result


def _parse_fecha(val: Any) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val))
