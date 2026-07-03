"""Display-name layer: maps internal IDs (A1-A8) to real names for output.

The solver, tests, overrides.yaml and preferencias.yaml all work with the
canonical IDs from parse_excel. This module is consumed only at render time
(cuadrante xlsx/csv, equity report, bienestar/F2/prefs/hardness sections).

Format: for placeholder IDs that match the alias pattern (A followed by digits)
and have a name in display_names.yaml, the render prefixes the code:
    "A1" → "A1 MIKI VARGAS"
For other IDs (full names) the rendering is unchanged.

Usage:
    from src.display import display_name
    rendered = display_name("A1")  # → "A1 MIKI VARGAS"
    rendered = display_name("PEDRO JOSE MARTINEZ")  # → unchanged

The map is loaded once and cached.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

_DEFAULT_PATH = Path(__file__).resolve().parent.parent / "display_names.yaml"
_ALIAS_PATTERN = re.compile(r"^A\d+$")


@lru_cache(maxsize=1)
def _load_map(path_str: str = "") -> dict[str, str]:
    path = Path(path_str) if path_str else _DEFAULT_PATH
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(data.get("display_names", {}))


def display_name(internal: str, path: str | Path | None = None) -> str:
    """Return the display name for an internal ID, or the ID itself if absent.

    For aspirant placeholders (A1, A2, ...) with a mapped real name, returns
    "<ID> <NAME>" (code first). For unmapped IDs or full names, returns the
    input unchanged.
    """
    path_str = str(path) if path else ""
    mapped = _load_map(path_str).get(internal)
    if mapped is None:
        return internal
    if _ALIAS_PATTERN.match(internal):
        return f"{internal} {mapped}"
    return mapped


def reset_cache() -> None:
    """Clear the cache (useful in tests that mutate the file)."""
    _load_map.cache_clear()
