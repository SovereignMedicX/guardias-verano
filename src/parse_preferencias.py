"""Parse preferencias.yaml and Google Forms CSV into preference structures.

Two entry points:
  load_preferencias(path)  — reads preferencias.yaml for the solver
  parse_csv_to_yaml(csv_path, output_yaml, pool, cupo_duro, column_map)
                           — ingests Google Forms CSV → preferencias.yaml

Preference schema (per person):
  persona: str (UPPERCASE, single spaces)
  lista:   list of {fecha: date, signo: "+" | "-"}
  cupo_duro: int (first N entries treated as hard constraints)

Soft penalty weights (assigned by position):
  weight(rank) = N_max - rank + 1  where N_max = len(lista), rank 1-indexed.
"""

from __future__ import annotations

import csv
import difflib
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

WINDOW_START = date(2026, 7, 1)
WINDOW_END = date(2026, 9, 30)


def _parse_form_timestamp(ts: str) -> datetime | None:
    """Parse a Google Forms timestamp into a naive datetime for ordering.

    Lexicographic string comparison breaks 12h AM/PM ordering because
    "4:28 p.m." < "8:40 a.m." as strings — that bug silently dropped late
    submissions for users who edited their Forms response in the afternoon.

    Accepted shapes (timezone is ignored — only relative order within one export
    matters):
      "2026/05/22 10:32:00"                      24h
      "2026/05/22 8:40:13 a.\u202fm. EEST"        12h Spanish, real Forms export
      "2026/05/22 4:28:57 p.m."                  12h compact
      "2026/05/22 8:40:13 AM"                    12h English

    Returns None if the string does not match any known shape.
    """
    if not ts:
        return None
    # Normalize unicode whitespace variants (U+202F narrow nbsp, U+00A0 nbsp)
    # that Forms inserts between the hour and "a./p.m." marker.
    s = ts.replace("\u202f", " ").replace("\xa0", " ").strip()
    m = _TS_24H.match(s)
    if m:
        try:
            return datetime.strptime(
                f"{m.group(1)} {m.group(2)}", "%Y/%m/%d %H:%M:%S"
            )
        except ValueError:
            return None
    m = _TS_12H.match(s)
    if m:
        period = m.group(3).upper() + "M"  # "AM" or "PM"
        try:
            return datetime.strptime(
                f"{m.group(1)} {m.group(2)} {period}", "%Y/%m/%d %I:%M:%S %p"
            )
        except ValueError:
            return None
    return None


_TS_24H = re.compile(r"^(\d{4}/\d{1,2}/\d{1,2})\s+(\d{1,2}:\d{2}:\d{2})\s*$")
# 12h: tolerates compact "a.m.", spaced "a. m.", "AM/PM", and any trailing tz.
_TS_12H = re.compile(
    r"^(\d{4}/\d{1,2}/\d{1,2})\s+(\d{1,2}:\d{2}:\d{2})\s+([ap])\.?\s*m\.?",
    re.IGNORECASE,
)

@dataclass
class PrefEntry:
    fecha: date
    signo: str  # "+" or "-"
    duro: bool = False  # True if within cupo_duro threshold


@dataclass
class PersonPrefs:
    persona: str  # normalized UPPERCASE
    lista: list[PrefEntry] = field(default_factory=list)

    @property
    def negativas(self) -> list[PrefEntry]:
        return [e for e in self.lista if e.signo == "-"]

    @property
    def positivas(self) -> list[PrefEntry]:
        return [e for e in self.lista if e.signo == "+"]

    @property
    def duras(self) -> list[PrefEntry]:
        return [e for e in self.lista if e.duro]

    @property
    def blandas(self) -> list[PrefEntry]:
        return [e for e in self.lista if not e.duro]

    def peso(self, entry: PrefEntry) -> int:
        """Decaying weight by list position (1-indexed). Higher rank = lower weight."""
        n = len(self.lista)
        try:
            rank = self.lista.index(entry) + 1
        except ValueError:
            return 1
        return max(1, n - rank + 1)


def _normalize_nombre(val: Any) -> str:
    """Normalize to UPPERCASE, strip leading/trailing whitespace, collapse double spaces."""
    s = str(val).strip().upper()
    return re.sub(r"\s{2,}", " ", s)


