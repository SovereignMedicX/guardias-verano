# ¿Cómo se hizo el cuadrante de guardias? · Verano 2026

**Hospital La Fe · Servicio de Anestesia · Valencia**

Versión: 2026-05-29

Autores: Daniel Romero · Nuria García (coordinadora del servicio)

---

## Para qué es este documento

Este documento está dirigido a los 48 compañeros del servicio con guardias asignadas en el verano de 2026. Su propósito es uno solo: explicar con transparencia cómo se construyó el cuadrante, qué reglas se respetaron, cómo se resolvieron los conflictos cuando los había, y qué papel jugó la inteligencia artificial en el proceso. No es una justificación de decisiones tomadas a puerta cerrada. Es la descripción técnica de un proceso que, por primera vez en el servicio, puede recorrerse paso a paso y verificarse de forma independiente.

## El problema

Un cuadrante de verano involucra 92 días, 5 personas por día y 48 compañeros con vacaciones, días comprometidos y disponibilidades completamente distintas entre sí. El número de combinaciones posibles es astronómico. Hacerlo a mano garantiza errores difíciles de detectar y, lo que es más importante, no garantiza equidad: que el resultado parezca razonable no significa que sea el mejor posible, y sin una medida objetiva de "mejor", cualquier comparación entre personas se vuelve puramente subjetiva.

Por consiguiente, pasamos el problema a un modelo de optimización: las reglas son explícitas y las cifras son auditables.

## Las reglas que no se tocan

Antes de cualquier intento de equilibrio, hay restricciones que el modelo respeta de forma absoluta:

- **Cobertura**: exactamente 5 personas por cada uno de los 92 días.
- **Vacaciones**: cada persona queda excluida durante sus periodos; algunas tienen dos periodos separados y ambos se respetan.
- **Gap mínimo**: si alguien hace guardia un día, no puede hacer otra al siguiente. La libranza de 24 horas es obligatoria.
- **Días comprometidos**: días sueltos, distintos de las vacaciones, en los que una persona ha pedido no trabajar por circunstancias conocidas.
- **Fecha de incorporación**: los aspirantes A9 y A10 empiezan en julio y agosto respectivamente; no se les asigna guardia antes.
- **Víspera del 15 de agosto**: quien empiece vacaciones el 16 de agosto queda libre el día anterior.
- **Libranza pre-vacación**: si alguien sale de vacaciones un lunes o un domingo, el fin de semana previo queda completo libre.
- **Fin de semana libre tras vacaciones**: quien regresa de vacaciones en viernes no trabaja ese fin de semana.
- **Topes mensuales**: ninguna persona supera 6 guardias en un solo mes, para evitar concentración cuando otro mes queda vacío por vacaciones.
- **Cap global**: salvo excepciones negociadas explícitamente con coordinación, ninguna persona supera 10 guardias en toda la ventana.
- **Libranza diferida viernes**: quien trabaja un domingo tiene libre el viernes anterior de ese mismo fin de semana-calendario.

## El orden de prioridades: lo que hace justo el reparto

La equidad no se optimiza toda a la vez, y entender eso es lo que hace legible el resultado. El modelo trabaja en una cadena de 15 niveles ordenados: primero resuelve lo más importante, congela ese resultado y solo entonces trabaja en lo siguiente sin deshacer lo ya conseguido.

El principio es análogo al triage: antes de preguntar cuántas guardias totales tiene alguien, preguntamos si ha trabajado el mismo número de fines de semana que sus compañeros. Si la respuesta es no, se ajusta eso antes de cualquier otra cosa. Una vez igualados los fines de semana, se pasa a los festivos; una vez igualados los festivos, al total. Esta cadena lexicográfica garantiza que lo más valioso no se sacrifica nunca por lo secundario.

El motor de cómputo es CP-SAT de Google OR-Tools, un solver de satisfacción de restricciones con optimización entera, el mismo tipo de herramienta que usan los sistemas de planificación logística industrial. Le indicamos las reglas y qué consideramos justo; el motor descarta millones de combinaciones inviables y encuentra el mejor reparto posible en el tiempo disponible, que en nuestro caso es de 300 segundos por pasada.

## Cómo medimos la equidad

Tres métricas principales:

