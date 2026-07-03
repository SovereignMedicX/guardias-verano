# Formulario Google Forms — Preferencias de guardia verano 2026

*Documento de montaje y diseño del formulario. Versión: v2.1.*
*Fuente de verdad alineada con `src/parse_preferencias.py` (DEFAULT_COLUMN_MAP) y `src/model_v2.py` (niveles duro/blando).*

---

## 0. Regla de oro antes de empezar

En Google Forms, **el título de cada pregunta se convierte en la cabecera de columna del CSV exportado**, y el parser hace match **exacto carácter a carácter** contra esos nombres. Copia los textos marcados como "Título exacto" / opciones tal cual aparecen aquí. No los reformules ni les cambies tildes, mayúsculas o espacios — si difieren, el parser descarta esos datos con un `WARN`.

---

## 1. Objetivo del formulario

Recoger las preferencias individuales de las **45 personas del servicio** sobre
días sueltos en los que prefieren tener guardia o no tenerla durante la
ventana **1-jul a 30-sep 2026**.

Las preferencias son **opcionales**: quien no rellene el formulario
simplemente no tiene preferencias declaradas y el cuadrante se genera con
los criterios de equidad habituales.

**Cupo único por persona:** cada persona dispone de **10 días** en total,
repartidos libremente entre días que quiere tener guardia y días que prefiere
no tener.

- **Primeros 5 días → duros (garantizados).** Se inyectan como restricción
  binaria (forbid/pin). El **orden entre ellos NO importa**: los 5 pesan igual.
- **Días 6 a 10 → blandos.** Entran al objetivo del solver con un **peso
  decreciente por posición** (`weight = n_lista − rank`). Aquí **el orden SÍ
  importa**: si el solver no puede respetar todos, ceden primero los últimos.

---

## 2. Estructura del formulario

El formulario recoge **una fila por persona** con **10 bloques fijos** de
preguntas (`Fecha 1`/`Tipo 1` … `Fecha 10`/`Tipo 10`), todos opcionales salvo
el primero. El parser auto-detecta este formato "wide", despivota cada fila en
una preferencia por bloque y usa el **número de bloque como orden de prioridad**
(bloque 1 = máxima prioridad).

> ⚠️ **Por qué NO se usa el bucle de secciones (diseño anterior, descartado
> 2026-05-22):** Google Forms **sobrescribe** el valor de una pregunta cuando
> se visita varias veces en el mismo envío. El diseño de "bucle" (Sección
> "Añade un día" → "¿otro?" → vuelve a la misma sección) hacía que cada vuelta
> pisara la fecha/tipo anterior: **solo se guardaba la última preferencia**.
> Los 10 bloques fijos son preguntas distintas, así que cada una conserva su
> valor.

Alternativa considerada y descartada: tabla/grid de fechas en una sola fila.
Descartada porque Google Forms no admite grids con validación de fecha.

---

## 3. Instrucciones de montaje paso a paso

### Paso 1 — Crear el formulario y ajustes globales

