# Reporte de Equidad — Cuadrante Guardias Verano 2026

Generado: 2026-05-28  |  Ventana: 1-jul a 30-sep 2026 (92 días)  |  Cobertura: 5 personas/día

## Carga por persona

| Persona | Total | FdS | Festivos | Disponibles | Ratio |
|---------|------:|----:|---------:|------------:|------:|
| A1 MIKI VARGAS | 11 | 3 | 0 | 77 | 0.143 |
| A10 LAURA | 10 | 3 | 0 | 61 | 0.164 |
| A2 CELI JULIA ROMERO | 10 | 3 | 0 | 77 | 0.130 |
| A3 JUAN FRANCISCO TIRADOS | 11 | 3 | 0 | 77 | 0.143 |
| A4 ALICIA DÍAZ | 11 | 3 | 0 | 77 | 0.143 |
| A5 JOHNNY FERNÁNDEZ | 11 | 3 | 0 | 77 | 0.143 |
| A6 ADRIÁN HERNÁNDEZ | 11 | 3 | 0 | 77 | 0.143 |
| A7 MARÍA BLESA | 11 | 3 | 0 | 77 | 0.143 |
| A8 | 10 | 3 | 1 | 92 | 0.109 |
| A9 JORGE | 10 | 3 | 0 | 92 | 0.109 |
| AITANA LLUCH | 10 | 2 | 0 | 65 | 0.154 |
| AITOR GARCIA NAVARRO | 10 | 3 | 0 | 62 | 0.161 |
| ALEJANDRO MADRID | 7 | 3 | 0 | 44 | 0.159 |
| AMPARO BELLTALL | 10 | 2 | 0 | 62 | 0.161 |
| ANTONIO GOMEZ CAMPINS | 10 | 2 | 1 | 61 | 0.164 |
| BEATRIZ CASTELL | 10 | 3 | 0 | 61 | 0.164 |
| CARLOS DOCAMPO | 10 | 3 | 1 | 62 | 0.161 |
| CLARA CAMPILLO | 9 | 3 | 0 | 60 | 0.150 |
| CRISTINA CALVO | 10 | 3 | 0 | 77 | 0.130 |
| DANIEL MARTINEZ | 10 | 3 | 0 | 62 | 0.161 |
| ELENA DIAZ | 5 | 2 | 0 | 31 | 0.161 |
| ENRIQUE MADRID | 10 | 3 | 0 | 61 | 0.164 |
| EVA ALVAREZ | 9 | 3 | 0 | 61 | 0.148 |
| EVA ROMERO | 8 | 3 | 0 | 64 | 0.125 |
| GUIDO MAZZINARI | 10 | 3 | 0 | 61 | 0.164 |
| JAVIER TEVAR | 9 | 3 | 1 | 62 | 0.145 |
| JOSE DANIEL ROMERO | 10 | 3 | 0 | 61 | 0.164 |
| JOSE JULIAN BERRUGA | 10 | 2 | 0 | 77 | 0.130 |
| JULIA DIAZ | 10 | 2 | 0 | 76 | 0.132 |
| LAURA BRUNO | 10 | 2 | 0 | 61 | 0.164 |
| MARGARITA REVELO | 10 | 2 | 0 | 61 | 0.164 |
| MARIA FERNANDEZ | 10 | 3 | 0 | 61 | 0.164 |
| MARISOL ECHEVERRI | 9 | 3 | 0 | 55 | 0.164 |
| NATALIA GARCIA | 7 | 3 | 0 | 61 | 0.115 |
| OSCAR DIAZ | 7 | 2 | 0 | 60 | 0.117 |
| PAULA PEREZ | 8 | 3 | 0 | 61 | 0.131 |
| PEDRO CANALES | 10 | 3 | 0 | 62 | 0.161 |
| PEDRO JOSE MARTINEZ | 10 | 3 | 0 | 61 | 0.164 |
| RAQUEL SANCHIS | 10 | 3 | 1 | 76 | 0.132 |
| REBECA NOGUERO | 10 | 2 | 0 | 61 | 0.164 |
| ROCIO CEJUDO | 10 | 2 | 0 | 61 | 0.164 |
| RUTH ROBLEDO | 10 | 3 | 0 | 61 | 0.164 |
| SANDRA VERDEGUER | 10 | 2 | 0 | 60 | 0.167 |
| TOÑO ABENGOECHEA | 7 | 2 | 0 | 61 | 0.115 |
| VALENTIN ARANA | 10 | 3 | 0 | 61 | 0.164 |
| VERONICA PLANELLES | 9 | 2 | 0 | 59 | 0.153 |
| VIRGINIA VILAR | 10 | 3 | 0 | 61 | 0.164 |
| ZAIRA MONZÓ | 10 | 3 | 0 | 61 | 0.164 |

