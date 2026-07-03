# Reporte de Equidad — Cuadrante Guardias Verano 2026

Generado: 2026-05-27  |  Ventana: 1-jul a 30-sep 2026 (92 días)  |  Cobertura: 5 personas/día

## Carga por persona

| Persona | Total | FdS | Festivos | Disponibles | Ratio |
|---------|------:|----:|---------:|------------:|------:|
| A1 MIKI VARGAS | 10 | 3 | 0 | 77 | 0.130 |
| A10 LAURA | 10 | 3 | 1 | 61 | 0.164 |
| A2 CELI JULIA ROMERO | 10 | 3 | 1 | 77 | 0.130 |
| A3 JUAN FRANCISCO TIRADOS | 10 | 3 | 0 | 77 | 0.130 |
| A4 ALICIA DÍAZ | 10 | 3 | 0 | 77 | 0.130 |
| A5 JOHNNY FERNÁNDEZ | 10 | 3 | 0 | 77 | 0.130 |
| A6 ADRIÁN HERNÁNDEZ | 10 | 3 | 0 | 77 | 0.130 |
| A7 MARÍA BLESA | 10 | 3 | 0 | 77 | 0.130 |
| A8 | 10 | 3 | 0 | 92 | 0.109 |
| A9 JORGE | 10 | 3 | 0 | 92 | 0.109 |
| AITANA LLUCH | 10 | 3 | 0 | 65 | 0.154 |
| AITOR GARCIA NAVARRO | 10 | 3 | 0 | 62 | 0.161 |
| ALEJANDRO MADRID | 10 | 3 | 0 | 61 | 0.164 |
| AMPARO BELLTALL | 10 | 2 | 0 | 62 | 0.161 |
| ANTONIO GOMEZ CAMPINS | 10 | 2 | 1 | 61 | 0.164 |
| BEATRIZ CASTELL | 8 | 3 | 0 | 61 | 0.131 |
| CARLOS DOCAMPO | 10 | 3 | 1 | 62 | 0.161 |
| CLARA CAMPILLO | 10 | 3 | 0 | 60 | 0.167 |
| CRISTINA CALVO | 10 | 3 | 0 | 77 | 0.130 |
| DANIEL MARTINEZ | 10 | 3 | 0 | 62 | 0.161 |
| ELENA DIAZ | 5 | 2 | 0 | 31 | 0.161 |
| ENRIQUE MADRID | 10 | 3 | 0 | 61 | 0.164 |
| EVA ALVAREZ | 10 | 3 | 0 | 61 | 0.164 |
| EVA ROMERO | 10 | 3 | 0 | 64 | 0.156 |
| GUIDO MAZZINARI | 10 | 2 | 0 | 61 | 0.164 |
| JAVIER TEVAR | 10 | 3 | 0 | 62 | 0.161 |
| JOSE DANIEL ROMERO | 10 | 3 | 0 | 61 | 0.164 |
| JOSE JULIAN BERRUGA | 10 | 3 | 0 | 77 | 0.130 |
| JULIA DIAZ | 10 | 3 | 0 | 76 | 0.132 |
| LAURA BRUNO | 10 | 3 | 0 | 61 | 0.164 |
| MARGARITA REVELO | 10 | 3 | 0 | 61 | 0.164 |
| MARIA FERNANDEZ | 10 | 3 | 0 | 61 | 0.164 |
| MARISOL ECHEVERRI | 9 | 2 | 0 | 55 | 0.164 |
| NATALIA GARCIA | 6 | 2 | 0 | 61 | 0.098 |
| OSCAR DIAZ | 6 | 2 | 0 | 60 | 0.100 |
| PAULA PEREZ | 10 | 3 | 0 | 61 | 0.164 |
| PEDRO CANALES | 10 | 2 | 0 | 62 | 0.161 |
| PEDRO JOSE MARTINEZ | 10 | 3 | 0 | 61 | 0.164 |
| RAQUEL SANCHIS | 10 | 3 | 1 | 61 | 0.164 |
| REBECA NOGUERO | 10 | 2 | 0 | 61 | 0.164 |
| ROCIO CEJUDO | 10 | 2 | 0 | 61 | 0.164 |
| RUTH ROBLEDO | 10 | 2 | 0 | 61 | 0.164 |
| SANDRA VERDEGUER | 10 | 3 | 0 | 60 | 0.167 |
| TOÑO ABENGOECHEA | 6 | 2 | 0 | 61 | 0.098 |
| VALENTIN ARANA | 10 | 2 | 0 | 61 | 0.164 |
| VERONICA PLANELLES | 10 | 2 | 0 | 59 | 0.169 |
| VIRGINIA VILAR | 10 | 3 | 0 | 61 | 0.164 |
| ZAIRA MONZÓ | 10 | 3 | 0 | 61 | 0.164 |

