"""
Diagnóstico D — Spread actual del ratio y ratio_ajustado.
Script efímero (no commit).
  ratio        = total / avail
  ratio_ajust  = total / (avail * factor)
Histograma entre adjuntos plenos (excluye nuevos integrantes y cap-julio).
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
EXCLUIR_NUEVOS = {'NATALIA GARCIA', 'TOÑO ABENGOECHEA', 'OSCAR DIAZ'}
CAP_JULIO = {'ELENA DIAZ'}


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


def match_name(pool_name, assignment):
    if pool_name in assignment:
        return assignment[pool_name]
    for csv_name, val in assignment.items():
        if csv_name.startswith(pool_name + ' ') or csv_name == pool_name:
            return val
    return 0


def availability(p):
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
    return {e['nombre'].upper().strip(): e.get('factor_carga', 1.0)
            for e in (data.get('nuevos') or [])}


def main():
    pool = parse_pool_extended(XLSX, NUEVOS)
    factors = load_factors(NUEVOS)
    assignment = load_assignment(CSV)

    rows = []
    for p in pool:
        nombre = f"{p.nombre} {p.apellido}".strip().upper()
        avail = availability(p)
        factor = getattr(p, 'factor_carga', factors.get(nombre, 1.0))
        real = match_name(nombre, assignment)
        ratio = round(real / avail, 3) if avail > 0 else 0
        ratio_aj = round(real / (avail * factor), 3) if avail > 0 and factor > 0 else 0
        rows.append({
            'nombre': nombre,
            'avail': avail,
            'factor': factor,
            'real': real,
            'ratio': ratio,
            'ratio_aj': ratio_aj,
        })

    # Full table sorted by ratio_aj descending
    rows_sorted = sorted(rows, key=lambda r: -r['ratio_aj'])
    print(f"\n{'Persona':<35} {'avail':>6} {'factor':>7} {'real':>5} {'ratio':>7} {'ratio_aj':>9}")
    print("-" * 75)
    for r in rows_sorted:
        excl = ' [nuevo]' if r['nombre'] in EXCLUIR_NUEVOS else (
               ' [cap]' if r['nombre'] in CAP_JULIO else '')
        print(
            f"{r['nombre']:<35} {r['avail']:>6} {r['factor']:>7.3f} "
            f"{r['real']:>5} {r['ratio']:>7.3f} {r['ratio_aj']:>9.3f}{excl}"
        )

    # Subsets for spread analysis
    adjuntos_plenos = [
        r for r in rows
        if r['nombre'] not in EXCLUIR_NUEVOS
        and r['nombre'] not in CAP_JULIO
        and r['factor'] == 1.0
        and r['avail'] > 50  # exclude A10 Laura (61 but started Aug)
    ]
    adjuntos_plenos_high_avail = [r for r in adjuntos_plenos if r['avail'] >= 65]
    adjuntos_plenos_mid_avail = [r for r in adjuntos_plenos if 55 <= r['avail'] < 65]
    adjuntos_plenos_low_avail = [r for r in adjuntos_plenos if r['avail'] < 55]

    def stats(label, subset):
        if not subset:
            return
        ratios = [r['ratio'] for r in subset]
        print(f"\n  {label} (n={len(subset)}):")
        print(f"    ratio: min={min(ratios):.3f}  max={max(ratios):.3f}  spread={max(ratios)-min(ratios):.3f}")
        print(f"    mediana: {sorted(ratios)[len(ratios)//2]:.3f}")
        outliers = [r for r in subset if r['ratio'] > 0.17]
        if outliers:
            print(f"    OUTLIERS (ratio>0.17): {[r['nombre'] for r in outliers]}")

    print("\n=== Análisis de spread por ratio (adjuntos plenos, factor=1.0, avail>50) ===")
    stats("Todos los adjuntos plenos", adjuntos_plenos)
    stats("Alta disponibilidad (avail≥65)", adjuntos_plenos_high_avail)
    stats("Media disponibilidad (55≤avail<65)", adjuntos_plenos_mid_avail)
    stats("Baja disponibilidad (avail<55)", adjuntos_plenos_low_avail)

    # Global spread
    all_ratios = [r['ratio'] for r in rows if r['real'] > 0]
    print(f"\n=== Spread global (todos con guardias >0) ===")
    print(f"  ratio: min={min(all_ratios):.3f}  max={max(all_ratios):.3f}  spread={max(all_ratios)-min(all_ratios):.3f}")

    # Feasibility note: how many people have avail < 10 (the hard floor)?
    min_guardia = 9  # el solver está dando mínimo 9 a adjuntos plenos
    print(f"\n=== Factibilidad potencial ===")
    print(f"  Si bajamos Marisol a 9 (reduce +0.73 la cuota actual):")
    marisol = next((r for r in rows if r['nombre'] == 'MARISOL ECHEVERRI'), None)
    if marisol:
        ratio_9 = round(9 / marisol['avail'], 3)
        print(f"    Marisol ratio si 9 guardias: {ratio_9:.3f} (actual {marisol['ratio']:.3f})")
    print(f"  Si bajamos Verónica a 9:")
    veronica = next((r for r in rows if r['nombre'] == 'VERONICA PLANELLES'), None)
    if veronica:
        ratio_9v = round(9 / veronica['avail'], 3)
        print(f"    Verónica ratio si 9 guardias: {ratio_9v:.3f} (actual {veronica['ratio']:.3f})")
    print(f"  Spread_ratio adjuntos plenos si ambas tuvieran 9:")
    if marisol and veronica:
        test_ratios = [r['ratio'] for r in adjuntos_plenos
                       if r['nombre'] not in ('MARISOL ECHEVERRI', 'VERONICA PLANELLES')]
        test_ratios += [round(9/marisol['avail'],3), round(9/veronica['avail'],3)]
        print(f"    min={min(test_ratios):.3f}  max={max(test_ratios):.3f}  spread={max(test_ratios)-min(test_ratios):.3f}")


if __name__ == '__main__':
    main()
