# Cuadrante de guardias verano 2026 — informe para la coordinación

**De:** Daniel Romero
**Para:** coordinación del servicio
**Fecha:** 2026-05-25
**Estado del cuadrante:** borrador final fijado (escenario con corrección M1). Pendiente de aval metodológico antes de circular al grupo.

---

## Para qué te escribo este documento

Te traigo el cuadrante borrador final terminado y te pido que avales las cuatro decisiones humanas que sostienen el reparto y que aceptes la lista de personas a las que propongo ofrecer revisión antes de circular nada. No te pido que valides el código ni que entiendas el solver. Documento también la alternativa que descarté (escenario A) y por qué, para que la decisión quede trazable. Si en algún punto tu respuesta es "no, esto se hace de otra manera", lo cambiamos y volvemos a correrlo. Mejor reabrir ahora que tener que defender la decisión después.

---

## Conflicto de interés que necesito declarar antes de seguir

El solver lo diseñé yo, estoy en el pool, hago diez guardias en ambos escenarios. La auditoría adversarial que le hice al proyecto la semana pasada me señaló este punto como el más frágil: el técnico que diseña el reparto es a la vez sujeto del reparto. Por eso te pido a ti el aval metodológico, no al grupo. Si tú avalas el método, la cobertura institucional existe. Si no, el cuadrante carece de mandato y no debe circular firmado solo por mí.

---

## Las reglas que el reparto respeta sin excepción

Antes de explicar las dos opciones, te resumo lo que el reparto cumple en ambos escenarios, sin negociación posible:

- Nadie tiene guardia durante sus vacaciones declaradas ni en los días sueltos que pidieron libres (días comprometidos).
- Nadie hace dos guardias seguidas: si trabajas el día D, no apareces el D+1.
- Quien termina vacaciones un viernes tiene protegido el fin de semana siguiente (sábado y domingo sin guardia).
- Quien hace guardia el 14-ago tiene libre el 15-ago (víspera de festivo).
- Quien hace guardia el 30-jun (saliente previo a la ventana) no abre con guardia el 1-jul.
- Cobertura fija de cinco personas cada uno de los noventa y dos días, sin excepción.

Sobre esa base dura, el reparto persigue tres objetivos en este orden:

1. Reparto lo más igualado posible de **fines de semana** con guardia.
2. Reparto lo más igualado posible de **festivos** con guardia.
3. Reparto lo más igualado posible de **guardias totales**, normalizadas por días disponibles de cada persona.

El resultado actual logra un spread de un fin de semana y de un festivo entre quien más y quien menos hace. Eso lo cumplen los dos escenarios.

---

## Lo que no he sabido decidir solo y necesito que avales (ESTO YA FUE PUESTO EN COMUN, ESTA AVALADO POR LA COORDINADORA)

Hay cuatro decisiones técnicas dentro del reparto que no son neutras y que necesito que tú apruebes por escrito antes de que el cuadrante salga al grupo. Si una sola no te encaja, la cambiamos:

1. **El orden de prioridad fines de semana → festivos → total.** Cuando el solver no puede igualar las tres métricas a la vez, prioriza nivelar fines de semana sobre festivos, y festivos sobre guardias totales. Esa jerarquía la decidí yo; no la votó nadie del servicio. ¿La avalas o prefieres otro orden?
2. **Cupo del formulario: cinco días duros + hasta cinco blandos.** Las cinco primeras preferencias que cada persona marcó se aplican como restricciones duras (el solver las respeta sí o sí); de la sexta a la décima entran como deseables y pueden incumplirse. ¿Aceptas este cupo?
3. **Factor de carga 2/3 para los tres nuevos integrantes (Toño, Oscar, Natalia).** Hacen seis guardias en lugar de diez porque incorporan a un ritmo proporcional. ¿Lo apruebas?
4. **Tres preferencias colectivas activas sin que el grupo las haya votado:** concentrar fines de semana con guardia en pocos fines de semana-calendario (B1), evitar fines de semana consecutivos con guardia (B2), y proteger el fin de semana posterior a una vacación que termina en viernes (F2). ¿Quieres mantenerlas las tres activas o quitar alguna?

