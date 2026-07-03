# Diagnóstico Borda — 2026-05-26

Diagnóstico ex-post del cuadrante borrador final (regenerado 13:40).
No modifica `src/`; no regenera cuadrante. Informa la decisión de si ejecutar un `/goal prompt` de equidad proporcional.

---

## A — Bug 4 vs 5 guardias (Natalia)

**Veredicto: documental.** La causa raíz es una desincronización temporal:

| Artefacto | Timestamp | Natalia guardias |
|-----------|-----------|-----------------|
| `reporte-coordinadora-2026-05-26.md` | 13:39 | **4** (stale) |
| `cuadrante-final-2026-05-26.xlsx` | 13:40 | 5 |
| `cuadrante-final-por-persona-2026-05-26.csv` | 13:40 | 5 |
| `reporte-equidad-final-2026-05-26.md` | 13:40 | 5 |

El reporte-coordinadora fue redactado antes de la última regeneración del cuadrante.

**Cifras stale identificadas en coordinadora** (inventario completo):

| Línea | Texto stale | Corrección |
|-------|-------------|-----------|
| 51 | "Hacen seis guardias en lugar de diez" (refiere a los 3 nuevos) | "entre cinco y seis guardias" — Natalia tiene 5, Oscar/Toño tienen 6 |
| 62 | "10 guardias \| 44 personas" | "10 guardias \| 42 personas" |
| 63 | "9 guardias \| Beatriz Castell" | "9 guardias \| A10 Laura, Enrique Madrid" (Beatriz tiene 10 en el cuadrante actual) |
| 65 | "4 guardias \| Natalia García" | "5 guardias \| Natalia García" |
| 97 | Verónica: 15.1, cuatro FdS-calendario | Pedro: 15.7; Verónica tiene 3 FdS, no 4 |
| 98–101 | Top-5 Borda completo stale | Ver tabla D-B abajo |
| 121 | "Natalia García \| 4 guardias, 3 FdS" | "5 guardias, 3 FdS" |

**Bug de pipeline**: NO. Las tres fuentes canónicas (xlsx, csv, equidad) coinciden en 5.

---

## B — Desglose sub-métrico del Top-10 Borda

El índice Borda correcto (fuente: `reporte-equidad-final-2026-05-26.md`) para el Top-10:

| Persona | r_densidad | r_ratio | r_consec | r_fds_tocados | r_prefs | índice |
|---------|------------|---------|----------|---------------|---------|--------|
| PEDRO JOSE MARTINEZ | 20.0 | 13.5 | 25.0 | 19.0 | **1.0** | **15.7** |
| MARISOL ECHEVERRI | 20.0 | **1.0** | 25.0 | 19.0 | 25.5 | **18.1** |
| VERONICA PLANELLES | 20.0 | **2.0** | 25.0 | 19.0 | 25.5 | **18.3** |
| SANDRA VERDEGUER | 20.0 | **3.5** | 25.0 | 19.0 | 25.5 | **18.6** |
| PAULA PEREZ | 20.0 | 13.5 | 25.0 | 19.0 | 25.5 | 20.6 |
| ZAIRA MONZÓ | 20.0 | 13.5 | 25.0 | 19.0 | 25.5 | 20.6 |
| VIRGINIA VILAR | 20.0 | 13.5 | 25.0 | 19.0 | 25.5 | 20.6 |
| EVA ALVAREZ | 20.0 | 13.5 | 25.0 | 19.0 | 25.5 | 20.6 |
| MARGARITA REVELO | 20.0 | 13.5 | 25.0 | 19.0 | 25.5 | 20.6 |
| ROCIO CEJUDO | 20.0 | 13.5 | 25.0 | 19.0 | 25.5 | 20.6 |

**Hallazgo clave**: el índice tiene estructura de un solo driver por persona:
- Pedro #1: **r_prefs=1.0** (única persona con 2 violaciones blandas). Sin esa métrica, tie en 20.6.
- Marisol #2: **r_ratio=1.0** (ratio 0.182, el más alto del pool).
- Verónica #3: **r_ratio=2.0** (ratio 0.169, el segundo).
- Sandra #4: **r_ratio=3.5** (ratio 0.167, tercero/cuarto).
- Posiciones 5–14: empate exacto en 20.6 — density=3, ratio=0.164, consec=0, fds=3, prefs=0 en todos.