def _fold(s: str) -> str:
    """Accent/case-insensitive fold for matching: strip diacritics, uppercase, collapse spaces."""
    s = _normalize_nombre(s)
    decomposed = unicodedata.normalize("NFD", s)
    no_marks = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return no_marks


_SUGGESTION_THRESHOLD = 0.82  # difflib ratio below which we don't suggest a candidate


def _is_token_prefix(a: list[str], b: list[str]) -> bool:
    """True if one token list is a prefix of the other, sharing ≥2 tokens.

    The ≥2 floor prevents a bare first name from matching a multi-token
    canonical (e.g. 'AITOR' should not match 'AITOR GARCIA NAVARRO').
    """
    n = min(len(a), len(b))
    if n < 2:
        return False
    return a[:n] == b[:n]


def match_persona(
    raw: str, pool_nombres: set[str]
) -> tuple[str | None, str | None]:
    """Match a raw user-entered name against the canonical pool.

    Returns (canonical_name, suggestion):
      - (canonical, None)  on a confident match (exact / accent-fold / prefix).
      - (None, suggestion) when no match but a close candidate exists.
      - (None, None)       when no match and no close candidate.

    Matching is accent- and case-insensitive. A name with an extra surname
    (e.g. "MARIA FERNANDEZ LOPEZ" vs canonical "MARIA FERNANDEZ") matches by
    prefix as long as exactly one pool name is a prefix of the input tokens.
    """
    if not pool_nombres:
        return None, None

    folded_input = _fold(raw)
    fold_to_canon = {_fold(p): p for p in pool_nombres}

    # 1. Exact (accent-folded) match.
    if folded_input in fold_to_canon:
        return fold_to_canon[folded_input], None

    # 2. Bidirectional token-prefix match (≥2 shared tokens to avoid first-name
    #    ambiguity). Tolerates an extra surname the user appended OR a second
    #    surname present in the canonical name but omitted by the user.
    input_tokens = folded_input.split()
    prefix_hits = [
        canon
        for folded, canon in fold_to_canon.items()
        if _is_token_prefix(input_tokens, folded.split())
    ]
    if len(prefix_hits) == 1:
        return prefix_hits[0], None

    # 3. No match — suggest the closest candidate above threshold.
    best_ratio = 0.0
    best_canon: str | None = None
    for folded, canon in fold_to_canon.items():
        ratio = difflib.SequenceMatcher(None, folded_input, folded).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_canon = canon

    if best_ratio >= _SUGGESTION_THRESHOLD:
        return None, best_canon
    return None, None


def _parse_fecha(val: Any) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val).strip())


def _in_window(d: date) -> bool:
    return WINDOW_START <= d <= WINDOW_END


def load_preferencias(path: str | Path, cupo_duro: int | None = None) -> list[PersonPrefs]:
    """Load preferencias.yaml → list of PersonPrefs.

    cupo_duro overrides the file-level value if provided.
    Returns empty list if file is missing or empty.
    """
    path = Path(path)
    if not path.exists():
        return []

    with path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if not raw:
        return []

    file_cupo = raw.get("cupo_duro", 0)
    effective_cupo = cupo_duro if cupo_duro is not None else file_cupo

    results: list[PersonPrefs] = []
    for entry in raw.get("preferencias", []) or []:
        persona = _normalize_nombre(entry["persona"])
        lista_raw = entry.get("lista") or []

        entries: list[PrefEntry] = []
        for rank_0, item in enumerate(lista_raw):
            fecha = _parse_fecha(item["fecha"])
            signo = str(item.get("signo", "-")).strip()
            if signo not in ("+", "-"):
                raise ValueError(
                    f"Signo inválido '{signo}' para {persona} en {fecha}. "
                    "Usar '+' (positiva) o '-' (negativa)."
                )
            if not _in_window(fecha):
                raise ValueError(
                    f"Fecha {fecha} fuera de ventana (jul–sep 2026) "
                    f"para persona {persona}."
                )
            duro = rank_0 < effective_cupo
            entries.append(PrefEntry(fecha=fecha, signo=signo, duro=duro))

        results.append(PersonPrefs(persona=persona, lista=entries))

    return results


