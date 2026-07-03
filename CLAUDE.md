# guardias-verano — Cuadrante guardias verano 2026

## Contexto

Solver de optimización combinatoria para asignar guardias del servicio
durante **1-jul a 30-sep 2026** (92 días), **5 personas cada día**, respetando
vacaciones y preferencias individuales de **42 personas** (32 adjuntos +
10 aspirantes A1-A10). El cuadrante resultante se aplica al servicio: el
documento justificativo final tiene consecuencia §3-alta (stakeholder externo).

Entrada canónica: `input/VACACIONES 2026 PARA GUARDIAS.xlsx`.
Contexto completo del grill-me: `briefing.md`.

## Reglas duras del problema

1. **Cobertura:** 5 personas cada día de la ventana.
2. **Vacaciones:** no asignar a una persona durante sus periodos (algunas con dos).
3. **Días comprometidos:** respetar exclusiones puntuales (Verónica 11-12 jul, Marisol 1-6 sep).
4. **Gap mínimo:** si guardia el día D, no puede el D+1.
5. **Incorporación:** A9 desde 1-jul, A10 desde 1-ago.

Datos fuera de ventana (octubre) ignorados por decisión del usuario.

## Función objetivo (lexicográfica)

1. Minimizar `max_p total_fds[p] − min_p total_fds[p]` (fines de semana).
2. Con (1) fijado, minimizar varianza de festivos.
3. Con (1)+(2) fijados, minimizar varianza de total ajustado por
   disponibilidad (días de ventana − días de vacaciones por persona).

Pesos y modo configurables en `config.yaml` (también soporta `weighted`).

## Modelo por fase

| Fase | Modelo | Razón |
|------|--------|-------|
| 0 — Scaffolding | Sonnet 4.6 `high` | Mecánico (mkdir, plantillas, CLAUDE.md inicial) |
| 1 — Parser + datos canónicos | Sonnet 4.6 `high` | Código estructurado con tests; sin trigger Opus |
| 2 — Modelo CP-SAT y solver | Sonnet 4.6 `high` | Implementación matemática; lookup de API OR-Tools vía context7 |
| 3 — Exporter + reporte interno | Sonnet 4.6 `high` | Código + redacción interna no firmable |
| 4 — Iteración con overrides | Sonnet 4.6 `high` | Edits puntuales, re-run, diff de reportes |
| 5 — Reporte justificativo final | Opus 4.7 `xhigh` | Trigger §3-d: documento firmable que verán los compañeros del servicio |
| Cierre / handoff | Sonnet 4.6 `high` | `/done` mecánico |

Subagentes mecánicos (renames, formateo xlsx, audits con criterios fijos,
ejecución bash en bloques): **Haiku 4.5**. Decisiones puntuales fuera de
fase: aplicar test §9 global (¿inercia o lo necesita?) antes de escalar a Opus.

## Régimen de ejecución

**HARD STOP entre fases.** Una fase por sesión. Daniel verifica el entregable
manualmente antes de `/done`. La siguiente sesión carga: `CLAUDE.md`,
`briefing.md`, plan (`~/.claude/plans/esta-es-una-tarea-virtual-hejlsberg.md`)
y handoff de la fase anterior. No carga inputs de fases ya cerradas.

## Estructura

```
input/                      # Excel original (no editar)
src/
  parse_excel.py            # xlsx → estructura canónica
  calendar_data.py          # ventana, FdS, festivos
  model.py                  # CP-SAT (OR-Tools)
  solve.py                  # CLI orquestador
  export.py                 # xlsx + csv + reporte
  overrides.py              # parser de overrides.yaml
tests/                      # pytest
output/                     # artefactos generados (gitignored)
config.yaml                 # ventana, pesos, modo
overrides.yaml              # pins/forbids manuales
briefing.md                 # contexto del grill-me
```

## Flujo de trabajo iterativo (Fase 4 en adelante)

### Cómo pedir un ajuste en chat

Usa lenguaje natural en cualquiera de estas formas:
- `"fijar a X en día Y"` → Claude añade un pin en `overrides.yaml`
- `"prohibir Z el día W"` → Claude añade un forbid en `overrides.yaml`
- `"quitar el override de X del día Y"` → Claude elimina la entrada
- `"mostrar el cuadrante del mes de agosto"` → Claude filtra el output

Claude siempre:
1. Edita `overrides.yaml` con la nueva restricción + nota en `notes`.
2. Corre `uv run python3 -m src.solve`.
3. Muestra el **delta del reporte** (qué cambia respecto al cuadrante anterior).
4. Pide confirmación antes de commitear.

### Schema de overrides.yaml

```yaml
pin:               # forzar guardia(persona, fecha) = 1
  - { persona: "NOMBRE APELLIDO", fecha: "2026-MM-DD" }
forbid:            # forzar guardia(persona, fecha) = 0
  - { persona: "NOMBRE APELLIDO", fecha: "2026-MM-DD" }
notes:             # auditoría del cambio (no afecta al solver)
  - "Razón del cambio — quién lo pidió, cuándo, por qué."
```

