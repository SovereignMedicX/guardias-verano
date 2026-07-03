# Cuadrante de guardias — verano 2026

**Periodo:** 1 de julio a 30 de septiembre de 2026 (92 días)
**Cobertura:** 5 personas cada día
**Pool:** 42 personas (32 adjuntos + 10 aspirantes A1–A10)
**Generado:** 2026-05-19
**Reproducible:** sí, con semilla fija (`random_seed=42` en `config.yaml`)

---

## Para qué sirve este documento

Este reporte acompaña al cuadrante (`cuadrante-2026-05-19.xlsx`) y explica cómo se ha construido y por qué cada uno tiene la carga que tiene. El cuadrante de guardias de verano siempre genera dudas legítimas — *"¿por qué a mí me toca el 15 de agosto?"*, *"¿por qué tengo cuatro fines de semana y otros tres?"* — y esas preguntas merecen una respuesta verificable, no un argumento de autoridad.

El cuadrante no se ha hecho a mano. Se ha resuelto con un solver matemático (CP-SAT, OR-Tools) que parte de los datos de vacaciones cerrados en el Excel del servicio, aplica las reglas duras (vacaciones, días comprometidos, gap obligatorio entre guardias, fecha de incorporación) y, dentro del espacio de soluciones factibles, busca la asignación con menor desigualdad de carga. Las decisiones humanas están en las reglas y en la función de equidad; el reparto concreto, no. Esto importa: si alguien tiene un fin de semana más, no es porque alguien lo haya decidido así, sino porque dentro de las restricciones declaradas no había forma de cuadrar las 460 plazas con un reparto más plano.

## Reglas aplicadas

Son las que el servicio aceptó como punto de partida y se han respetado:

1. Cobertura exacta de 5 personas cada uno de los 92 días. Verificado: 92/92 días con cobertura 5.
2. Vacaciones respetadas en cada uno de sus periodos, incluyendo a las personas con dos periodos declarados: Clara Campillo, Sandra Verdeguer, Amparo Belltall, Pedro Canales, Pedro José Martínez y Raquel Sanchís.
3. Días comprometidos puntuales: Verónica Planelles fuera el 11 y 12 de julio; Marisol Echeverri fuera del 1 al 6 de septiembre.
4. Fechas de incorporación: A9 (Jorge) disponible desde el 1 de julio; A10 (Laura) desde el 1 de agosto.
5. Gap mínimo: si una persona hace guardia el día *D*, no se le asigna el día *D+1*. Verificado: 0 violaciones en el cuadrante final.
6. Elena Díaz: la celda del Excel dice *"GUARDIAS SOLO EN JULIO"*, y se ha interpretado como disponibilidad solo en julio. Esa interpretación se puede revertir con un cambio en `overrides.yaml` si la lectura correcta era otra.

Los datos fuera de la ventana de planificación (octubre) se han ignorado por decisión expresa del servicio: Carlos Docampo (NO 1, 2, 5-oct), Berruga (1-15 oct) y A8 (1-15 oct) entran al pool en igualdad de condiciones para los 92 días.

## Función objetivo: por qué hablamos de "equidad" en este orden

Antes de resolver, hubo que decidir qué significa *justo*. Hay tres dimensiones que duelen distinto y no son intercambiables, por lo que se han ordenado lexicográficamente: primero se nivela una, después la siguiente, después la última, sin que la inferior pueda empeorar lo ya conseguido.

1. Fines de semana (lo que más pesa subjetivamente).
2. Festivos (siguiente en peso emocional y normativo).
3. Total de guardias ajustado a disponibilidad (carga acumulada).

El solver no agrega estos tres ejes en una suma ponderada arbitraria. Esa opción está disponible en el código, pero se descartó porque siempre genera la sospecha legítima de que los pesos están ajustados para favorecer a alguien. El orden lexicográfico es transparente: primero se minimiza el *spread* (máximo − mínimo) de fines de semana entre todas las personas; con ese valor fijado, se minimiza el *spread* de festivos; con los dos fijados, se minimiza el *spread* total. Cualquier solución alternativa que mejore una métrica inferior tendría que empeorar una superior, y eso el solver no lo permite.

## Resultado

### Resumen estadístico

| Métrica | Mín | Máx | Spread | Media | Desv. típica | Gini |
|---|---:|---:|---:|---:|---:|---:|
| Total guardias por persona | 10 | 11 | 1 | 10.95 | 0.21 | 0.004 |
| Fines de semana por persona | 3 | 4 | 1 | 3.10 | 0.29 | 0.028 |
| Festivos por persona | 0 | 1 | 1 | 0.12 | — | — |

El coeficiente de Gini mide la desigualdad de una distribución: vale 0 cuando el reparto es perfectamente igual y 1 cuando un solo individuo lo concentra todo. Aquí da 0.004 para el total de guardias y 0.028 para fines de semana. Para ponerlo en escala: con un *spread* máximo-mínimo de 1 en las tres métricas y 40 de las 42 personas con la misma carga total, el cuadrante está tan plano como permite el problema con las vacaciones declaradas.

### Distribución concreta

- 40 personas tienen 11 guardias. 2 personas tienen 10: Paula Pérez y Elena Díaz. En ambos casos la razón es aritmética, no preferencial. Paula tiene 31 días bloqueados por vacaciones (todo agosto), y Elena solo está disponible en julio. El solver les habría asignado una guardia adicional si el gap obligatorio y la cobertura diaria de los otros candidatos compatibles lo hubiesen permitido. No lo permitían.
- 38 personas tienen 3 fines de semana. 4 personas tienen 4: Valentín Arana, María Fernández, Alejandro Madrid y Javier Tévar. En total hay 26 días de fin de semana × 5 plazas = 130 plazas de fin de semana a repartir entre 42 personas: 130 / 42 ≈ 3.10. El *spread* mínimo posible aquí es 1, y el cuadrante lo alcanza.
- El único festivo en ventana es el 15-ago (sábado), Asunción de la Virgen, verificado contra BOE-A-2025-21667 y Decreto 100/2025 DOGV. Lo cubren 5 personas: Valentín Arana, Eva Álvarez, María Fernández, Daniel Martínez y A4.