- **Spread de fines de semana**: la diferencia entre quien más y quien menos trabaja en sábados y domingos. En el cuadrante actual ese spread es **1**, el mínimo posible.
- **Spread de festivos**: la diferencia entre el máximo y el mínimo de festivos trabajados. El único festivo del periodo es el 15 de agosto (Asunción, sábado). El spread es también **1**.
- **Spread total**: la diferencia entre el máximo y el mínimo de guardias totales. Es **7**, con un rango de 4 a 11. Ese rango más amplio no es un fallo del modelo: refleja dos factores legítimos. El primero son las vacaciones heterogéneas: quien tiene un mes entero libre en agosto trabaja necesariamente más en julio o septiembre para que la cobertura se mantenga. El segundo es el factor de carga.

El **factor de carga** requiere una aclaración. Tres compañeros del servicio —Natalia García, Toño Abengoechea y Óscar Díaz— son coordinadores clínicos con menor carga asistencial. Por ese motivo, su cuota de guardias es aproximadamente dos tercios de la del resto: entre 6 y 7 guardias frente a las 10 habituales. El modelo incorpora ese factor en los cálculos de equidad; cuando compara la carga de estas tres personas con la del resto, normaliza por disponibilidad y cuota, de modo que su menor número total no distorsione las métricas del conjunto.

Una cuarta métrica, el **ratio guardias/días disponibles**, captura la equidad con más precisión que el total bruto porque tiene en cuenta cuántos días estuvo disponible cada persona: quienes tuvieron menos vacaciones no quedan automáticamente perjudicados. En el cuadrante actual ese ratio oscila entre 0,098 y 0,164, con una diferencia de 0,066 entre extremos.

## El índice de dureza

El cuadrante es justo en términos de fines de semana, festivos y totales. Sin embargo, la experiencia subjetiva de trabajar un cuadrante depende también de factores que los spreads agregados no capturan: cuántas guardias se concentran en una misma semana, si hay fines de semana consecutivos trabajados, o si alguien con pocas guardias las tiene todas agrupadas.

Para cuantificar eso construimos un índice de dureza que combina, sin pesos arbitrarios, cinco señales: densidad máxima de guardias en cualquier ventana de siete días, ratio de carga individual, número de fines de semana consecutivos con guardia, número de fines de semana-calendario afectados, y preferencias individuales no satisfechas. Cada señal genera un ranking propio; el índice es la media de esos rankings, técnica conocida como método Borda.

Esta auditoría es *ex post*: describe el cuadrante una vez generado, no lo decide. No presentamos ranking nominal porque no es el propósito de este documento; la función del índice es detectar si alguna persona acumula varios factores adversos simultáneamente, algo que los spreads no capturarían.

## Vuestras peticiones: el 98,2 %

A primeros de mayo pasamos un formulario. De las 48 personas del servicio, 33 enviaron preferencias: días que preferían no trabajar o, en algunos casos, días en los que sí querían hacerlo.

El sistema distingue entre preferencias **duras** (las primeras 5 que cada persona indicó, respetadas como restricción absoluta salvo que hicieran el problema sin solución) y **blandas** (hasta 5 adicionales, incorporadas como objetivo a optimizar después de fijar la equidad).

El resultado: 31 de las 33 personas con preferencias tienen todas las suyas satisfechas al 100 %. Las otras dos tienen una tasa del 80 % y del 60 % respectivamente; en ambos casos los días no satisfechos coincidían con jornadas de alta demanda simultánea, donde no había margen para atender a todos.

La media global de satisfacción de preferencias blandas es del **98,2 %**.

Hay 15 compañeros que no respondieron el formulario en plazo. Sus guardias se asignaron bajo los criterios generales de equidad, sin preferencias individuales que ponderar.

## La IA como caso pionero para el servicio

La IA transcribió las reglas del problema en un modelo matemático, exploró un espacio de soluciones demasiado grande para recorrerse a mano, cuantificó la equidad con métricas reproducibles y registró cada ajuste con una nota de auditoría trazable. Los 460 turnos se calcularon con una semilla fija —el número 42—: cualquier persona con acceso al código puede reproducir exactamente el mismo resultado a partir de los mismos datos.