## Resumen estadístico

| Métrica | Mín | Máx | Spread (max-min) | SD |
|---------|----:|----:|----------------:|---:|
| Total guardias | 5 | 11 | 6 | 1.23 |
| Fines de semana | 2 | 3 | 1 | 0.46 |
| Festivos | 0 | 1 | 1 | 0.31 |
| Ratio guardias/disponibles | 0.109 | 0.167 | 0.058 | 0.018 |

## Notas

- **Spread** = max − min. Objetivo: spread FdS ≤ 2, spread festivos ≤ 1.
- **Ratio** = guardias asignadas / días disponibles en ventana. Normaliza por vacaciones individuales; cuanto más cercano entre personas, más justo.
- **Disponibles** = días de ventana (92) − días de vacaciones − días comprometidos − días antes de fecha de incorporación.

---
_Cuadrante generado con solver CP-SAT (OR-Tools). Reproducible con semilla fija._
---

## Bienestar de fin de semana (variante v2)

Esta variante añade un 4º nivel lexicográfico de optimización tras fijar los spreads de equidad: minimiza los **fines de semana-calendario tocados por persona** (B1) y penaliza los fines de semana consecutivos con guardia (B2). La equidad de recuento (spread FdS/festivos/total = 1) es idéntica a la v1.

### Resultado

| Métrica | Valor |
|---------|------:|
| Fins-calendario en ventana (jul–sep 2026) | 13 |
| Fins tocados (total 48 personas) | 135 |
| Media fins tocados por persona | 2.81 de 13 |
| Fins consecutivos con guardia | 2 |
| Objetivo bienestar (3·fins + 1·consec) | 407 |

**Distribución fins tocados por persona:**

| Persona | Fins tocados | Consec. |
|---------|-------------:|--------:|
| A7 MARÍA BLESA | 4 | 0 |
| CARLOS DOCAMPO | 4 | 0 |
| DANIEL MARTINEZ | 4 | 0 |
| ENRIQUE MADRID | 4 | 0 |
| MARIA FERNANDEZ | 4 | 0 |
| ALEJANDRO MADRID | 3 | 1 |
| A1 MIKI VARGAS | 3 | 0 |
| A10 LAURA | 3 | 0 |
| A2 CELI JULIA ROMERO | 3 | 0 |
| A3 JUAN FRANCISCO TIRADOS | 3 | 0 |
| A4 ALICIA DÍAZ | 3 | 0 |
| A5 JOHNNY FERNÁNDEZ | 3 | 0 |
| A6 ADRIÁN HERNÁNDEZ | 3 | 0 |
| A8 | 3 | 0 |
| A9 JORGE | 3 | 0 |
| AITOR GARCIA NAVARRO | 3 | 0 |
| BEATRIZ CASTELL | 3 | 0 |
| CLARA CAMPILLO | 3 | 0 |
| CRISTINA CALVO | 3 | 0 |
| EVA ALVAREZ | 3 | 0 |
| EVA ROMERO | 3 | 0 |
| GUIDO MAZZINARI | 3 | 0 |
| JAVIER TEVAR | 3 | 0 |
| JOSE DANIEL ROMERO | 3 | 0 |
| MARISOL ECHEVERRI | 3 | 0 |
| NATALIA GARCIA | 3 | 0 |
| PAULA PEREZ | 3 | 0 |
| PEDRO CANALES | 3 | 0 |
| PEDRO JOSE MARTINEZ | 3 | 0 |
| RAQUEL SANCHIS | 3 | 0 |
| RUTH ROBLEDO | 3 | 0 |
| VALENTIN ARANA | 3 | 0 |
| VIRGINIA VILAR | 3 | 0 |
| ZAIRA MONZÓ | 3 | 0 |
| ANTONIO GOMEZ CAMPINS | 2 | 1 |
| Resto (13 personas) | 2 | 0 |