## Resumen estadístico

| Métrica | Mín | Máx | Spread (max-min) | SD |
|---------|----:|----:|----------------:|---:|
| Total guardias | 5 | 10 | 5 | 1.22 |
| Fines de semana | 2 | 3 | 1 | 0.46 |
| Festivos | 0 | 1 | 1 | 0.31 |
| Ratio guardias/disponibles | 0.098 | 0.169 | 0.071 | 0.021 |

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
| Fins consecutivos con guardia | 1 |
| Objetivo bienestar (3·fins + 1·consec) | 406 |

**Distribución fins tocados por persona:**

| Persona | Fins tocados | Consec. |
|---------|-------------:|--------:|
| A5 JOHNNY FERNÁNDEZ | 4 | 0 |
| DANIEL MARTINEZ | 4 | 0 |
| ENRIQUE MADRID | 4 | 0 |
| A1 MIKI VARGAS | 3 | 0 |
| A10 LAURA | 3 | 0 |
| A2 CELI JULIA ROMERO | 3 | 0 |
| A3 JUAN FRANCISCO TIRADOS | 3 | 0 |
| A4 ALICIA DÍAZ | 3 | 0 |
| A6 ADRIÁN HERNÁNDEZ | 3 | 0 |
| A7 MARÍA BLESA | 3 | 0 |
| A8 | 3 | 0 |
| A9 JORGE | 3 | 0 |
| AITANA LLUCH | 3 | 0 |
| AITOR GARCIA NAVARRO | 3 | 0 |
| ALEJANDRO MADRID | 3 | 0 |
| BEATRIZ CASTELL | 3 | 0 |
| CARLOS DOCAMPO | 3 | 0 |
| CLARA CAMPILLO | 3 | 0 |
| CRISTINA CALVO | 3 | 0 |
| EVA ALVAREZ | 3 | 0 |
| EVA ROMERO | 3 | 0 |
| JAVIER TEVAR | 3 | 0 |
| JOSE DANIEL ROMERO | 3 | 0 |
| JOSE JULIAN BERRUGA | 3 | 0 |
| JULIA DIAZ | 3 | 0 |
| LAURA BRUNO | 3 | 0 |
| MARGARITA REVELO | 3 | 0 |
| MARIA FERNANDEZ | 3 | 0 |
| PAULA PEREZ | 3 | 0 |
| PEDRO CANALES | 3 | 0 |
| PEDRO JOSE MARTINEZ | 3 | 0 |
| RAQUEL SANCHIS | 3 | 0 |
| REBECA NOGUERO | 3 | 0 |
| SANDRA VERDEGUER | 3 | 0 |
| VIRGINIA VILAR | 3 | 0 |
| ZAIRA MONZÓ | 3 | 0 |
| ANTONIO GOMEZ CAMPINS | 2 | 1 |
| Resto (11 personas) | 2 | 0 |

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
| ALEJANDRO MADRID | 2026-09-06 |
| DANIEL MARTINEZ | 2026-07-05 |
| EVA ALVAREZ | 2026-08-09 |
| PEDRO CANALES | 2026-07-26 |
| ZAIRA MONZÓ | 2026-07-26 |

**Viernes sueltos (único día del finde):**

| Persona | Viernes |
|---------|---------|
| A5 JOHNNY FERNÁNDEZ | 2026-09-04 |
| DANIEL MARTINEZ | 2026-08-07 |
| ENRIQUE MADRID | 2026-07-24 |
| PEDRO CANALES | 2026-07-03 |
| REBECA NOGUERO | 2026-07-24 |


---

## Preferencias individuales (v2.1)

Cada persona puede indicar días preferidos (positivas) o no preferidos (negativas). Los primeros N del cupo duro se aplican como restricciones duras; el resto entra como objetivo blando del nivel 5.

### Tasa de satisfacción por persona

| Persona | Duros | Blandas | Cumplidas | Tasa |
|---------|------:|--------:|----------:|-----:|
| PEDRO JOSE MARTINEZ | 5 | 5 | 3 | 60% |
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
| ALEJANDRO MADRID | 5 | 5 | 5 | 100% |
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