1. Ve a [forms.google.com](https://forms.google.com) → **Formulario en blanco**.
2. **Título:** `Preferencias de guardia verano 2026`
3. **Descripción** (texto de presentación). Pega esto:

   ```
   ¿Hay días este verano en los que preferirías tener guardia, o días en los que preferirías no tenerla? Este formulario es tu oportunidad de indicarlo.

   CÓMO FUNCIONA:
   Puedes apuntar hasta 10 días en total. Puedes mezclar días que quieras tener guardia y días que prefieras no tener — como quieras repartirlos.

   Los primeros 5 días que indiques están GARANTIZADOS en el cuadrante (entre esos 5, el orden no importa: todos pesan igual).

   A partir del 6º día, las preferencias también se tienen en cuenta, pero pueden ceder si hay conflicto con la equidad global. Aquí SÍ importa el orden: pon antes los que más te interesen, porque si no se pueden respetar todos, cederán primero los últimos.

   Las vacaciones que ya tienes apuntadas se respetan de todas formas, no hace falta que las repitas aquí.

   Rellenar el formulario es voluntario. Si no lo rellenas, el cuadrante se hará igual con los criterios de equidad habituales.

   Plazo: [PON AQUÍ LA FECHA DE CIERRE]. Cualquier duda, escríbeme.
   ```

4. Engranaje **⚙ Configuración** (arriba a la derecha):
   - Pestaña **Respuestas**:
     - **Recopilar direcciones de correo** → activa **"Enlace de confirmación de respuesta"** (es lo que permite editar — clave para Opción A).
     - **Permitir editar la respuesta tras enviarla** → **Activado**. ← obligatorio.
     - **Limitar a 1 respuesta** → **Desactivado**.
   - Pestaña **Presentación**:
     - **Mostrar barra de progreso** → **Activado**.
     - **Mensaje de confirmación** → pega el texto del Paso 6.

---

### Paso 2 — Sección 1: Identificación (la primera, ya existe)

**Pregunta 1 — obligatoria**
- Tipo: **Respuesta corta**
- **Título exacto** (cópialo literal — será la columna del CSV):

  ```
  Nombre completo
  ```

  > Verificado contra el CSV de prueba (2026-05-21): Google Forms genera la
  > columna con este título exacto, y el parser ya está alineado a él
  > (`DEFAULT_COLUMN_MAP["nombre"] = "Nombre completo"`). La persona no necesita
  > saber "cómo aparece en el cuadrante" — el cotejo contra el pool lo hace el
  > parser (ver más abajo).

- **Descripción** (icono ⋮ → "Mostrar descripción"):

  ```
  Escribe tu NOMBRE y tu PRIMER APELLIDO, en mayúsculas. Por ejemplo: MARIA FERNANDEZ. Si tu primer apellido se repite con un compañero, el nombre nos basta para distinguiros.
  ```

- Marca **Obligatoria**.

  > **Cómo se coteja con el pool (automático, no requiere acción de la persona):**
  > el parser (`match_persona`) normaliza el nombre escrito y lo casa contra el
  > pool de 45 ignorando **mayúsculas, tildes y ñ**, y tolerando:
  > - un **apellido de más** (`MARIA FERNANDEZ LOPEZ` → `MARIA FERNANDEZ`), y
  > - un **segundo apellido omitido** (`AITOR GARCIA` → `AITOR GARCIA NAVARRO`).
  >
  > Si no encuentra match exacto pero hay un candidato muy parecido (typo),
  > emite un `WARN` con la **sugerencia** (`'MARIA FERNANDES' → ¿quisiste decir
  > 'MARIA FERNANDEZ'?`). Daniel corrige esos casos a mano en `preferencias.yaml`.
  > Un solo nombre sin apellido (`AITOR`) **no** casa (demasiado ambiguo) — se
  > revisa manualmente. Ver §9.

---

### Paso 3 — Los 10 bloques de día (en la MISMA sección de identificación)

> **NO crees secciones nuevas ni lógica condicional.** Todo va en una sola
> sección, una pregunta debajo de otra. Cada bloque son **tres preguntas**:
> `Fecha`, `Tipo de preferencia` e (opcional) `¿Cuánto te importa…?`. Hay 10
> bloques. **Los títulos se repiten idénticos en los 10 bloques** — Google Forms
> los exporta como columnas repetidas y el parser las lee **por posición**, así
> que no hace falta numerarlas (`Fecha 1`, `Fecha 2`…). El atajo de montaje es
> precisamente **duplicar** el bloque 1 nueve veces sin renombrar nada.

**El bloque 1 es obligatorio; los bloques 2-10 son opcionales.**

Para **cada** bloque de 1 a 10, crea estas preguntas (mismos títulos en todos):

**Pregunta — Fecha**
- Tipo: **Fecha** (sin hora).
- **Título exacto** (idéntico en los 10 bloques):

  ```
  Fecha
  ```

- Descripción (solo en el bloque 1, opcional en el resto):

  ```
  Elige una fecha entre el 1 de julio y el 30 de septiembre de 2026.
  ```

- Validación de respuesta (⋮ → "Validación de respuestas"):
  - `La fecha es posterior a` → `30/06/2026`
  - *(El parser descarta con WARN cualquier fecha fuera de ventana, así que la
    validación es red de seguridad, no crítica.)*

- **Obligatoria solo en el bloque 1.** Bloques 2-10: **NO** obligatoria.

**Pregunta — Tipo de preferencia**
- Tipo: **Opción múltiple** (radio).
- **Título exacto** (idéntico en los 10 bloques):

  ```
  Tipo de preferencia
  ```

- **Opciones — cópialas LITERAL, el parser las compara carácter a carácter:**

  ```
  Prefiero NO tener guardia ese día
  ```
  ```
  Sí quiero guardia ese día
  ```

- Sin opción "Otro". **Obligatoria solo en el bloque 1.** Bloques 2-10: NO.

  > ⚠️ Crítico: estos dos textos deben coincidir exactamente con lo que espera
  > el parser (`signo_negativa_value` y `signo_positiva_value` en
  > `DEFAULT_COLUMN_MAP`). Si pones, p. ej., "Me viene bien tener guardia ese
  > día" en vez de "Sí quiero guardia ese día", el parser descartará todas las
  > preferencias positivas.

**Pregunta — Importancia (opcional, orientativa para Daniel)**
- Tipo: **Opción múltiple** (radio). **NO** obligatoria en ningún bloque.
- **Título exacto:** `¿Cuánto te importa esta preferencia?`
- Opciones: `Mucho — es importante para mí` / `Algo — si se puede, mejor` /
  `Poco — si no puede ser, no pasa nada`.
- El parser **ignora** esta columna; sirve a Daniel para reordenar blandos a mano.

**Orden = prioridad (posicional).** El bloque 1 es la preferencia más
prioritaria, el 10 la menos. Los 5 primeros bloques rellenados son **duros**
(garantizados); del 6º en adelante, blandos con peso decreciente. El parser usa
el **orden de las columnas** (bloque 1 = primera terna Fecha/Tipo/Importancia),
no el orden de envío.

> **Atajo de montaje:** crea el bloque 1 completo (Fecha + Tipo + Importancia),
> luego usa el botón **Duplicar** de cada pregunta 9 veces. **No renombres** las
> copias: los títulos repetidos son justo lo que el parser espera leer por
> posición.

---

### Paso 4 — Confirmación (sección final)

Añadir sección. Título: `¡Listo, hemos recibido tus preferencias!`

Descripción (sin preguntas):

```
Gracias por rellenarlo. Tus preferencias se tendrán en cuenta al hacer el cuadrante.

Si necesitas cambiar algo, usa el enlace de edición del correo de confirmación que te acabamos de enviar. Guarda ese correo por si lo necesitas más adelante.

Si tienes algún problema o no encuentras el correo, escríbeme.
```

(No hay navegación condicional ni saltos de sección: el formulario es lineal,
una sola sección de preguntas seguida de esta confirmación.)

---

### Paso 5 — Mensaje de confirmación (⚙ Configuración → Presentación)

```
Tus preferencias se han registrado. Revisa tu correo: te hemos enviado un enlace por si quieres editarlas más adelante. Guárdalo.
```

---

### Paso 6 — Verificar el flujo ANTES de difundir

1. Pulsa **Vista previa** (icono 👁).
2. Rellena una respuesta de prueba con **2 días** (uno negativo en el bloque 1,
   uno positivo en el bloque 2) a nombre `PRUEBA TEST`. Deja vacíos los bloques
   3-10.
3. Ve a **Respuestas → ⋮ → Descargar respuestas (.csv)**. Guárdalo en `input/preferencias-test.csv`.
4. Verifica que la cabecera del CSV contiene estas columnas (los títulos de
   `Fecha` y `Tipo de preferencia` aparecen **repetidos 10 veces**, eso es lo
   correcto):
   - `Nombre completo`
   - `Fecha` (×10)
   - `Tipo de preferencia` (×10)
   - `¿Cuánto te importa esta preferencia?` (×10, ignorada por el parser)
5. Ejecuta el parser en modo prueba:

   ```bash
   uv run python3 -m src.parse_preferencias \
       --csv input/preferencias-test.csv \
       --output /tmp/pref-test.yaml \
       --cupo-duro 5 --cupo-max 10
   ```

   Debe imprimir `INFO: CSV en formato wide (10 bloques por persona). Leyendo
   por posición` y, para la respuesta de prueba, generar **2 preferencias** (no
   1). Si solo aparece 1, el formulario tiene el bucle viejo. Si no aparece
   ningún `WARN` de signo, el montaje es correcto. (Un `WARN` de nombre no
   reconocido es normal con nombres de prueba — se revisa a mano.) **Borra la
   respuesta de prueba** antes de difundir.

> **Formato de fecha:** Google Forms exporta la fecha según la configuración
> regional de la cuenta. El parser espera ISO (`2026-07-15`). Si el CSV de
> prueba sale como `15/07/2026` o `07/15/2026`, hay que añadir un preprocesado
> de fecha al parser (cambio pequeño). El Paso 6 sirve precisamente para
> detectarlo antes de difundir.

---

## 4. Configuración del formulario (resumen)

| Ajuste | Valor |
|--------|-------|
| Título | *Preferencias de guardia verano 2026* |
| Descripción | Ver Paso 1 |
| Recoger correo electrónico | **No** como dato (el nombre es la clave), pero **sí** activar "Enlace de confirmación de respuesta" para permitir edición |
| Limitar a 1 respuesta | **Desactivado** — la edición reemplaza el envío original |
| Mostrar barra de progreso | **Activado** |
| Confirmar al enviar | **Activado** — mensaje con enlace de edición |
| Permiso de edición tras envío | **Activado** ← obligatorio |

> **Decisión de diseño (Opción A, confirmada):** edición del envío original.
> Google Forms envía un enlace de edición en el correo de confirmación. La
> persona abre ese enlace, modifica sus preferencias y reenvía. En el CSV solo
> aparece **una fila por persona** (formato wide, 10 bloques) con los valores
> finales — sin duplicados, sin lógica de timestamps.
>
> **Aviso a incluir en formulario y difusión:**
> *"Guarda el correo de confirmación: lo necesitarás si quieres corregir tus
> preferencias. Si lo pierdes, contacta con el coordinador."*

---

## 5. Estructura del CSV exportado

Formato **wide**: una fila por persona, con 10 bloques. Los títulos de columna
se **repiten** (`Fecha` ×10, `Tipo de preferencia` ×10) — Forms no los numera.
El parser auto-detecta este formato por ver ≥2 columnas `Fecha` y las lee **por
posición** (índice de columna), no por nombre, porque `csv.DictReader` colapsa
columnas con título idéntico y solo conservaría la última.

| Columna CSV (repetida ×10 salvo nombre) | Uso en parser |
|-----------------------------------------|---------------|
| `Marca temporal` | Timestamp — usado para deduplicar reenvíos (gana el más reciente) |
| `Nombre de usuario` | Email (aparece por "recopilar correo") — ignorada |
| `Nombre completo` | `persona` |
| `Fecha` (×10) | `fecha` de cada bloque (bloque 1 = primera columna = rank 0) |
| `Tipo de preferencia` (×10) | `signo` de cada bloque (`+` / `-`) |
| `¿Cuánto te importa…?` (×10) | ignorada por el parser |

> Las columnas extra (`Nombre de usuario`, `Importancia`) no estorban: no se
> consultan. Los bloques vacíos (la persona apuntó menos de 10 días) se saltan
> en silencio.

**Mapeo de valores en `Tipo de preferencia`** (parser, `DEFAULT_COLUMN_MAP`):
- `Prefiero NO tener guardia ese día` → `signo = "-"`
- `Sí quiero guardia ese día` → `signo = "+"`

**Encoding y fecha:** el CSV de Forms sale en **UTF-8** (tildes y ñ correctas
con `utf-8-sig`) y la fecha en **ISO** (`2026-08-03`). No requiere ajuste.
*(Si lo abres en Excel/Numbers o lo pegas en otra app puedes ver mojibake
tipo `Â¿CuÃ¡nto` — es un artefacto de visualización; el archivo crudo está
bien y el parser lo lee correctamente.)*

**Prioridad:** el parser usa el **orden de las columnas** como rank (bloque 1 =
primera terna Fecha/Tipo/Importancia = máxima prioridad). Los primeros
`cupo_duro` (5) bloques rellenados son duros; el resto, blandos con peso
decreciente. La prioridad es **posicional y explícita**, no depende del orden
de envío.

**Reenvíos / edición:** si una persona aparece en dos filas (envío + edición),
el parser conserva la fila con **`Marca temporal` más reciente** y descarta la
anterior por completo (no fusiona). Coincide con el flujo de edición del Paso 1.

---

## 6. Flujo de ingesta (producción)

```
1. Cerrar respuestas en Google Forms (o copiar la hoja).
2. Descargar como CSV: Respuestas → ⋮ → Descargar respuestas (.csv)
   Guardar en: input/preferencias-forms.csv  (NO commitear: datos personales)
3. Ejecutar el parser:
   uv run python3 -m src.parse_preferencias \
       --csv input/preferencias-forms.csv \
       --output preferencias.yaml \
       --cupo-duro 5 --cupo-max 10
4. Revisar warnings en stderr (nombres no reconocidos, fechas fuera de ventana).
5. Revisar preferencias.yaml con un editor: confirmar nombres bien normalizados.
   Reordenar blandos (rango 6+) si la importancia declarada lo sugiere.
6. Re-run del solver:
   uv run python3 -m src.solve_v2
7. Revisar delta del reporte de equidad.
```

---

## 7. CLI de ingesta (módulo `src.parse_preferencias`)

```bash
uv run python3 -m src.parse_preferencias \
    --csv input/preferencias-forms.csv \
    --output preferencias.yaml \
    --cupo-duro 5 \
    --cupo-max 10
```

Flags:
- `--csv`: ruta al CSV exportado de Google Forms (requerido)
- `--output`: ruta de salida del YAML (default: `preferencias.yaml`)
- `--cupo-duro N`: primeros N ítems por persona como restricciones duras (default: 5)
- `--cupo-max M`: máximo de ítems por persona (default: sin límite; usar 10)
- `--pool`: Excel para validar nombres contra el pool (default: `input/VACACIONES 2026 PARA GUARDIAS.xlsx`)

---

## 8. Comunicación al servicio

Texto sugerido para el mensaje de difusión del formulario:

---

**Asunto:** Cuadrante verano 2026 — dinos tus preferencias de guardia

Hola a todos,

Este año vamos a intentar tener en cuenta vuestras preferencias a la hora
de hacer el cuadrante de guardias del verano (julio, agosto y septiembre).

**¿Qué podéis hacer?**
Si hay días en los que preferirías tener guardia, o días en los que
preferirías no tenerla, podéis indicarlo en este formulario:

> [enlace al formulario]

Es sencillo: seleccionáis una fecha, elegís si queréis o no queréis guardia
ese día, y podéis añadir hasta **10 días** en total. Los **5 primeros están
garantizados**; del 6º en adelante se tienen en cuenta pero pueden ceder si
chocan con la equidad global — así que poned antes los que más os importen.

**Algunas cosas importantes:**
- Es completamente **voluntario**. Si no lo rellenáis, el cuadrante se
  hará igual que siempre.
- Las vacaciones que ya tenéis apuntadas se respetan de todas formas,
  no hace falta repetirlas.

**¿Queréis cambiar algo después de enviarlo?**
Al enviar el formulario recibiréis un correo de confirmación con un enlace
para editar vuestra respuesta. **Guardad ese correo** por si necesitáis
hacer algún cambio antes del cierre. Si lo perdéis, escribidme y os lo
reenvío.

**Plazo para rellenarlo:** [fecha de cierre]

Cualquier duda, contactadme.

[firma]

---

## 9. Notas de implementación para el parser

- **Nombres con dobles espacios:** `_normalize_nombre` colapsa espacios dobles y pasa a MAYÚSCULAS.
- **Cotejo tolerante contra el pool (`match_persona`):** normaliza el nombre escrito (mayúsculas, sin tildes/ñ, espacios colapsados) y lo casa contra los 45 nombres canónicos. Tolera apellido de más y segundo apellido omitido (prefijo bidireccional, mínimo 2 tokens compartidos). Si no hay match exacto, sugiere el candidato más parecido (umbral `difflib` 0.82) en el `WARN`. En `parse_csv_to_yaml`, cuando hay match el nombre se reescribe al canónico del pool antes de serializar el YAML — así `preferencias.yaml` queda siempre con nombres canónicos.
- **Casos que requieren cotejo manual:** typos (sugeridos en WARN) y nombres demasiado cortos/ambiguos (un solo token). Revisar el stderr del parser tras la ingesta.
- **Tildes y ñ en el CSV:** el parser abre con `encoding="utf-8-sig"` (BOM-safe). Si hay problemas, probar `latin-1`.
- **Formato wide leído por posición:** `_detect_wide_blocks` escanea la cabecera
  cruda y empareja cada columna `Fecha` con la siguiente `Tipo de preferencia`,
  tolerando un sufijo numérico (`Fecha 1` y `Fecha` casan igual). Devuelve los
  pares de índices de columna. `parse_csv_to_yaml` lee con `csv.reader` (por
  índice), **no** `DictReader`, porque éste colapsa columnas con título idéntico
  y solo conservaría la última (era el bug que dejaba 1 sola preferencia). Una
  sola pareja Fecha/Tipo → formato "long" (una fila por preferencia, camino
  legacy conservado para tests).
- **Dedup por reenvío (gana el timestamp más reciente):** si una persona aparece
  en dos filas, el parser compara `Marca temporal` y conserva solo la más nueva,
  descartando por completo la anterior (no fusiona). Tras eso, deduplica fechas
  repetidas dentro de la fila ganadora conservando la primera aparición.
- **Orden = prioridad (posicional):** el orden de las columnas ES el rank (bloque
  1 = primera terna → rank 0). Relevante solo para los blandos (rango 6+); entre
  los duros (1-5) el orden es indiferente. No depende del orden de envío.
- **Fecha:** el CSV de prueba salió en ISO (`2026-08-03`), que `_parse_fecha`
  consume directamente. Sin ajuste necesario. (Si una exportación futura saliera
  en `DD/MM/YYYY`, añadir un preprocesado que detecte el separador `/`.)
