# Mensaje de WhatsApp — difusión del formulario de preferencias

*Texto listo para copiar y pegar en el grupo del servicio. Formato WhatsApp:
los `*asteriscos*` se renderizan como negrita. Sustituye `[enlace]`,
`[fecha de cierre]` y firma antes de enviar.*

---

## Versión principal (recomendada)

```
Hola a todos 👋

Este verano vamos a hacer el cuadrante de guardias (julio, agosto y septiembre) intentando tener en cuenta vuestras preferencias. Os explico cómo va a funcionar.

*Cómo se reparte*
El reparto lo hace un programa que, antes que nada, asegura lo justo: que todos tengáis un número parecido de fines de semana y de festivos, y una carga total equilibrada según los días que cada uno esté disponible (descontando vacaciones). Sobre esa base equitativa, intenta además respetar lo que cada uno pida.

*Lo que podéis pedir*
Si hay días en los que preferiríais tener guardia, o días en los que preferiríais NO tenerla, indicádlo en este formulario:

[enlace]

Podéis apuntar hasta *10 días* en total, mezclando los que queráis y los que no, como prefiráis.

⚠️ *El orden importa.* Los *5 primeros* días que indiquéis están garantizados. Del 6º en adelante también cuentan, pero pueden ceder si chocan con la equidad del cuadrante. Así que poned primero los que más os importen.

*Tres cosas importantes*
• Es *voluntario*. Si no lo rellenáis, el cuadrante se hace igual con los criterios de siempre.
• Las *vacaciones* que ya tenéis apuntadas se respetan de todas formas — no hace falta repetirlas aquí.
• Al enviar el formulario os llegará un correo con un enlace para *editar* vuestra respuesta. *Guardad ese correo* por si queréis cambiar algo antes del cierre. Si lo perdéis, escribidme.

*Plazo:* [fecha de cierre].

Cualquier duda, me decís.
[firma]
```

---

## Versión corta (si el grupo prefiere algo más breve)

```
Hola a todos 👋

Este verano haremos el cuadrante de guardias intentando tener en cuenta vuestras preferencias.

El programa reparte de forma equitativa (fines de semana, festivos y carga total parecidos para todos, según disponibilidad) y, encima de eso, intenta respetar lo que pidáis.

En este formulario podéis indicar hasta *10 días* en los que queréis o NO queréis guardia:

[enlace]

⚠️ Poned primero los que más os importen: los *5 primeros están garantizados*; del 6º en adelante pueden ceder si chocan con la equidad.

Es *voluntario*. Las vacaciones ya apuntadas se respetan solas. Y guardad el correo de confirmación: lleva un enlace para editar vuestra respuesta.

*Plazo:* [fecha de cierre]. Dudas, me decís.
[firma]
```

---

## Notas para Daniel (no enviar — solo guía interna)

**Por qué el texto dice "pueden ceder" y no "se respetan todos":**
fidelidad al solver. Los 5 primeros días entran como restricción dura
(forbid/pin) → garantizados salvo imposibilidad física (p. ej. el día ya está
bloqueado por vacaciones). Del 6º en adelante son blandos: entran al objetivo
con peso decreciente y pueden no cumplirse si compiten con la equidad o con
otro compañero. Prometer "todos se respetan" sería falso y generaría quejas
cuando un blando no salga.

**Qué deliberadamente NO se explica:**
- La jerarquía lexicográfica completa (fines de semana → festivos → total →
  bienestar → preferencias). Es ruido para el grupo; basta con "primero lo
  justo, luego vuestras preferencias".
- El umbral de los 5 duros / 10 máx en términos técnicos (cupo, slack). Se
  traduce a "5 garantizados, 10 en total".
- Que el orden de los 5 duros es indiferente entre sí. Decir "poned primero los
  que más os importen" cubre el caso útil (los blandos) sin confundir.

**Sobre los emojis:** he incluido un 👋 y un ⚠️ porque en un grupo de WhatsApp
de servicio suavizan el tono y marcan el aviso clave. Si prefieres un registro
más sobrio, quítalos — el texto funciona igual sin ellos.

**Aclaración que quizá surja en el grupo:** "¿y si dos pedimos el mismo día?"
Respuesta corta: el programa lo resuelve buscando el reparto más equitativo
posible; si ambos lo pedís como duro y solo cabe uno, prevalece la factibilidad
del cuadrante y el resto de la equidad. No hace falta meter esto en el mensaje;
tenlo a mano por si preguntan.