def validate_preferencias(
    prefs: list[PersonPrefs],
    pool_nombres: set[str],
    blocked_by_person: dict[str, set[date]] | None = None,
) -> list[str]:
    """Validate preferences against the pool and blocked dates.

    Returns a list of warning strings (not errors). Warnings:
    - Persona not in pool.
    - Negativa on a day the person is already blocked (vacation/committed).
    - Positiva on a day the person is blocked.
    - Duplicate fecha entries within the same person's list.
    """
    warnings: list[str] = []
    blocked = blocked_by_person or {}

    for pp in prefs:
        if pool_nombres and pp.persona not in pool_nombres:
            _, suggestion = match_persona(pp.persona, pool_nombres)
            if suggestion:
                warnings.append(
                    f"WARN: '{pp.persona}' no está en el pool. "
                    f"¿Quisiste decir '{suggestion}'? Corregir en preferencias.yaml."
                )
            else:
                warnings.append(
                    f"WARN: '{pp.persona}' no está en el pool. "
                    "Verificar normalización del nombre."
                )

        fechas_seen: set[date] = set()
        person_blocked = blocked.get(pp.persona, set())

        for entry in pp.lista:
            if entry.fecha in fechas_seen:
                warnings.append(
                    f"WARN: {pp.persona} tiene fecha duplicada {entry.fecha}. "
                    "Se conserva la primera aparición."
                )
            fechas_seen.add(entry.fecha)

            if entry.fecha in person_blocked:
                sign_label = "negativa" if entry.signo == "-" else "positiva"
                hard_label = " (DURA)" if entry.duro else " (blanda)"
                warnings.append(
                    f"WARN: {pp.persona} tiene preferencia {sign_label}{hard_label} "
                    f"en {entry.fecha} pero ya está bloqueada ese día "
                    "(vacaciones o día comprometido). Se ignorará en el solver."
                )

    return warnings


def deduplicate_preferencias(prefs: list[PersonPrefs]) -> list[PersonPrefs]:
    """Remove duplicate fecha entries per person, keeping first occurrence."""
    result = []
    for pp in prefs:
        seen: set[date] = set()
        unique: list[PrefEntry] = []
        for entry in pp.lista:
            if entry.fecha not in seen:
                seen.add(entry.fecha)
                unique.append(entry)
        result.append(PersonPrefs(persona=pp.persona, lista=unique))
    return result


def clip_to_cupo(prefs: list[PersonPrefs], cupo_max: int) -> list[PersonPrefs]:
    """Truncate each person's list to cupo_max entries (keeps highest-priority first)."""
    result = []
    for pp in prefs:
        clipped = pp.lista[:cupo_max]
        result.append(PersonPrefs(persona=pp.persona, lista=clipped))
    return result


# ---------------------------------------------------------------------------
# Google Forms CSV ingestion
# ---------------------------------------------------------------------------

# Default column names produced by Google Forms (Spanish labels used in the form design).
# Override via column_map if the form uses different headers.
#
# Two CSV layouts are supported and auto-detected:
#   - long: one row per preference. Columns "Fecha" / "Tipo de preferencia".
#   - wide: one row per person with 10 fixed blocks. Columns "Fecha 1".."Fecha 10"
#     and "Tipo 1".."Tipo 10". This is the layout produced by the fixed-block form
#     design (the section-loop design was abandoned: Forms overwrites repeated
#     question fields within a single submission, keeping only the last value).
DEFAULT_COLUMN_MAP = {
    "nombre": "Nombre completo",
    "fecha": "Fecha",
    "signo": "Tipo de preferencia",
    "signo_positiva_value": "Sí quiero guardia ese día",
    "signo_negativa_value": "Prefiero NO tener guardia ese día",
    "timestamp": "Marca temporal",
}


def _strip_block_index(label: str) -> str:
    """Strip a trailing ' N' block index so 'Fecha 3' and 'Fecha' both match 'Fecha'."""
    return re.sub(r"\s+\d+$", "", label.strip())