Sin embargo, hay algo que la IA no hizo: decidir qué es justo. Las reglas las pusimos nosotros —la coordinación y el propio servicio a través del formulario—. Tampoco tomó decisiones clínicas sobre quién puede o no puede hacer una guardia; eso sigue siendo territorio humano.

La diferencia con años anteriores es concreta: tenemos un cuadrante cuya equidad no descansa en la percepción subjetiva de quien lo hizo, sino en cifras que cualquier compañero puede leer, cuestionar y verificar. Eso no tiene precio cuando el contexto es laboral y las consecuencias son reales para la vida de cada uno.

Estamos convencidos de que este tipo de herramienta tiene recorrido en la organización sanitaria más allá de las guardias de verano: planificación de rotaciones, distribución de procedimientos, auditoría de equidad en tareas docentes. Este cuadrante demuestra que es posible aplicar optimización combinatoria rigurosa a problemas de gestión clínica sin renunciar a la flexibilidad ni al criterio humano. El modelo no reemplaza el juicio; lo libera de hacer cálculos que no debería tener que hacer a mano.

## Transparencia y cierre

El cuadrante vigente es la versión del 29 de mayo de 2026. Durante el proceso de validación se realizaron siete ajustes puntuales coordinados entre la jefatura y coordinación, cada uno con su nota de auditoría. Esa trazabilidad no es un detalle técnico: es la garantía de que ningún cambio quedó sin documentar.

Si alguien tiene una objeción concreta sobre su asignación, estamos disponibles para revisarla. Las reglas son públicas y el cuadrante es reproducible; si alguien detecta un error, podemos verificarlo.

Gracias al servicio por responder el formulario. Los 33 que lo respondieron son la razón de que el 98,2 % de las preferencias esté incorporado en el cuadrante.

---

*Daniel Romero · Nuria García*
*Servicio de Anestesia · Hospital La Fe · Valencia · 2026-05-29*

---

## Anexo técnico

*Para quien quiera el detalle metodológico completo.*

### A1. Tamaño y parámetros

| Parámetro | Valor |
|-----------|-------|
| Personas en el pool | 48 |
| Días de ventana | 92 (1 jul a 30 sep 2026) |
| Turnos totales | 460 |
| Cobertura diaria | 5 personas/día |
| Semilla de reproducibilidad | 42 |
| Límite de tiempo por pasada | 300 segundos |
| Cap mensual (por persona) | ≤6 guardias/mes |
| Cap global (por persona) | ≤10 guardias en la ventana |
| Cupo duro de preferencias | 5 por persona |
| Cupo máximo de preferencias | 10 por persona (5 duros + 5 blandas) |

### A2. La cadena lexicográfica completa

| Nivel | Objetivo | Categoría |
|-------|----------|-----------|
| 1 | Spread de fines de semana (sáb + dom) | Equidad |
| 2 | Spread de festivos | Equidad |
| 3 | M1: spread absoluto ≤2 entre personas de alta disponibilidad y factor 1,0 | Equidad |
| 4 | Spread total ajustado por disponibilidad | Equidad |
| 5 | Spread de sábados | Equidad |
| 6 | Spread de domingos | Equidad |
| 7 | Spread de viernes | Equidad |
| 8 | B1: concentrar fines de semana-calendario (minimizar fines tocados) | Bienestar |
| 9 | B2: penalizar fines de semana consecutivos con guardia | Bienestar |
| 10 | Densidad máxima en ventana deslizante de 7 días | Bienestar |
| 11 | Preferencias blandas individuales (obj5) | Preferencias |
| 12 | Equidad de satisfacción entre personas con preferencias | Equidad |
| 13 | Equidad intra-mensual (spread ≤2 entre meses con ≥15 días disponibles) | Equidad |
| 14 | Cobertura temprana (minimizar personas sin guardia en 1-15 jul) | Cobertura |
| 15 | Gap 21 días (penalizar ventanas de 21 días sin guardia para personas disponibles) | Bienestar |

### A3. Restricciones duras del modelo