El adversario tenía razón: el Borda mezcla señales heterogéneas. El problema real de Marisol y Verónica es el **ratio de carga**, no la densidad o los consecutivos.

---

## C — Cuota proporcional esperada vs real

```
cuota_i = 460 × (avail_i × factor_i) / Σ(avail_j × factor_j)
```

Tabla completa (ordenada por delta descendente):

| Persona | avail | factor | cuota | real | delta |
|---------|-------|--------|-------|------|-------|
| MARISOL ECHEVERRI | 55 | 1.0 | 8.27 | 10 | **+1.73** |
| VERONICA PLANELLES | 59 | 1.0 | 8.87 | 10 | +1.13 |
| CLARA CAMPILLO | 60 | 1.0 | 9.02 | 10 | +0.98 |
| SANDRA VERDEGUER | 60 | 1.0 | 9.02 | 10 | +0.98 |
| [22 personas avail=61] | 61 | 1.0 | 9.17 | 10 | +0.83 |
| [6 personas avail=62] | 62 | 1.0 | 9.32 | 10 | +0.68 |
| ELENA DIAZ (cap) | 31 | 1.0 | 4.66 | 5 | +0.34 |
| AITANA LLUCH | 65 | 1.0 | 9.77 | 10 | +0.23 |
| OSCAR DIAZ | 60 | 0.667 | 6.01 | 6 | -0.01 |
| TOÑO ABENGOECHEA | 61 | 0.667 | 6.11 | 6 | -0.11 |
| ENRIQUE MADRID | 61 | 1.0 | 9.17 | 9 | -0.17 |
| A10 LAURA | 61 | 1.0 | 9.17 | 9 | -0.17 |
| NATALIA GARCIA | 61 | 0.667 | 6.11 | 5 | -1.11 |
| JULIA DIAZ | 76 | 1.0 | 11.42 | 10 | -1.42 |
| JOSE JULIAN BERRUGA | 77 | 1.0 | 11.57 | 10 | **-1.57** |
| CRISTINA CALVO | 77 | 1.0 | 11.57 | 10 | **-1.57** |
| A1–A7 (7 personas) | 77 | 1.0 | 11.57 | 10 | **-1.57** |
| A8 | 92 | 1.0 | 13.83 | 10 | **-3.83** |
| A9 JORGE | 92 | 1.0 | 13.83 | 10 | **-3.83** |

**Conclusiones:**
- **Única sobrecarga >1.5**: Marisol (+1.73). El solver la carga 1.73 guardias más que su cuota proporcional por el efecto M1: iguala totales, no ratios.
- **A1-A7 y J. Berruga/Cristina**: subcargados -1.57 (podrían absorber ~1.5 guardias más c/u proporcionalmente). La M1 los limita a 10 (spread_total ≤ 2).
- **A8/A9**: -3.83 (sin vacaciones, cuota proporcional 13.8 — por diseño se limitan a 10).
- **Natalia**: -1.11. Ligeramente por debajo de su cuota proporcional (6.11), pero no es el caso crítico.

---

## D — Spread actual del ratio

### Tabla global (ratio = total/avail, ratio_aj = total/(avail×factor))

| Cluster | avail | ratio actual | ratio_aj |
|---------|-------|-------------|---------|
| **Marisol** | 55 | **0.182** ← outlier | 0.182 |
| Verónica | 59 | 0.169 | 0.169 |
| Clara, Sandra | 60 | 0.167 | 0.167 |
| 22 personas | 61 | 0.164 ← mediana | 0.164 |
| 6 personas | 62 | 0.161 | 0.161 |
| Elena (cap) | 31 | 0.161 | 0.161 |
| Eva Romero | 64 | 0.156 | 0.156 |
| Aitana | 65 | 0.154 | 0.154 |
| Enrique, A10 | 61 | 0.148 | 0.148 |
| Julia Díaz | 76 | 0.132 | 0.132 |
| A1-A7, Berruga, Cristina | 77 | 0.130 | 0.130 |
| A8, A9 | 92 | 0.109 | 0.109 |

### Métricas de spread