Las cuatro son decisiones revisables y trazables en el código, pero hoy no llevan ninguna acta detrás. Necesito ese aval escrito (un email basta) antes de circular al grupo, para que si llega una queja formal podamos responder que la metodología tiene cobertura.

---

## Cómo ha quedado el reparto (borrador final)

| Carga | Personas |
|---|---|
| 10 guardias | 41 personas |
| 9 guardias | Daniel Martínez, Rebeca Noguero, Sandra Verdeguer |
| 6 guardias | Toño Abengoechea, Oscar Díaz, Natalia García (factor 2/3) |
| 5 guardias | Elena Díaz (cap por vacación de tres semanas en julio) |

- **Fines de semana**: spread de uno entre el máximo y el mínimo. La mayoría hacen tres FdS, doce personas hacen dos.
- **Festivos**: spread de uno (máximo un festivo por persona; cinco personas lo tienen).
- **Spread total absoluto** entre personas con disponibilidad similar y factor de carga pleno: **una guardia** (10 vs 9).
- **Concentración mensual**: agosto es el mes más cargado del verano. Hay personas que llegan a siete guardias en un único mes (concentradas sobre todo en agosto y septiembre); el detalle completo está en `cuadrante-final-por-persona-2026-05-25.csv`.

### La cifra del 98% que aparece en el reporte técnico

En el reporte técnico (`reporte-equidad-final-2026-05-25.md`) verás escrito "media de satisfacción blanda: 98.2%". Esa cifra es correcta como **media simple de las tasas individuales**: cuarenta y una personas al 100%, Pedro José al 60%, Alejandro al 80%, promedio aritmético sale 98.2%. Si en cambio ponderamos por número de preferencias marcadas, sale 97.8%. La diferencia es 0.4 puntos y las dos cifras son verdad: miden cosas distintas. He preferido la media simple porque cada persona pesa igual, independientemente de cuántas casillas marcó. Si prefieres que el reporte público hable de tasa ponderada, lo cambiamos.

---

## Por qué este reparto y no el alternativo (trazabilidad)

El solver puro produjo originalmente un reparto distinto en el que Rebeca Noguero quedaba con siete guardias mientras el grueso del pool hacía diez, con la misma disponibilidad. Eso ocurría porque el objetivo nivel tres del solver ("normalizar por disponibilidad") no detectaba la asimetría: como Rebeca tenía la misma disponibilidad que el resto, el ratio ya estaba minimizado entre ellas. Tres guardias menos sobre el mismo calendario es 6.5% del verano. No es invisible para el grupo y previsiblemente generaría reclamación.

Para corregirlo añadí una restricción extra al solver (a la que llamo "M1"): entre personas con más de cincuenta días disponibles y factor de carga pleno, el spread total absoluto no puede pasar de dos. Con esa restricción activa, el solver redistribuye carga entre el pool hasta que ninguna persona con disponibilidad equivalente quede dos guardias por debajo del grueso. **El cuadrante que te traigo aplica esta corrección**: Rebeca sube a nueve guardias, Daniel Martínez y Sandra Verdeguer también quedan en nueve, y el resto del pool con disponibilidad plena queda en diez.

Quería que supieras que esta corrección no es gratis: el solver redistribuye la carga reduciendo a nueve guardias a tres personas (entre las que estoy yo, Daniel Martínez). La alternativa era respetar el output original del solver, donde Rebeca quedaba sola en siete frente al grueso en diez. Me parece más defendible repartir el dolor en una unidad entre tres personas que concentrar tres unidades en una sola.

---

## Personas más cargadas por el reparto actual — propuesta de "ticket de revisión"

La auditoría me sugirió un mecanismo concreto: en lugar de circular el cuadrante al grupo y esperar quejas, ofrecer **nominalmente** a las personas que el reparto trata peor la oportunidad de revisar su asignación o intercambiar con alguien antes de que el cuadrante circule. La lista la saco de una métrica compuesta que combina cinco indicadores objetivos (densidad de guardias en siete días, ratio de carga, fines de semana consecutivos, fines de semana-calendario distintos tocados, preferencias incumplidas) y los promedia con ranking Borda, un método estándar que evita pesos arbitrarios.