def _detect_wide_blocks(header: list[str], col: dict[str, str]) -> list[tuple[int, int]]:
    """Detect wide layout positionally; return [(fecha_idx, signo_idx), ...] per block.

    Google Forms exports one column per question. With 10 fixed (Fecha, Tipo)
    blocks it emits the SAME header text 10 times ('Fecha', 'Tipo de
    preferencia', ...) — or, if the form numbers them, 'Fecha 1'..'Fecha 10'.
    Either way we locate blocks by scanning the header for Fecha columns each
    immediately (allowing an intervening 'Tipo' column) paired with a Tipo
    column. Reading positionally is required because csv.DictReader collapses
    duplicate header names, keeping only the last value.

    Returns an empty list for long-format CSVs (a single Fecha/Tipo pair is
    treated as long, handled by the row-per-preference path).
    """
    fecha_label = col["fecha"]
    signo_label = col["signo"]

    fecha_cols = [i for i, h in enumerate(header) if _strip_block_index(h) == fecha_label]
    signo_cols = [i for i, h in enumerate(header) if _strip_block_index(h) == signo_label]

    # Long format: exactly one of each (the original one-row-per-preference CSV).
    if len(fecha_cols) <= 1 and len(signo_cols) <= 1:
        return []

    # Pair each Fecha column with the next Tipo column appearing after it.
    blocks: list[tuple[int, int]] = []
    signo_iter = iter(signo_cols)
    next_signo = next(signo_iter, None)
    for f_idx in fecha_cols:
        while next_signo is not None and next_signo < f_idx:
            next_signo = next(signo_iter, None)
        if next_signo is None:
            break
        blocks.append((f_idx, next_signo))
        next_signo = next(signo_iter, None)
    return blocks


def _iter_pref_rows(rows, col, blocks, nombre_idx, ts_idx):
    """Yield (row_label, row_num, raw_nombre, raw_fecha, raw_signo, raw_ts) per preference.

    Long layout (blocks == []): one tuple per CSV data row, reading the single
    Fecha/Tipo columns by index.
    Wide layout: each data row is one person; emit one tuple per block in column
    order, so block position doubles as priority rank.

    row_num is the 1-indexed CSV row (header = 1, first data row = 2). It is a
    chronological fallback when timestamp parsing is unreliable.
    """
    def cell(row, idx):
        return (row[idx].strip() if idx is not None and idx < len(row) else "")

    for row_num, row in enumerate(rows, start=2):
        raw_nombre = cell(row, nombre_idx)
        raw_ts = cell(row, ts_idx)
        if not blocks:
            f_idx = col["_long_fecha_idx"]
            s_idx = col["_long_signo_idx"]
            yield (
                f"fila {row_num}", row_num,
                raw_nombre, cell(row, f_idx), cell(row, s_idx), raw_ts,
            )
        else:
            for b, (f_idx, s_idx) in enumerate(blocks, start=1):
                yield (
                    f"fila {row_num} bloque {b}", row_num,
                    raw_nombre,
                    cell(row, f_idx),
                    cell(row, s_idx),
                    raw_ts,
                )