1. Cobertura diaria exacta: 5 personas por día.
2. Vacaciones: ninguna guardia durante periodos declarados (incluyendo personas con dos periodos separados).
3. Gap mínimo D+1: ninguna guardia al día siguiente de otra guardia.
4. Días comprometidos: ninguna guardia en días puntuales explícitamente excluidos.
5. Fecha de incorporación: ninguna guardia antes de la fecha de inicio declarada.
6. Preferencias duras (cupo 5 por persona): tratadas como restricción absoluta; degradadas a blandas automáticamente si hacen el problema sin solución, con registro en el reporte.
7. Tope mensual: máximo 6 guardias en cualquier mes de la ventana.
8. Cap global: máximo 10 guardias en toda la ventana (salvo total_target explícito negociado con coordinación).
9. Libranza pre-vacación: D+1 libre siempre; si la vacación empieza en lunes o domingo, el fin de semana previo completo queda libre.
10. Fin de semana libre post-vacación (F2): vacaciones que terminan en viernes implican sábado y domingo siguientes libres.
11. Víspera del 15 de agosto: quienes empiecen vacaciones el 16 de agosto tienen libre el día 15.
12. Libranza diferida viernes: guardia en domingo implica libre el viernes anterior del mismo fin de semana-calendario.

### A4. Métricas de equidad del cuadrante actual

| Métrica | Mín | Máx | Spread (máx − mín) |
|---------|-----|-----|---------------------|
| Fines de semana por persona | 2 | 3 | **1** |
| Festivos por persona | 0 | 1 | **1** |
| Guardias totales | 4 | 11 | **7** |
| Ratio guardias / días disponibles | 0,098 | 0,164 | 0,066 |

El mínimo de 4 guardias totales corresponde a una persona disponible únicamente en julio. El mínimo de ratio (0,098) corresponde a uno de los coordinadores clínicos con factor de carga reducido.

### A5. Índice de dureza

Las cinco métricas que componen el índice son: densidad máxima en ventana de 7 días, ratio de carga individual, número de fines de semana consecutivos con guardia, número de fines de semana-calendario distintos con al menos una guardia, y número de preferencias blandas no satisfechas. El índice es la media aritmética de los puestos Borda en cada métrica (puesto 1 = persona más perjudicada). No hay pesos arbitrarios: cada métrica vale igual.

Esta auditoría es orientativa. No se presentan nombres individuales en este documento; la función del índice es detectar patrones sistémicos, no señalar personas concretas.

### A6. Satisfacción de preferencias

| Concepto | Valor |
|----------|-------|
| Personas en el pool | 48 |
| Personas que respondieron el formulario | 33 |
| Personas con 100 % de preferencias satisfechas | 31 |
| Media global de satisfacción blanda | **98,2 %** |

### A7. Festivo verificado

El único festivo del periodo 1 jul a 30 sep 2026 es el **15 de agosto (Asunción de la Virgen)**, que cae en sábado. Fuentes verificadas:

- BOE-A-2025-21667 — Resolución de la Subsecretaría por la que se publica la relación de fiestas laborales para el año 2026.
- Decreto 100/2025, de 1 de julio, del Consell — calendario laboral de la Comunitat Valenciana para 2026 (DOGV).

Los festivos locales de Valencia capital (Sant Vicent Màrtir, 22 de enero; Lunes de San Vicente Ferrer, 13 de abril) caen fuera de la ventana. No hay festivos autonómicos de la CV en julio ni en septiembre dentro del periodo.

### A8. Reproducibilidad y trazabilidad

El cuadrante es reproducible a partir de cuatro ficheros: datos de vacaciones (`VACACIONES 2026 PARA GUARDIAS.xlsx`), configuración del modelo (`config.yaml`), preferencias individuales (`preferencias.yaml`) y ajustes manuales (`overrides.yaml`). La semilla 42 garantiza que CP-SAT produce exactamente el mismo resultado en cada ejecución con los mismos datos de entrada.

Cada ajuste manual —pines y prohibiciones añadidos por la coordinación durante la validación— tiene su entrada en `overrides.yaml` con una nota de auditoría que incluye la razón del cambio y la fecha. El registro recoge 7 ajustes de coordinación realizados entre el 28 y el 29 de mayo de 2026.

---

*v. 2026-05-29 · Cuadrante generado con CP-SAT (Google OR-Tools) · ✦ Diseñado con Claude Code · gracias*