| Conjunto | min ratio | max ratio | spread |
|----------|-----------|-----------|--------|
| Todos los adjuntos plenos (factor=1.0, avail>50, n=44) | 0.109 | 0.182 | **0.073** |
| Media disponibilidad (55≤avail<65, n=31) | 0.148 | 0.182 | **0.034** |
| Alta disponibilidad (avail≥65, n=13) | 0.109 | 0.154 | 0.045 |

**Outlier único**: Marisol (0.182) es la única persona con ratio > 0.17. La siguiente es Verónica (0.169).

### Simulación: ¿qué pasa si Marisol y Verónica tienen 9 guardias?

| Persona | Guardias actuales | Ratio actual | Guardias hipotéticos | Ratio hipotético |
|---------|------------------|--------------|---------------------|-----------------|
| Marisol | 10 | 0.182 | 9 | **0.164** (= mediana) |
| Verónica | 10 | 0.169 | 9 | **0.153** |

Si ambas van a 9, alguien con más disponibilidad (A1-A7, avail=77) podría ir a 11:
- Spread M1 resultante: 11 (máx) − 9 (mín) = **2** (dentro del límite M1 ≤ 2)
- Spread_ratio adjuntos plenos si Marisol+Verónica→9: **0.058** (vs 0.073 actual)

**Factibilidad sin solver**: teóricamente posible. Los hard constraints (vacaciones, gap≥1, D+4, F2, densidad≤3) pueden o no bloquearlo — solo el solver lo sabe.

---

## Decisión propuesta y borrador del /goal prompt

### Análisis de opciones

| Opción | Descripción | Beneficio | Riesgo |
|--------|-------------|-----------|--------|
| **A** | Solo corrección documental coordinadora | Cero riesgo técnico | No toca la inequidad real de Marisol |
| **B** | Nuevo nivel 7: minimizar spread_ratio entre avail>50, factor=1.0 | Reduce spread 0.073→≤0.058; Marisol baja a mediana | Puede romper nivel 6 o ser infeasible |
| **C** | Cuota proporcional dura: \|total_i − cuota_i\| ≤ 1 | Equidad proporcional garantizada | Muy restrictivo; probablemente infeasible con 92 días, 5/día |

**Recomendación**: Opción A + ticket de revisión individual a Marisol (ya contemplado en coordinadora). La inequidad de Marisol (+1.73 sobre cuota) es real pero el solver no puede eliminarla sin comprometer la factibilidad — hay 55 días disponibles para Marisol y el sistema necesita 5/día.

Si se desea explorar la Opción B, el prompt debería ser exactamente:

```
GOAL: añadir nivel 7 al solver: minimizar spread del ratio (total/avail)
entre personas con avail > 50 y factor_carga = 1.0.

CONSTRAINTS que no pueden violarse:
- Niveles 1-6 existentes (spread_FdS≤1, spread_festivos≤1, M1 spread_total≤2,
  B1/B2/F2, densidad_7d≤3, obj5 preferencias blandas actual)
- M1: spread_total ≤ 2 (puede cambiar de ≤2 a ≤3 si el solver lo necesita
  para comprimir ratio — consultar antes de cambiar)

CRITERIO DE ACEPTACIÓN:
- spread_ratio(avail>50, factor=1.0) ≤ 0.058 (si feasible en <300s)
- Marisol ≤ 9 guardias (ratio ≤ 0.164)
- 0 regresiones en tests/ (≥ 321 verde)

ENTREGABLES:
- cuadrante-final-2026-05-27.{xlsx,csv,md}
- reporte-equidad-final-2026-05-27.md con sección "cambio vs borrador 26-may"
- tabla delta persona→guardias antes/después
```

---

## Verificación final

- [x] Bug 4 vs 5: **documental** — cuadrante(13:40) = 5; coordinadora(13:39) = 4 (stale)
- [x] Otras cifras stale en coordinadora: 6 puntos identificados (ver tabla §A)
- [x] Tabla desglose Borda sub-métrico Top-10 generada
- [x] Tabla cuota proporcional esperada vs real para 48 personas
- [x] Spread_ratio_actual cuantificado: 0.073 (adjuntos plenos), outlier único = Marisol (0.182)
- [x] `src/` no modificado
- [x] Cuadrante no regenerado
