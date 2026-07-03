# Briefing — guardias-verano

## Propósito

Generar el cuadrante de guardias del servicio para el periodo **1 de julio
a 30 de septiembre de 2026** (92 días), con **5 personas cada día**, guardias
de 24 horas y libranza obligatoria al día siguiente. Asignación justa y
balanceada respetando vacaciones (algunas personas con dos periodos), días
comprometidos puntuales y restricciones de fecha de incorporación.

El entregable final será visto y aplicado por los compañeros del servicio
— **consecuencia §3-alta** (laboral, irreversible, stakeholder externo).

## Por qué ahora

La planificación vacacional ya está cerrada (Excel
`input/VACACIONES 2026 PARA GUARDIAS.xlsx`). El cuadrante debe estar
disponible antes del 1 de julio. Hacerlo a mano para 92 días × 5 personas
con 42 personas y restricciones individuales heterogéneas es propenso a
errores y no garantiza equidad real entre fines de semana, festivos y
total de guardias.

## Entregable

1. `output/cuadrante-2026-MM-DD.xlsx` — calendario navegable.
2. `output/cuadrante-por-persona.csv` — matriz personas × días.
3. `output/reporte-equidad.md` — tabla por persona con métricas.
4. `output/reporte-final-equidad.md` — documento justificativo firmable
   (Fase 5, Opus xhigh).

---

## Inventario de la pool (42 personas)

### 32 adjuntos nombrados

| # | Nombre | Apellido | Vacaciones (1) | Vacaciones (2) | Días comprometidos |
|---|--------|----------|----------------|----------------|--------------------|
| 1 | Valentín | Arana | 16 ago – 15 sep | — | — |
| 2 | Clara | Campillo | 16-31 jul | 16-31 ago | — |
| 3 | Paula | Pérez | 1-31 ago | — | — |
| 4 | Zaira | Monzó | 1-31 ago | — | — |
| 5 | Enrique | Madrid | 16 ago – 15 sep | — | — |
| 6 | Amparo | Belltall | 1-15 jul | 1-15 ago | — |
| 7 | Sandra | Verdeguer | 16-31 jul | 16-31 ago | — |
| 8 | Virginia | Vilar | 1-31 ago | — | — |
| 9 | Eva | Álvarez | 16 ago – 15 sep | — | — |
| 10 | Marisol | Echeverri | 1-31 ago | — | NO 1-6 sep |
| 11 | Verónica | Planelles | 1-31 ago | — | NO 11-12 jul |
| 12 | Margarita | Revelo | 16 ago – 15 sep | — | — |
| 13 | Aitor | García Navarro | 1-30 sep | — | — |
| 14 | María | Fernández | 16 ago – 15 sep | — | — |
| 15 | Alejandro | Madrid | 16 jul – 15 ago | — | — |
| 16 | Javier | Tévar | 1-30 sep | — | — |
| 17 | Guido | Mazzinari | 1-31 ago | — | — |
| 18 | Aitana | Lluch | 20 jul – 15 ago | — | — |
| 19 | Laura | Bruno | 1-31 ago | — | — |
| 20 | Rocío | Cejudo | 1-31 ago | — | — |
| 21 | Rebeca | Noguero | 1-31 ago | — | — |
| 22 | Pedro | Canales | 1-15 ago | 1-15 sep | — |
| 23 | José Daniel | Romero | 16 jul – 15 ago | — | — |
| 24 | Daniel | Martínez | 1-30 sep | — | — |
| 25 | Antonio | Gómez Campins | 1-31 jul | — | — |
| 26 | Pedro José | Martínez | 16-31 jul | 16-30 sep | — |
| 27 | Carlos | Docampo | 1-30 sep | — | (NO 1,2,5 oct → fuera ventana) |
| 28 | José Julián | Berruga | 1-15 ago | (1-15 oct fuera ventana) | — |
| 29 | Julia | Díaz | 16-31 jul | — | — |
| 30 | Raquel | Sanchís | 16-31 jul | 16-30 sep | — |
| 31 | Cristina | Calvo | 16-30 sep | — | — |
| 32 | Elena | Díaz | "GUARDIAS SOLO EN JULIO" → fuera (1-jul..31-jul) | — | — |

**Nota Elena Díaz:** la celda dice "GUARDIAS SOLO EN JULIO". Interpretación:
**solo disponible en julio**; agosto y septiembre completos cuentan como
"no disponibilidad" (equivalente a vacaciones 1-ago..30-sep).

### 10 aspirantes / MIR mayores (A1–A10)

