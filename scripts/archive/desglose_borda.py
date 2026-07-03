"""
Diagnóstico B — Desglose por sub-métrica del Top-10 Borda.
Script efímero (no commit). Parsea la tabla de dureza del reporte-equidad
y re-computa los Borda ranks por sub-métrica para exponer la estructura
del índice compuesto.
"""
import re
import sys

EQUIDAD_MD = 'output-v2/reporte-equidad-final-2026-05-26.md'


def borda_ranks(values: list[float], descending: bool = True) -> list[float]:
    """Averaged (tied) Borda ranks. Rank 1 = most burdened."""
    sorted_vals = sorted(values, reverse=descending)
    ranks = []
    for v in values:
        positions = [i + 1 for i, sv in enumerate(sorted_vals) if sv == v]
        ranks.append(sum(positions) / len(positions))
    return ranks


def parse_borda_table(path: str) -> list[dict]:
    rows = []
    in_table = False
    with open(path) as f:
        for line in f:
            line = line.rstrip()
            if '| Persona | Densidad 7d |' in line:
                in_table = True
                continue
            if in_table and line.startswith('|---'):
                continue
            if in_table and line.startswith('|'):
                parts = [p.strip() for p in line.split('|')[1:-1]]
                if len(parts) >= 6:
                    try:
                        rows.append({
                            'persona': parts[0],
                            'densidad': int(parts[1]),
                            'ratio': float(parts[2]),
                            'consec': int(parts[3]),
                            'fds_tocados': int(parts[4]),
                            'prefs': int(parts[5]),
                            'indice_orig': float(parts[6]) if len(parts) > 6 else None,
                        })
                    except ValueError:
                        pass
            elif in_table and not line.startswith('|'):
                break
    return rows


def main():
    rows = parse_borda_table(EQUIDAD_MD)
    n = len(rows)
    print(f"Personas parseadas: {n}")

    metrics = ['densidad', 'ratio', 'consec', 'fds_tocados', 'prefs']
    for m in metrics:
        vals = [r[m] for r in rows]
        ranks = borda_ranks(vals, descending=True)
        for r, rank in zip(rows, ranks):
            r[f'rank_{m}'] = rank

    for r in rows:
        r['indice_recalc'] = round(
            sum(r[f'rank_{m}'] for m in metrics) / len(metrics), 1
        )

    rows.sort(key=lambda r: r['indice_recalc'])

    # Header
    print()
    print(f"{'Persona':<35} {'r_den':>5} {'r_rat':>6} {'r_con':>5} {'r_fds':>5} {'r_pre':>5} | {'índice':>7}  raw: den rat con fds pre")
    print("-" * 105)
    for r in rows[:15]:
        print(
            f"{r['persona']:<35} "
            f"{r['rank_densidad']:>5.1f} "
            f"{r['rank_ratio']:>6.1f} "
            f"{r['rank_consec']:>5.1f} "
            f"{r['rank_fds_tocados']:>5.1f} "
            f"{r['rank_prefs']:>5.1f} | "
            f"{r['indice_recalc']:>7.1f}  "
            f"raw: {r['densidad']} {r['ratio']:.3f} {r['consec']} {r['fds_tocados']} {r['prefs']}"
        )

    print()
    print("=== Índice original (reporte-equidad) vs recalculado ===")
    print(f"{'Persona':<35} {'orig':>7} {'recalc':>8}")
    print("-" * 55)
    for r in rows[:15]:
        diff = '' if r['indice_orig'] is None else f"  Δ={r['indice_recalc']-r['indice_orig']:+.1f}"
        print(f"{r['persona']:<35} {str(r['indice_orig']):>7} {r['indice_recalc']:>8.1f}{diff}")


if __name__ == '__main__':
    main()