def parse_csv_to_yaml(
    csv_path: str | Path,
    output_yaml: str | Path,
    pool_nombres: set[str] | None = None,
    cupo_duro: int = 3,
    cupo_max: int | None = None,
    column_map: dict[str, str] | None = None,
    aliases: dict[str, str] | None = None,
    warn_stream=None,
) -> list[PersonPrefs]:
    """Parse Google Forms CSV export → preferencias.yaml.

    Each row in the CSV represents one preference entry (one date + signo per row).
    Multiple rows for the same person are merged into a single PersonPrefs, preserving
    insertion order (= priority order from form submission order).

    Args:
        csv_path:    Path to the CSV file exported from Google Forms.
        output_yaml: Where to write the resulting preferencias.yaml.
        pool_nombres: Set of canonical UPPERCASE names from the pool. Used for validation.
        cupo_duro:   First N entries per person become hard constraints.
        cupo_max:    Maximum entries per person. If None, no truncation.
        column_map:  Override default CSV column names.
        aliases:     Map from normalized alias → canonical pool name.
                     Applied before match_persona; useful for A1-A7 placeholders
                     and name variants not caught by fuzzy matching.
        warn_stream: File-like object for warnings (default: sys.stderr).

    Returns:
        List of PersonPrefs (also written to output_yaml).
    """
    if warn_stream is None:
        warn_stream = sys.stderr

    col = {**DEFAULT_COLUMN_MAP, **(column_map or {})}
    # Build fold→canonical alias lookup (accent-insensitive keys)
    alias_map: dict[str, str] = {_fold(k): v for k, v in (aliases or {}).items()}

    # Each person maps to the entries of their LATEST submission. A later
    # submission (edit/resend) fully REPLACES the earlier one, matching the
    # Google Forms "edit your response" flow we designed for.
    #
    # A "new submission" is detected by a different raw_ts string than the one
    # we last saw for that person (long format: all rows of one submission share
    # a ts; wide format: one row = one submission). For chronological ORDER we
    # parse ts → datetime — string comparison breaks Spanish 12h AM/PM. If parse
    # fails we fall back to row order (Forms appends, so document order is
    # chronological order in practice).
    by_person: dict[str, list[tuple[date, str]]] = {}
    last_ts: dict[str, str] = {}
    last_row: dict[str, int] = {}

    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))

    if not rows:
        _write_yaml([], output_yaml, cupo_duro)
        return []

    header = rows[0]
    data_rows = rows[1:]

    def _find_col(label: str) -> int | None:
        for i, h in enumerate(header):
            if h.strip() == label:
                return i
        return None

    nombre_idx = _find_col(col["nombre"])
    ts_idx = _find_col(col["timestamp"])
    blocks = _detect_wide_blocks(header, col)

    if blocks:
        print(
            f"INFO: CSV en formato wide ({len(blocks)} bloques por persona). "
            "Leyendo por posición; despivotando una preferencia por bloque.",
            file=warn_stream,
        )
    else:
        col["_long_fecha_idx"] = _find_col(col["fecha"])
        col["_long_signo_idx"] = _find_col(col["signo"])

    pos_val = col["signo_positiva_value"]
    neg_val = col["signo_negativa_value"]

    for row_label, row_num, raw_nombre, raw_fecha, raw_signo, raw_ts in _iter_pref_rows(
        data_rows, col, blocks, nombre_idx, ts_idx
    ):
        if not raw_nombre or not raw_fecha or not raw_signo:
            # Wide format: empty blocks are expected (cupo < 10); skip silently.
            if blocks and not raw_fecha and not raw_signo:
                continue
            print(
                f"WARN {row_label}: campo vacío (nombre={raw_nombre!r}, "
                f"fecha={raw_fecha!r}, signo={raw_signo!r}). Saltando.",
                file=warn_stream,
            )
            continue

        persona = _normalize_nombre(raw_nombre)
        # Apply explicit alias before fuzzy matching
        if alias_map and _fold(persona) in alias_map:
            persona = alias_map[_fold(persona)]
        elif pool_nombres:
            canon, _ = match_persona(persona, pool_nombres)
            if canon:
                persona = canon

        # Latest submission wins: detect a different submission by ts inequality.
        # Compare order via parsed datetimes (handles Spanish 12h AM/PM) with
        # row-order fallback when parsing fails.
        if raw_ts and persona in last_ts and raw_ts != last_ts[persona]:
            cur_dt = _parse_form_timestamp(raw_ts)
            prev_dt = _parse_form_timestamp(last_ts[persona])
            if cur_dt is not None and prev_dt is not None:
                is_newer = cur_dt > prev_dt
            else:
                is_newer = row_num > last_row[persona]
            if is_newer:
                by_person.pop(persona, None)
                last_ts[persona] = raw_ts
                last_row[persona] = row_num
            else:
                continue  # older submission after a newer one — ignore
        elif raw_ts and persona not in last_ts:
            last_ts[persona] = raw_ts
            last_row[persona] = row_num

        try:
            fecha = _parse_fecha(raw_fecha)
        except (ValueError, TypeError):
            print(
                f"WARN {row_label}: fecha inválida '{raw_fecha}' "
                f"para {persona}. Saltando.",
                file=warn_stream,
            )
            continue

        if not _in_window(fecha):
            print(
                f"WARN {row_label}: fecha {fecha} fuera de ventana "
                f"(jul–sep 2026) para {persona}. Saltando.",
                file=warn_stream,
            )
            continue

        if raw_signo == pos_val:
            signo = "+"
        elif raw_signo == neg_val:
            signo = "-"
        else:
            print(
                f"WARN {row_label}: signo desconocido '{raw_signo}' "
                f"para {persona}. Saltando.",
                file=warn_stream,
            )
            continue

        by_person.setdefault(persona, []).append((fecha, signo))

    # Build PersonPrefs (no cupo_duro yet; applied after dedup)
    raw_prefs: list[PersonPrefs] = []
    for persona, entries in by_person.items():
        lista = [PrefEntry(fecha=f, signo=s, duro=False) for f, s in entries]
        raw_prefs.append(PersonPrefs(persona=persona, lista=lista))

    # Dedup (keep first occurrence per fecha)
    raw_prefs = deduplicate_preferencias(raw_prefs)

    # Clip to cupo_max if specified
    if cupo_max is not None:
        raw_prefs = clip_to_cupo(raw_prefs, cupo_max)

    # Apply cupo_duro flag
    for pp in raw_prefs:
        for rank_0, entry in enumerate(pp.lista):
            entry.duro = rank_0 < cupo_duro

    # Validate against pool
    warnings = validate_preferencias(raw_prefs, pool_nombres or set())
    for w in warnings:
        print(w, file=warn_stream)

    # Serialize to YAML
    _write_yaml(raw_prefs, output_yaml, cupo_duro)

    return raw_prefs