### Preferencias activas

- **B1 — Concentrar fins** (fins-calendario distintos con guardia): activo, peso 3
- **B2 — Evitar fins consecutivos**: activo, peso 1

---

## Preferencia F2 — Fin de semana libre tras vacación que termina en viernes

**Regla:** si las vacaciones de una persona terminan en viernes, los sábado y domingo siguientes quedan protegidos (guardia = 0, restricción dura). Razón: sería injusto que alguien que regresa de vacaciones ese fin de semana deba trabajar inmediatamente.

**Beneficiarios:**

| Persona | Fin vacación | Fin de semana protegido |
|---------|-------------|------------------------|
| ANTONIO GOMEZ CAMPINS | vie 31-jul | sáb 1-ago + dom 2-ago |
| CLARA CAMPILLO | vie 31-jul | sáb 1-ago + dom 2-ago |
| JULIA DIAZ | vie 31-jul | sáb 1-ago + dom 2-ago |
| OSCAR DIAZ | vie 31-jul | sáb 1-ago + dom 2-ago |
| PEDRO JOSE MARTINEZ | vie 31-jul | sáb 1-ago + dom 2-ago |
| RAQUEL SANCHIS | vie 31-jul | sáb 1-ago + dom 2-ago |
| SANDRA VERDEGUER | vie 31-jul | sáb 1-ago + dom 2-ago |

**Exclusión — A10 LAURA:** aunque su placeholder de vacaciones termina también el 31-jul, su fecha de incorporación es el 1-ago. El criterio de exclusión es `(fin_vacación + 1) ≤ fecha_incorporación`: su ausencia previa no es descanso ganado en el periodo, sino pre-incorporación. F2 no aplica y puede trabajar con normalidad el finde 1-2 ago.

---

## Auditoría de patrón de fin de semana (post-solve)

Regla emergente del bienestar: si una persona hace guardia un **domingo**, debería hacer también el **viernes previo** del mismo fin de semana-calendario (V-S-D), para concentrar el desgaste en un solo finde en lugar de esparcirlo. No es una restricción dura del modelo: emerge de B1 + el gap mínimo. Esta auditoría la verifica para que ningún cambio futuro (desactivar B1, cargar preferencias reales, overrides manuales) la rompa en silencio. Un viernes bloqueado por vacaciones no cuenta como violación: si no podía emparejarse, no hay injusticia.

| Comprobación | Casos |
|--------------|------:|
| Domingos con guardia sin el viernes previo (disponible) | 5 |
| Viernes con guardia como único día de un finde libre | 5 |

**Domingos sin viernes previo:**

| Persona | Domingo |
|---------|---------|
| A7 MARÍA BLESA | 2026-08-09 |
| ALEJANDRO MADRID | 2026-09-06 |
| DANIEL MARTINEZ | 2026-07-05 |
| PEDRO CANALES | 2026-07-26 |
| ZAIRA MONZÓ | 2026-07-26 |

**Viernes sueltos (único día del finde):**

| Persona | Viernes |
|---------|---------|
| A7 MARÍA BLESA | 2026-09-04 |
| CARLOS DOCAMPO | 2026-07-24 |
| DANIEL MARTINEZ | 2026-08-07 |
| ENRIQUE MADRID | 2026-07-03 |
| MARIA FERNANDEZ | 2026-07-24 |


---

## Preferencias individuales (v2.1)

Cada persona puede indicar días preferidos (positivas) o no preferidos (negativas). Los primeros N del cupo duro se aplican como restricciones duras; el resto entra como objetivo blando del nivel 5.

### Tasa de satisfacción por persona