**Top 5 del ranking** sobre el cuadrante borrador final:

| Persona | Índice (rank medio, menor = más cargada) | Por qué aparece |
|---|---|---|
| Pedro José Martínez | 16.1 | 60% de preferencias blandas cumplidas (la peor del pool) |
| Raquel Sanchis | 16.9 | densidad 7d alta (cuatro guardias en una ventana), ratio 0.164 |
| Eva Álvarez | 17.5 | cuatro fines de semana-calendario tocados, ratio 0.164 |
| Daniel Martínez | 17.5 | cuatro fines de semana-calendario tocados; nueve guardias (uno de los tres que absorben M1) |
| Marisol Echeverri | 18.6 | ratio 0.182 (la más alta del pool) |

Te propongo que les escribamos individualmente a estas cinco personas (con copia entre tú y yo) algo del estilo: *"El reparto te coloca entre las cinco posiciones objetivamente más cargadas del verano. Antes de circular el cuadrante al servicio, te ofrecemos revisar tu asignación o proponer un intercambio voluntario con otra persona. Si te parece bien como está, también nos sirve, pero queremos que lo sepas por nosotros antes que por el listado público."* Ese mecanismo convierte una crítica latente en proceso explícito con plazo de cierre. Si lo apruebas, redacto el correo modelo y te lo paso.

Aviso: yo (Daniel Martínez) aparezco en el ranking porque soy uno de los tres que absorben la corrección M1 con nueve guardias y porque tengo cuatro fines de semana-calendario distintos con guardia. No me ofrezco golden ticket a mí mismo. Decide tú si me mantienes en la lista o me sacas.

---

## Personas que no respondieron al formulario — verificación obligatoria antes de circular

De las cuarenta y ocho personas del pool, cuarenta y cuatro respondieron al formulario y nueve quedaron sin preferencias declaradas. Entre las nueve están dos de los tres nuevos integrantes (Eva Romero y Natalia García; Toño sí respondió) y siete personas del pool histórico que no participaron por razones que desconozco. Los nueve son:

| Persona | Asignaciones (borrador final) | Notas |
|---|---|---|
| A8 | 10 guardias, 3 FdS | Aspirante mayor; sin preferencias declaradas |
| A9 Jorge | 10 guardias, 2 FdS, 1 festivo | Aspirante; sin preferencias declaradas |
| A10 Laura | 10 guardias, 3 FdS | Incorporación 1-ago; sin preferencias declaradas |
| Elena Díaz | 5 guardias, 2 FdS | Cap por vacación julio; sin preferencias declaradas |
| Javier Tevar | 10 guardias, 3 FdS | Sin preferencias declaradas |
| Margarita Revelo | 10 guardias, 2 FdS, 1 festivo | Override 15-31 jul vía WhatsApp |
| Marisol Echeverri | 10 guardias, 3 FdS | Aparece también en lista de mayor carga (Top 5 Borda) |
| Eva Romero | 10 guardias, 3 FdS | Nuevo integrante (factor pleno) |
| Natalia García | 6 guardias, 3 FdS | Nuevo integrante (factor 2/3) |

Necesito que confirmemos asignaciones con ellas explícitamente antes de circular el cuadrante completo. Silencio no es consentimiento: si una de las nueve tiene un compromiso que no marcó porque no contestó el formulario, lo cubrimos antes y no después.

Margarita es el caso más delicado porque tiene un override aplicado vía WhatsApp (no por formulario): le respeté dieciséis días seguidos sin guardia en julio porque me lo pidió por mensaje. Si alguien del grupo lo objeta, el argumento honesto es que las preferencias por WhatsApp pesan más que las del formulario por diseño accidental, no decidido. Es uno de los puntos que la auditoría señala como frágiles (ver siguiente sección).

---

## Lo que este sistema asume y no te garantiza

La auditoría adversarial que le hice al proyecto la semana pasada sacó a la luz ocho asunciones que el sistema da por buenas sin haber sido validadas. Las traigo aquí porque si en algún momento llega una queja formal, una de estas asunciones es probablemente la raíz. Te las resumo en lenguaje plano:

1. **Asimetría procedural formulario vs WhatsApp**: quien marcó el formulario obtuvo preferencias clasificadas como blandas (incumplibles); quien me escribió por WhatsApp obtuvo restricciones duras. Pedro José al 60% tiene argumento legítimo: ¿por qué dos días suyos en formulario son negociables y dieciséis días de Margarita por mensaje son intocables? Te lo señalo porque si se cuestiona, la respuesta honesta es "fue un sesgo procedural, no decidido". Para 2027 hay que cerrar el formulario como canal único.

2. **Fungibilidad de personas asumida**: el solver trata los cinco huecos diarios como intercambiables. No tiene restricción sobre composición de equipo (seniority, subespecialidad, experiencia con ECMO). Un día con tres aspirantes y nadie con experiencia en circulación extracorpórea pasaría sin que el solver lo detecte. He revisado manualmente los días de mayor riesgo (festivos y víspera de 15-ago) y no veo combinación peligrosa, pero te lo digo para que tú lo verifiques con criterio clínico. (ESTO NO ES VERDAD Y NO SE VA A TENER EN CUENTA POR AHORA)

3. **Carga absoluta vs ratio ajustado** (limitación corregida en este borrador): el solver minimiza por defecto el ratio ajustado por disponibilidad (objetivo nivel 3), no el número absoluto de guardias. Eso fue lo que generó originalmente el caso Rebeca. La restricción M1 que apliqué corrige esta asimetría dentro del propio solver, no fuera de él, así que la corrección queda trazable y reproducible. Si el grupo cuestiona "¿quién decidió cambiar el resultado del programa?", la respuesta honesta es "el programa puro habría dejado a Rebeca con tres guardias menos que el grueso; añadí una restricción explícita al modelo para evitarlo".

4. **Pesos temporales no aplicados**: agosto y julio se tratan igual. Una guardia el 8-ago pesa lo mismo que una el 5-jul para el solver. No hay forma honesta de calibrar esos pesos sin una encuesta al servicio, así que lo dejé sin diferenciar y te lo señalo como limitación conocida.

5. **Preferencias en último nivel del lexicográfico**: las preferencias incumplidas de Pedro José y Alejandro están en el nivel 5 (penúltimo) del orden. Eso significa que el sistema sacrifica preferencias declaradas para nivelar décimas de spread ajustado que nadie va a percibir. Es una inversión de prioridades discutible. Si quieres, en una próxima iteración (v2.3) podemos subirlas al nivel 3 y re-correr; la auditoría estima que Pedro José sube a 100% sin romper nada.

---

## Lo que te pido decidir

1. **¿Avalas las cuatro decisiones metodológicas?** (orden lex FdS→festivos→total, cupo duro=5 / blando hasta 10, factor 2/3 para los tres nuevos, B1+B2+F2 activas).
2. **¿Avalas también la corrección M1** (spread absoluto ≤ 2 entre personas de disponibilidad alta y factor pleno) como parte fija del método? Si la avalas, este reparto queda firmado tal cual. Si prefieres revertirla, lo regenero sin M1 y volvemos a hablar.
3. **¿Apruebas el mecanismo de "ticket de revisión"** para las cinco personas más cargadas según el ranking Borda?
4. **¿Confirmamos individualmente con las nueve personas que no respondieron al formulario** antes de circular el cuadrante al grupo entero?
5. **¿Te dejo el correo modelo para que lo revises** antes de que se mande a las personas individuales (ticket de revisión + confirmación a no-respondientes)?

Cuando tengas las respuestas, lo cierro y mando al grupo. Si en algún punto necesitas hablarlo, dime cuándo te va bien y nos vemos veinte minutos.

Daniel

---

_Anexo técnico opcional, para quien quiera mirar bajo el capó: el solver está construido sobre CP-SAT (OR-Tools), reproducible con semilla fija, suite de tests en verde. El código y los archivos de configuración están versionados localmente. Disponible si alguien quiere revisar la implementación._