**Media de satisfacción blanda:** 98.8%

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
| PEDRO JOSE MARTINEZ | 3 | 0.164 | 0 | 3 | 2 | 15.9 |
| ENRIQUE MADRID | 3 | 0.164 | 0 | 4 | 0 | 17.1 |
| CLARA CAMPILLO | 3 | 0.167 | 0 | 3 | 0 | 18.6 |
| SANDRA VERDEGUER | 3 | 0.167 | 0 | 3 | 0 | 18.6 |
| DANIEL MARTINEZ | 3 | 0.161 | 0 | 4 | 0 | 19.9 |
| PAULA PEREZ | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| ZAIRA MONZÓ | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| VIRGINIA VILAR | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| EVA ALVAREZ | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| MARIA FERNANDEZ | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| ALEJANDRO MADRID | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| LAURA BRUNO | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| REBECA NOGUERO | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| JOSE DANIEL ROMERO | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| RAQUEL SANCHIS | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| A10 LAURA | 3 | 0.164 | 0 | 3 | 0 | 20.7 |
| A5 JOHNNY FERNÁNDEZ | 3 | 0.130 | 0 | 4 | 0 | 22.3 |
| VERONICA PLANELLES | 3 | 0.169 | 0 | 2 | 0 | 22.8 |
| AITOR GARCIA NAVARRO | 3 | 0.161 | 0 | 3 | 0 | 23.5 |
| JAVIER TEVAR | 3 | 0.161 | 0 | 3 | 0 | 23.5 |
| PEDRO CANALES | 3 | 0.161 | 0 | 3 | 0 | 23.5 |
| CARLOS DOCAMPO | 3 | 0.161 | 0 | 3 | 0 | 23.5 |
| EVA ROMERO | 3 | 0.156 | 0 | 3 | 0 | 24.3 |
| AITANA LLUCH | 3 | 0.154 | 0 | 3 | 0 | 24.5 |
| JULIA DIAZ | 3 | 0.132 | 0 | 3 | 0 | 24.7 |
| VALENTIN ARANA | 3 | 0.164 | 0 | 2 | 0 | 25.2 |
| GUIDO MAZZINARI | 3 | 0.164 | 0 | 2 | 0 | 25.2 |
| ROCIO CEJUDO | 3 | 0.164 | 0 | 2 | 0 | 25.2 |
| ANTONIO GOMEZ CAMPINS | 2 | 0.164 | 1 | 2 | 0 | 25.2 |
| RUTH ROBLEDO | 3 | 0.164 | 0 | 2 | 0 | 25.2 |
| MARGARITA REVELO | 2 | 0.164 | 0 | 3 | 0 | 25.5 |
| JOSE JULIAN BERRUGA | 3 | 0.130 | 0 | 3 | 0 | 25.9 |
| A1 MIKI VARGAS | 3 | 0.130 | 0 | 3 | 0 | 25.9 |
| A2 CELI JULIA ROMERO | 3 | 0.130 | 0 | 3 | 0 | 25.9 |
| A3 JUAN FRANCISCO TIRADOS | 3 | 0.130 | 0 | 3 | 0 | 25.9 |
| A4 ALICIA DÍAZ | 3 | 0.130 | 0 | 3 | 0 | 25.9 |
| A6 ADRIÁN HERNÁNDEZ | 3 | 0.130 | 0 | 3 | 0 | 25.9 |
| A7 MARÍA BLESA | 3 | 0.130 | 0 | 3 | 0 | 25.9 |
| A9 JORGE | 3 | 0.109 | 0 | 3 | 0 | 27.0 |
| MARISOL ECHEVERRI | 3 | 0.164 | 0 | 2 | 0 | 27.2 |
| AMPARO BELLTALL | 3 | 0.161 | 0 | 2 | 0 | 28.0 |
| ELENA DIAZ | 3 | 0.161 | 0 | 2 | 0 | 28.0 |
| BEATRIZ CASTELL | 2 | 0.131 | 0 | 3 | 0 | 29.7 |
| CRISTINA CALVO | 2 | 0.130 | 0 | 3 | 0 | 30.7 |
| A8 | 2 | 0.109 | 0 | 3 | 0 | 31.8 |
| OSCAR DIAZ | 2 | 0.100 | 0 | 2 | 0 | 36.6 |
| NATALIA GARCIA | 2 | 0.098 | 0 | 2 | 0 | 36.9 |
| TOÑO ABENGOECHEA | 2 | 0.098 | 0 | 2 | 0 | 36.9 |

> **Lectura**: índice 1 = persona más cargada según el ranking compuesto. Esta información es orientativa para una eventual segunda ronda de ajustes.
