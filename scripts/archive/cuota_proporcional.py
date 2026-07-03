"""
Diagnóstico C — Cuota teórica esperada por persona.
Script efímero (no commit). Compara:
  cuota_esperada = 460 * (avail * factor) / sum(avail_j * factor_j)
con la asignación real del cuadrante 26-may.
"""
import sys
sys.path.insert(0, '.')

from src.parse_excel import parse_pool_extended
import yaml
from datetime import date, timedelta

XLSX = 'input/VACACIONES 2026 PARA GUARDIAS.xlsx'
NUEVOS = 'nuevos-integrantes.yaml'
CSV = 'output-v2/cuadrante-final-por-persona-2026-05-26.csv'

WINDOW_START = date(2026, 7, 1)
WINDOW_DAYS = 92
TOTAL_GUARDIAS = 460  # 92 * 5


def load_assignment(path):
    import csv as csvlib
    result = {}
    with open(path) as f:
        for row in csvlib.reader(f):
            if not row:
                continue
            nombre = row[0].strip().upper()
            vals = [int(v) for v in row[1:] if v.strip() in ('0', '1')]
            result[nombre] = sum(vals)
    return result


def match_name(pool_name: str, assignment: dict) -> int:
    """Match pool canonical name to CSV assignment (handles A1 → 'A1 MIKI VARGAS')."""
    if pool_name in assignment:
        return assignment[pool_name]
    # Prefix match: pool_name is prefix of CSV key
    for csv_name, val in assignment.items():
        if csv_name.startswith(pool_name + ' ') or csv_name == pool_name:
            return val
    return 0


def availability(p) -> int:
    avail = 0
    for i in range(WINDOW_DAYS):
        d = WINDOW_START + timedelta(days=i)
        if d < p.fecha_inicio:
            continue
        if any(r.start <= d <= r.end for r in p.vacaciones):
            continue
        if d in p.dias_comprometidos:
            continue
        avail += 1
    return avail


def load_factors(nuevos_path):
    with open(nuevos_path) as f:
        data = yaml.safe_load(f)
    factors = {}
    for e in (data.get('nuevos') or []):
        nombre = e['nombre'].upper().strip()
        factors[nombre] = e.get('factor_carga', 1.0)
    return factors


def main():
    pool = parse_pool_extended(XLSX, NUEVOS)
    factors = load_factors(NUEVOS)
    assignment = load_assignment(CSV)

    rows = []
    total_peso = 0.0
    for p in pool:
        nombre = f"{p.nombre} {p.apellido}".strip().upper()
        avail = availability(p)
        factor = getattr(p, 'factor_carga', factors.get(nombre, 1.0))
        peso = avail * factor
        real = match_name(nombre, assignment)
        rows.append({'nombre': nombre, 'avail': avail, 'factor': factor,
                     'peso': peso, 'real': real})
        total_peso += peso

    for r in rows:
        r['cuota'] = round(r['peso'] / total_peso * TOTAL_GUARDIAS, 2)
        r['delta'] = round(r['real'] - r['cuota'], 2)

    # Sort by delta descending (most over-assigned first)
    rows.sort(key=lambda r: -r['delta'])

    print(f"\n{'Persona':<35} {'avail':>6} {'factor':>7} {'peso':>7} {'cuota':>7} {'real':>5} {'delta':>7}")
    print("-" * 85)
    for r in rows:
        flag = ' ← SOBRECARGA' if r['delta'] > 1.5 else (' ← subcarga' if r['delta'] < -1.5 else '')
        print(
            f"{r['nombre']:<35} {r['avail']:>6} {r['factor']:>7.3f} "
            f"{r['peso']:>7.1f} {r['cuota']:>7.2f} {r['real']:>5} "
            f"{r['delta']:>+7.2f}{flag}"
        )

    print()
    # Summary: spread_delta
    deltas = [r['delta'] for r in rows]
    print(f"Spread delta (max-min): {max(deltas):.2f} - {min(deltas):.2f} = {max(deltas)-min(deltas):.2f}")
    print(f"Personas con |delta| > 1: {sum(1 for d in deltas if abs(d) > 1)}")
    print(f"Personas con delta > 1.5 (sobrecarga): {sum(1 for d in deltas if d > 1.5)}")
    print(f"Personas con delta < -1.5 (subcarga): {sum(1 for d in deltas if d < -1.5)}")

    # Verify total
    print(f"\nTotal real asignado: {sum(r['real'] for r in rows)}")
    print(f"Total esperado: {TOTAL_GUARDIAS}")


if __name__ == '__main__':
    main()