| Persona | Duros | Blandas | Cumplidas | Tasa |
|---------|------:|--------:|----------:|-----:|
| PEDRO JOSE MARTINEZ | 5 | 5 | 3 | 60% |
| ALEJANDRO MADRID | 5 | 5 | 4 | 80% |
| JOSE DANIEL ROMERO | 5 | 3 | 3 | 100% |
| A2 CELI JULIA ROMERO | 5 | 5 | 5 | 100% |
| RAQUEL SANCHIS | 5 | 4 | 4 | 100% |
| LAURA BRUNO | 5 | 2 | 2 | 100% |
| JULIA DIAZ | 5 | 5 | 5 | 100% |
| CLARA CAMPILLO | 5 | 5 | 5 | 100% |
| ZAIRA MONZÓ | 5 | 5 | 5 | 100% |
| RUTH ROBLEDO | 5 | 3 | 3 | 100% |
| A1 MIKI VARGAS | 5 | 4 | 4 | 100% |
| ANTONIO GOMEZ CAMPINS | 5 | 5 | 5 | 100% |
| JOSE JULIAN BERRUGA | 5 | 5 | 5 | 100% |
| REBECA NOGUERO | 5 | 3 | 3 | 100% |
| VERONICA PLANELLES | 5 | 3 | 3 | 100% |
| PEDRO CANALES | 5 | 4 | 4 | 100% |
| DANIEL MARTINEZ | 5 | 1 | 1 | 100% |
| BEATRIZ CASTELL | 5 | 3 | 3 | 100% |
| MARIA FERNANDEZ | 5 | 2 | 2 | 100% |
| AMPARO BELLTALL | 5 | 4 | 4 | 100% |
| A3 JUAN FRANCISCO TIRADOS | 5 | 5 | 5 | 100% |
| ROCIO CEJUDO | 5 | 5 | 5 | 100% |
| VIRGINIA VILAR | 5 | 3 | 3 | 100% |
| AITANA LLUCH | 5 | 3 | 3 | 100% |
| TOÑO ABENGOECHEA | 5 | 5 | 5 | 100% |
| A7 MARÍA BLESA | 5 | 5 | 5 | 100% |
| A5 JOHNNY FERNÁNDEZ | 5 | 5 | 5 | 100% |
| A6 ADRIÁN HERNÁNDEZ | 5 | 5 | 5 | 100% |
| AITOR GARCIA NAVARRO | 5 | 5 | 5 | 100% |
| A4 ALICIA DÍAZ | 5 | 5 | 5 | 100% |
| PAULA PEREZ | 5 | 5 | 5 | 100% |
| VALENTIN ARANA | 5 | 4 | 4 | 100% |
| SANDRA VERDEGUER | 5 | 5 | 5 | 100% |

**Media de satisfacción blanda:** 98.2%

---

## Índice de dureza (auditoría)

Esta sección es una auditoría *ex-post* del cuadrante generado. **No modifica el solver ni el cuadrante.** Permite identificar quién queda objetivamente más cargado más allá de la equidad agregada de fines de semana y festivos.

**Métricas** (5 columnas):

- **Densidad 7d**: máximo nº de guardias en cualquier ventana deslizante de 7 días.
- **Ratio carga**: `total_guardias / días_disponibles`.
- **Findes consec.**: pares de fines de semana consecutivos trabajados.
- **Findes tocados**: nº de fines de semana-calendario distintos con al menos una guardia.
- **Prefs incumpl.**: preferencias blandas no satisfechas.

**Índice (rank medio)**: promedio de los puestos Borda en cada métrica. Menor = más perjudicado. No hay pesos arbitrarios: cada métrica vale igual.