def _write_yaml(prefs: list[PersonPrefs], path: str | Path, cupo_duro: int) -> None:
    """Write preferencias.yaml from a list of PersonPrefs."""
    lines = [
        "# preferencias.yaml — generado por src/parse_preferencias.py",
        f"cupo_duro: {cupo_duro}",
        "",
        "preferencias:",
    ]
    if not prefs:
        lines[-1] = "preferencias: []"
    else:
        for pp in prefs:
            lines.append(f'  - persona: "{pp.persona}"')
            lines.append("    lista:")
            for entry in pp.lista:
                lines.append(
                    f'      - {{ fecha: "{entry.fecha.isoformat()}", signo: "{entry.signo}" }}'
                )

    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_pool_nombres(excel_path: str, nuevos_path: str | None) -> set[str]:
    """Build the canonical name set (UPPERCASE) from the extended pool."""
    from src.parse_excel import parse_pool_extended

    nuevos = nuevos_path if (nuevos_path and Path(nuevos_path).exists()) else None
    pool = parse_pool_extended(excel_path, nuevos)
    return {_normalize_nombre(f"{p.nombre} {p.apellido}") for p in pool}


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser(
        description="Ingesta de preferencias de Google Forms (CSV) → preferencias.yaml"
    )
    ap.add_argument("--csv", required=True, help="CSV exportado de Google Forms")
    ap.add_argument("--output", default="preferencias.yaml", help="YAML de salida")
    ap.add_argument("--cupo-duro", type=int, default=5, help="Primeros N ítems duros")
    ap.add_argument("--cupo-max", type=int, default=10, help="Máximo de ítems por persona")
    ap.add_argument(
        "--pool",
        default="input/VACACIONES 2026 PARA GUARDIAS.xlsx",
        help="Excel para validar nombres contra el pool",
    )
    ap.add_argument(
        "--nuevos",
        default="nuevos-integrantes.yaml",
        help="YAML de nuevos integrantes (se ignora si no existe)",
    )
    ap.add_argument(
        "--aliases",
        default="aliases.yaml",
        help="YAML con mapa alias→nombre_canónico (se ignora si no existe)",
    )
    args = ap.parse_args()

    pool_nombres: set[str] = set()
    if args.pool and Path(args.pool).exists():
        pool_nombres = _build_pool_nombres(args.pool, args.nuevos)
    else:
        print(
            f"WARN: pool '{args.pool}' no encontrado; "
            "los nombres NO se validan contra el pool.",
            file=sys.stderr,
        )

    aliases: dict[str, str] = {}
    if args.aliases and Path(args.aliases).exists():
        with open(args.aliases, encoding="utf-8") as f:
            aliases = yaml.safe_load(f) or {}
    elif args.aliases and args.aliases != "aliases.yaml":
        print(f"WARN: aliases '{args.aliases}' no encontrado.", file=sys.stderr)

    prefs = parse_csv_to_yaml(
        args.csv,
        args.output,
        pool_nombres=pool_nombres or None,
        cupo_duro=args.cupo_duro,
        cupo_max=args.cupo_max,
        aliases=aliases or None,
    )

    total = sum(len(p.lista) for p in prefs)
    print(
        f"OK: {len(prefs)} personas, {total} preferencias → {args.output}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