Reglas del schema:
- `persona` debe coincidir con el nombre canónico del pool (MAYÚSCULAS, sin
  dobles espacios). Verificar con `uv run python3 -c "from src.parse_excel
  import parse_pool; [print(f'{p.nombre} {p.apellido}') for p in
  parse_pool('input/VACACIONES 2026 PARA GUARDIAS.xlsx')]"`.
- `fecha` en formato ISO `"2026-MM-DD"` (con comillas).
- Cada cambio en `pin`/`forbid` debe tener su entrada en `notes`.
- Los pins/forbids son restricciones **duras**: el solver los respeta siempre.
  Si un pin es físicamente infeasible (persona de vacaciones ese día), el
  solver fallará — revisar disponibilidad antes.

### Comando de re-run

```bash
# v2.1 (con bienestar + preferencias individuales) — usar este:
uv run python3 -m src.solve_v2
# Salida: consola con cuadrante + reporte de equidad
# Artefactos:
#   output-v2/cuadrante-final-YYYY-MM-DD.xlsx
#   output-v2/cuadrante-final-por-persona-YYYY-MM-DD.csv
#   output-v2/reporte-equidad-final-YYYY-MM-DD.md
# El reporte incluye sección de bienestar (B1/B2/F2) + sección de preferencias + índice de dureza.
# El cuadrante incluye la corrección M1 (spread absoluto ≤ 2 entre disp>50d ∧ factor=1.0) activa por defecto.

# v1 original (sin preferencias) — para comparar:
uv run python3 -m src.solve
```

### Schema de preferencias.yaml (v2.1)

```yaml
cupo_duro: 5   # primeros 5 de la lista son duros (forbid/pin)

preferencias:
  - persona: "NOMBRE APELLIDO"  # MAYÚSCULAS, sin dobles espacios
    lista:
      - { fecha: "2026-MM-DD", signo: "-" }  # negativa: no quiero guardia ese día
      - { fecha: "2026-MM-DD", signo: "+" }  # positiva: sí quiero guardia ese día
```

Reglas del schema:
- `persona` debe coincidir con el nombre canónico del pool (MAYÚSCULAS).
- `fecha` en formato ISO `"2026-MM-DD"` (con comillas). Solo fechas en jul–sep 2026.
- Las primeras `cupo_duro` entradas por persona son **restricciones duras**
  (forbid para `"-"`, pin para `"+"`). El resto son blandas (objetivo nivel 5).
- Si un duro rompe factibilidad (ej. demasiados forbids un día con pocos disponibles),
  se **degrada automáticamente a blando** y se registra en el reporte — nunca falla
  silencioso.
- `N seguro` calculado: slack mínimo = 20 (16-ago, 25 disponibles). Con pool=45 y
  N=5, P95 de forbids por día ≈ 5.5 — margen de 14.5. **Aprobado por Daniel.**
- `cupo_max=10`: 5 duros + hasta 5 blandas adicionales. El parser trunca el resto.

### Ingestar CSV de Google Forms

```bash
uv run python3 -m src.parse_preferencias \
    --csv responses.csv \
    --output preferencias.yaml \
    --cupo-duro 5 --cupo-max 10
```

### Verificar disponibilidad antes de un override

```bash
uv run python3 -c "
from src.parse_excel import parse_pool
from datetime import date
people = parse_pool('input/VACACIONES 2026 PARA GUARDIAS.xlsx')
target = date(2026, 8, 15)  # cambiar por la fecha de interés
for p in people:
    nombre = f'{p.nombre} {p.apellido}'.strip()
    bloqueado = (
        target < p.fecha_inicio
        or any(r.start <= target <= r.end for r in p.vacaciones)
        or target in p.dias_comprometidos
    )
    if not bloqueado:
        print(nombre)
"
```

## Glosario

- **Guardia:** turno de 24 h con libranza obligatoria al día siguiente.
- **Ventana:** 1-jul a 30-sep 2026 (92 días).
- **Día comprometido:** día suelto que una persona ha pedido no trabajar
  (distinto de vacaciones, que son periodos).
- **Pool:** las 45 personas del v2.1 (42 del Excel + 3 nuevos integrantes del YAML).
- **A*:** filas A1-A10 del Excel — aspirantes/MIR mayores con restricciones
  propias de fecha de inicio.
- **FdS / festivo:** sábado/domingo, festivo aplicable al personal sanitario
  CV (verificar contra DOGV/Conselleria en Fase 1).
- **Spread:** `max_p − min_p` de una métrica (FdS/festivos/total). A minimizar.
- **Cupo duro (N):** número de preferencias por persona que se aplican como
  restricción dura. N=5 aprobado (slack mínimo=20, margen=14.5). Valor en `config.yaml`.
- **cupo_max:** límite total de entradas por persona (duros + blandos). Fijado en 10.
- **obj5:** suma ponderada de violaciones blandas (nivel 5 lexicográfico).
- **spread_insat:** equidad de satisfacción entre personas con prefs (nivel 6).

## Reglas del proyecto

1. El Excel de `input/` es inmutable. Correcciones de datos → `overrides.yaml`.
2. Sin Notion. `briefing.md` es la fuente de verdad del contexto.
3. Verificación humana entre fases; `/done` solo tras revisión manual.
4. Reproducibilidad: semilla fija en `config.yaml`.
5. Todo cambio en `overrides.yaml` lleva nota en `notes` explicando por qué.