| Persona | Densidad 7d | Ratio carga | Findes consec. | Findes tocados | Prefs incumpl. | Índice (rank medio) |
|---------|------------:|------------:|---------------:|---------------:|---------------:|--------------------:|
| PEDRO JOSE MARTINEZ | 3 | 0.164 | 0 | 3 | 2 | 15.0 |
| ENRIQUE MADRID | 3 | 0.164 | 0 | 4 | 0 | 16.5 |
| MARIA FERNANDEZ | 3 | 0.164 | 0 | 4 | 0 | 16.5 |
| ALEJANDRO MADRID | 2 | 0.159 | 1 | 3 | 1 | 18.3 |
| DANIEL MARTINEZ | 3 | 0.161 | 0 | 4 | 0 | 18.9 |
| CARLOS DOCAMPO | 3 | 0.161 | 0 | 4 | 0 | 18.9 |
| VALENTIN ARANA | 3 | 0.164 | 0 | 3 | 0 | 19.9 |
| ZAIRA MONZÓ | 3 | 0.164 | 0 | 3 | 0 | 19.9 |
| GUIDO MAZZINARI | 3 | 0.164 | 0 | 3 | 0 | 19.9 |
| JOSE DANIEL ROMERO | 3 | 0.164 | 0 | 3 | 0 | 19.9 |
| A10 LAURA | 3 | 0.164 | 0 | 3 | 0 | 19.9 |
| RUTH ROBLEDO | 3 | 0.164 | 0 | 3 | 0 | 19.9 |
| BEATRIZ CASTELL | 3 | 0.164 | 0 | 3 | 0 | 19.9 |
| A7 MARÍA BLESA | 3 | 0.143 | 0 | 4 | 0 | 21.3 |
| AITOR GARCIA NAVARRO | 3 | 0.161 | 0 | 3 | 0 | 22.3 |
| PEDRO CANALES | 3 | 0.161 | 0 | 3 | 0 | 22.3 |
| SANDRA VERDEGUER | 3 | 0.167 | 0 | 2 | 0 | 22.5 |
| CLARA CAMPILLO | 3 | 0.150 | 0 | 3 | 0 | 23.6 |
| EVA ALVAREZ | 3 | 0.148 | 0 | 3 | 0 | 23.8 |
| JAVIER TEVAR | 3 | 0.145 | 0 | 3 | 0 | 24.0 |
| MARGARITA REVELO | 3 | 0.164 | 0 | 2 | 0 | 24.2 |
| LAURA BRUNO | 3 | 0.164 | 0 | 2 | 0 | 24.2 |
| ROCIO CEJUDO | 3 | 0.164 | 0 | 2 | 0 | 24.2 |
| REBECA NOGUERO | 3 | 0.164 | 0 | 2 | 0 | 24.2 |
| ANTONIO GOMEZ CAMPINS | 2 | 0.164 | 1 | 2 | 0 | 24.2 |
| VIRGINIA VILAR | 2 | 0.164 | 0 | 3 | 0 | 24.7 |
| A1 MIKI VARGAS | 3 | 0.143 | 0 | 3 | 0 | 24.7 |
| A3 JUAN FRANCISCO TIRADOS | 3 | 0.143 | 0 | 3 | 0 | 24.7 |
| A6 ADRIÁN HERNÁNDEZ | 3 | 0.143 | 0 | 3 | 0 | 24.7 |
| CRISTINA CALVO | 3 | 0.130 | 0 | 3 | 0 | 26.2 |
| A2 CELI JULIA ROMERO | 3 | 0.130 | 0 | 3 | 0 | 26.2 |
| MARISOL ECHEVERRI | 2 | 0.164 | 0 | 3 | 0 | 26.4 |
| AMPARO BELLTALL | 3 | 0.161 | 0 | 2 | 0 | 26.6 |
| EVA ROMERO | 3 | 0.125 | 0 | 3 | 0 | 26.6 |
| NATALIA GARCIA | 3 | 0.115 | 0 | 3 | 0 | 27.1 |
| AITANA LLUCH | 3 | 0.154 | 0 | 2 | 0 | 27.5 |
| A9 JORGE | 3 | 0.109 | 0 | 3 | 0 | 27.5 |
| A4 ALICIA DÍAZ | 2 | 0.143 | 0 | 3 | 0 | 29.5 |
| A5 JOHNNY FERNÁNDEZ | 2 | 0.143 | 0 | 3 | 0 | 29.5 |
| JULIA DIAZ | 3 | 0.132 | 0 | 2 | 0 | 29.8 |
| RAQUEL SANCHIS | 2 | 0.132 | 0 | 3 | 0 | 30.3 |
| JOSE JULIAN BERRUGA | 3 | 0.130 | 0 | 2 | 0 | 30.5 |
| PAULA PEREZ | 2 | 0.131 | 0 | 3 | 0 | 30.6 |
| OSCAR DIAZ | 3 | 0.117 | 0 | 2 | 0 | 31.1 |
| ELENA DIAZ | 2 | 0.161 | 0 | 2 | 0 | 31.4 |
| TOÑO ABENGOECHEA | 3 | 0.115 | 0 | 2 | 0 | 31.4 |
| A8 | 2 | 0.109 | 0 | 3 | 0 | 32.3 |
| VERONICA PLANELLES | 2 | 0.153 | 0 | 2 | 0 | 32.5 |

> **Lectura**: índice 1 = persona más cargada según el ranking compuesto. Esta información es orientativa para una eventual segunda ronda de ajustes.