| # | Etiqueta | Periodo de vacaciones |
|---|----------|------------------------|
| 1 | A1 | 1-15 sep |
| 2 | A2 | 16-30 sep |
| 3 | A3 | 16-30 sep |
| 4 | A4 | 16-30 sep |
| 5 | A5 | 16-30 sep |
| 6 | A6 | 16-30 sep |
| 7 | A7 | 16-30 sep |
| 8 | A8 | 1-15 oct → fuera ventana (sin restricción dentro de ventana) |
| 9 | A9 (Jorge) | Disponible **a partir del 1 de julio** (sin vacaciones declaradas) |
| 10 | A10 (Laura) | Disponible **a partir del 1 de agosto** (no disponible julio) |

---

## Decisiones tomadas durante el grill-me (literales)

1. **Filas A1-A10 entran en la pool** como aspirantes/MIR mayores que también
   hacen guardias, con sus restricciones declaradas. No son solo suplentes.

2. **Ventana estricta 1-jul a 30-sep.** Cualquier dato fuera (octubre) se
   ignora — afecta a Carlos Docampo (NO 1,2,5 oct), Berruga (1-15 oct), A8.

3. **Tu propio rol (José Daniel Romero):** uno más del cuadrante, con
   vacaciones 16-jul a 15-ago. Sin trato preferente.

4. **Función objetivo — orden lexicográfico:**
   1. Minimizar varianza de fines de semana por persona.
   2. Minimizar varianza de festivos por persona.
   3. Minimizar varianza de total ajustado por disponibilidad.

5. **Gap mínimo:** ≥1 día (si guardia el lunes, no martes; sí miércoles).

6. **Nombre y ubicación:** `~/Projects/tools/guardias-verano/` (dominio tools).

7. **Iteración:** Claude trabaja desde cwd. Mecanismo elegido =
   `overrides.yaml` + `solve.py`. Tú pides cambios en chat, Claude los
   transcribe al YAML, re-corre, muestra delta.

8. **Routing modelo:** Sonnet 4.6 `high` para todas las fases técnicas
   (parser, solver, exporter, iteración). Solo Fase 5 (reporte justificativo
   firmable) escala a Opus 4.7 `xhigh` por trigger §3-d.

9. **Sin Notion para este proyecto.** `briefing.md` es la fuente de verdad
   del contexto; el plan vive en `~/.claude/plans/esta-es-una-tarea-virtual-hejlsberg.md`.

10. **Régimen HARD STOP entre fases.** Una fase por sesión, verificación
    humana manual antes de cerrar con `/done`.

---

## Festivos en ventana 1-jul a 30-sep 2026 — VERIFICADO (Fase 1, 2026-05-19)

**Resultado: un único festivo en toda la ventana.**

| Fecha | Festivo | Tipo | Día semana |
|-------|---------|------|------------|
| 15-ago-2026 | Asunción de la Virgen | Nacional | Sábado |

**Fuentes consultadas:**
- BOE-A-2025-21667 — Resolución de fiestas laborales 2026 (Ministerio de
  Presidencia, Justicia y Relaciones con las Cortes).
- Decreto 100/2025, de 1 de julio, DOGV — calendario laboral CV 2026.
- Festivos locales de Valencia capital: Sant Vicent Màrtir (22-ene) y
  Lunes de San Vicente Ferrer (13-abr) caen fuera de ventana.
- No hay festivos autonómicos CV en julio ni septiembre dentro de la ventana.

**Implicación para el modelo:** la dimensión de festivos tendrá baja
cardinalidad (solo 1 día marcado como `is_holiday=True`, coincidente con
sábado). En la práctica, la función objetivo de festivos será casi idéntica
a la de fines de semana para el 15-ago. La métrica `total_festivos` seguirá
siendo útil como tie-breaker y para reflejar el registro correcto del día.

---

## Riesgos identificados

1. **Cuello de botella en agosto.** Muchas personas tienen vacaciones
   1-31 ago coincidentes. Verificación de factibilidad mes a mes obligatoria
   en Fase 2 antes de gastar tiempo en el solver completo.

2. **Elena Díaz "solo julio".** Interpretación frágil. Si Daniel confirma
   otra lectura, ajustar en Fase 1.

3. **A9 (Jorge) sin vacaciones declaradas.** Posible que no las tenga, o
   que el dato falte. Confirmar con Daniel si en el reporte de equidad
   aparece con carga desproporcionada.

4. **Festivos locales.** Si existe algún festivo local del centro que cae
   en ventana y no se modela, el reporte final tendrá un sesgo injusto.

---

## Estado actual

**Fase 0 — Scaffolding completada.** Estructura creada, Excel movido a
`input/`, CLAUDE.md y briefing.md escritos, config + overrides inicializados.

**Próximo paso (sesión nueva):** Fase 1 — parser + datos canónicos.