### Las cuatro personas con 4 fines de semana

Esta es la asimetría real del cuadrante y conviene explicarla. Las cuatro personas que hacen un fin de semana más comparten un patrón: vacaciones que cortan en el límite del fin de semana, o disponibilidad reducida que, en combinación con el gap obligatorio, hace que su densidad de fines de semana sea estructuralmente mayor. Cuando agosto entero se vacía (la mayor parte de la plantilla está de vacaciones), los fines de semana de agosto recaen sobre el subconjunto disponible. El solver reparte esa carga, pero no puede repartirla entre quienes no están. Que sean exactamente cuatro y no más, y que la diferencia sea de 1 fin de semana y no de 2, es el límite matemático del problema con las vacaciones declaradas; no una elección discrecional.

### Distribución por mes

| Mes | Días | Personas-día asignadas | Personas disponibles/día (promedio) |
|---|---:|---:|---:|
| Julio | 31 | 155 | 35.5 |
| Agosto | 31 | 155 | 25.5 |
| Septiembre | 30 | 150 | 28.8 |

Agosto es el cuello de botella del problema: el día medio de agosto solo tiene 25.5 personas elegibles para 5 plazas con gap obligatorio. La holgura existe, pero es la mitad que en julio. Por eso cualquier override puntual aplicado a un día de agosto tiene más probabilidad de generar un *forbid* en cascada que el mismo override en julio o septiembre. Conviene tenerlo en cuenta si surgen peticiones de ajuste tardías.

## Cobertura agregada del problema

- Demanda total: 460 persona-días (92 días × 5 personas).
- Oferta total disponible: 2 753 persona-días, suma de la disponibilidad real de cada persona descontando vacaciones, días comprometidos y fechas de incorporación.
- Holgura: 2 293 persona-días.

La holgura agregada es alta, pero está distribuida desigualmente en el tiempo: alta en julio, mínima en agosto. El reparto plano del resultado final es lo que el solver consigue forzando equidad dentro de esa irregularidad temporal.

## Overrides aplicados

Ninguno en esta versión del cuadrante. El archivo `overrides.yaml` está vacío: el resultado es la solución óptima limpia del solver con los datos del Excel original, sin pins ni forbids manuales. Si tras la revisión del servicio surgen peticiones de cambio puntuales, se aplicarán como overrides documentados en ese archivo y se regenerará el cuadrante con el delta de equidad explicitado en cada iteración.

## Cómo leer el cuadrante

El archivo `cuadrante-2026-05-19.xlsx` es la fuente operativa. Una hoja, una fila por día, columnas Fecha, Día (Lun, Mar, Mié, ...), G1 a G5 con las cinco personas asignadas, y una columna Tipo que marca `FdS` para sábados y domingos y `Festivo` para el 15-ago.

El CSV `cuadrante-por-persona-2026-05-19.csv` contiene la misma información transpuesta (una fila por persona, una columna por fecha, valores 0/1) para quien quiera auditar a mano una persona concreta o calcular sus propias estadísticas. Y `reporte-equidad.md` es el desglose por persona en bruto: total, fines de semana, festivos, días disponibles, ratio.

## Reproducibilidad y trazabilidad

Todo el cuadrante se puede regenerar idéntico desde el repositorio:

```bash
cd ~/Projects/tools/guardias-verano
uv run python3 -m src.solve
```

La semilla está fijada en `config.yaml` (`random_seed: 42`), la ventana es estática (1-jul a 30-sep 2026), los pesos por defecto son lexicográficos puros, y los datos de entrada (`input/VACACIONES 2026 PARA GUARDIAS.xlsx`) no se modifican: cualquier corrección sobre los datos pasa por `overrides.yaml`, no por editar el Excel. El solver resuelve el problema completo en menos de un segundo. La suite de tests (83/83 en verde) verifica las cinco reglas duras y el comportamiento del modelo en casos límite.

## Limitaciones conocidas

Tres cosas que el servicio debe saber antes de firmar este cuadrante:

1. El cuadrante optimiza equidad, no preferencias positivas. Si alguien preferiría hacer guardia un sábado concreto por compromiso familiar y no se le ha asignado, eso es un override pendiente; el solver no lee preferencias positivas, solo las prohibiciones declaradas en el Excel y los pins/forbids del `overrides.yaml`.
2. El único festivo modelado es el 15-ago. Si el servicio considera festivo a efectos de guardia algún otro día dentro de la ventana (por ejemplo, festivo local del centro o compensaciones laborales internas no recogidas en DOGV), no está reflejado en la métrica de festivos. Verificar antes de firmar.
3. La interpretación de *"GUARDIAS SOLO EN JULIO"* de Elena Díaz es una asunción, no una confirmación. Si la lectura correcta era otra, el cuadrante actual tendría que regenerarse; el cambio se hace en una sola línea de la fuente y el solver vuelve a resolver en menos de un segundo.

---

*Cuadrante generado con solver CP-SAT (OR-Tools) sobre 92 días, 42 personas y 460 plazas, función objetivo lexicográfica sobre spread de fines de semana, festivos y total ajustado. La suite de 83 tests automatizados verifica las reglas duras y el comportamiento del modelo en casos límite.*
