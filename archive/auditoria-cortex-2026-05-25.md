# Auditoría cortex adversarial — Cuadrante guardias verano 2026

**Fecha:** 2026-05-25
**Targets:** reporte al grupo (`output-v2/reporte-final-grupo.md`), mecanismo de equidad, asunciones del proyecto
**Activación cortex:** L2 (stakes altos: 48 personas, retribución y descanso del verano)
**Subagentes lanzados:** cortex-adversary ×2 (reporte + mecanismo) + cortex-archaeologist (asunciones)
**Estado:** veredictos emitidos. Acción pendiente en próxima sesión.

---

## Veredictos

| Target | Veredicto | Acción mínima |
|---|---|---|
| Reporte al grupo | **DEBILITADO** | No publicable sin corrección |
| Mecanismo de equidad | **DEBILITADO** con fallo estructural en caso límite | Defendible como logística; cuestionable como teoría de justicia |
| Asunciones del proyecto | 4 carga-portante + 4 significativa sin examinar | Surface explícito en reporte o documento aparte |

---

## Hallazgos críticos del reporte (cortex-adversary #1)

### C1. El 98% es probablemente falso (CRÍTICO, verificable con calculadora)

**Frase del reporte:** *"La media de preferencias respetadas es del 98%."*

**Ataque:** si 42 personas están al 100% y dos al 60% y 80%, la media aritmética es:
```
(42 × 100 + 60 + 80) / 44 = 96.8%
```
Si el reporte dice 98%, está ponderando por número de prefs (no por persona), pero eso no se explica. Cualquiera con calculadora detecta la inconsistencia y se cae la confianza en todo el reporte.

**Acción próxima sesión:**
- [ ] Verificar el cálculo real en `output-v2/reporte-equidad.md` y código.
- [ ] Si la cifra es 96.8% → corregir.
- [ ] Si es 98% por ponderación → explicar el método de cálculo en una nota a pie.

---

### C2. Pedro José Martínez está nombrado y expuesto (CRÍTICO, político)

**Frase del reporte:** *"Pedro José Martínez: 60% (3 de 5 días blandos respetados)."*

**Ataque:** lo señalas como el peor satisfecho del pool en un documento que circula a 48 personas. Es publicidad de un agravio individual. Aparece nombrado dos veces (también como saliente del 30-jun).

**Acción próxima sesión:**
- [ ] Anonimizar a Pedro José y Alejandro en el bullet de satisfacción.
- [ ] Sustituir por: "Dos personas por debajo del 90%, ambas con la incidencia explicada en su caso individual" o moverlo entero al reporte técnico, no al de grupo.

---

### C3. Contradicción aritmética en el caso Rebeca (CRÍTICO, lógico)

**Frases del reporte:**
- TL;DR: *"Una persona, Rebeca Noguero, hace 7 como residuo del reparto."*
- Cuerpo: *"el programa, al nivelar el reparto, dejó un margen máximo-mínimo de 5 guardias entre personas."*

**Ataque:** spread total absoluto = 5 (10 - 5 = 5, por Elena). Pero el spread relevante para Rebeca es 10 - 7 = 3 entre personas con disponibilidad similar. La frase mezcla dos métricas. Peor: el reporte afirma que el spread del total se minimiza como objetivo nivel 3, pero queda un hueco de 3 unidades entre personas con disponibilidad equivalente. **¿Por qué la nivelación dejó un hueco de 3 si el solver minimiza precisamente eso?**

La frase **"es ajustable si se considera injusto"** abre una puerta política que no se vuelve a cerrar: invita a Rebeca (y a cualquier otro) a pedir revisión, e implícitamente admite que el resultado no es defendible por sí solo.

**Frase para tirar el cuadrante en una reunión:** *"O sea que el algoritmo decide que Rebeca hace 3 guardias menos que yo y vosotros decís que no es discrecional pero es ajustable si nos quejamos. ¿Entonces qué es?"*

**Acción próxima sesión:**
- [ ] Decidir: o aplicar override manual `pin Rebeca a 10` ahora (otra persona bajará a 7) o añadir restricción dura al solver: *"spread total absoluto ≤ 2 entre personas con disponibilidad >50 días"*.
- [ ] Reformular o eliminar la frase *"es ajustable si se considera injusto"*. Si se mantiene, convertirla en proceso explícito con plazo de cierre.

---

### C4. "No hay decisión discrecional" es inconsistente (LÓGICO)

**Frase del reporte:** *"Las decisiones humanas están en las reglas y en lo que entendemos por justo; el reparto día a día, no."*

**Ataque:** el reporte enumera múltiples decisiones discrecionales codificadas como restricciones duras: cap de Elena, override de Margarita 15-31 jul (17 días), forbid Alejandro 16-17 ago, libranza salientes, F2, víspera 15-ago. Compañero hostil dirá: *"a Margarita le respetasteis 15 días seguidos sin guardia porque lo pidió; yo también lo pido ahora"*.

**Acción próxima sesión:**
- [ ] Reformular: distinguir entre "reglas aceptadas por el servicio antes del reparto" (gap, F2, víspera, salientes) y "ajustes individuales posteriores documentados" (cap Elena, forbid Margarita, forbid Alejandro).
- [ ] Reconocer explícitamente que los segundos son discrecionales pero trazables.

---

### C5. "Diferencia de un fin de semana" sin desglose verificable (EMPÍRICO)

**Frase del reporte:** *"Diferencia entre quien más y quien menos fines de semana hace: un fin de semana."*

**Ataque:** se afirma spread=1 en findes. No se publica tabla mín/máx por persona en este documento (vive en `reporte-equidad.md`). El lector tiene que creer la cifra.

**Acción próxima sesión:**
- [ ] Añadir desglose: cuántas personas en 2 findes vs cuántas en 3.

---

### C6. "Para quien quiera auditar el modelo" intimida (ENCUADRE)

**Ataque:** mencionar CP-SAT, lexicográfico en 6 niveles, 295 tests y 460 plazas a un servicio clínico traslada la carga de la prueba al lector no técnico. El compañero que no entiende OR-Tools sólo capta: *"si protesto, me harán sentir ignorante"*. Esto no genera confianza, genera resentimiento silencioso.

**Acción próxima sesión:**
- [ ] Suavizar el tono de la sección. Mover terminología técnica a un apéndice opcional.
- [ ] Reformular el encabezado: *"Para quien quiera mirar bajo el capó"* en lugar de *"auditar el modelo"*.

---

## Hallazgos estructurales del mecanismo (cortex-adversary #2)

### M1. El "ajuste por disponibilidad" es una métrica que se autocumple (CRÍTICO)

**Ataque:** Spread ajustado = 1, spread absoluto = 5. Rebeca hace 7, el grueso 10. El nivel 3 declara "equitativo" porque divide guardias entre días disponibles y nivela el ratio. Pero el ratio es **construcción**, no primitivo de justicia. La carga absoluta (noches sin dormir, fines de semana perdidos, fatiga acumulada) no se ajusta por disponibilidad en el cuerpo de quien trabaja. El mecanismo confunde *proporcionalidad temporal* con *equidad de carga*.

Si el spread absoluto importa cero hasta que el ajustado esté plano, el sistema **rechaza activamente** redistribuir las 3 guardias de Rebeca aunque exista holgura para hacerlo.

**Acciones posibles próxima sesión:**
- [ ] Añadir nivel intermedio: *"spread total absoluto ≤ 2 entre personas con disponibilidad similar (>50 días)"*.
- [ ] Implementación estimada: 1-2 horas, TDD habitual.
- [ ] Alternativa minimal: override manual ahora (`pin Rebeca a 10`).

---

### M2. Jerarquía lexicográfica privilegia visibilidad sobre carga real (GRAVE)

**Ataque:** FdS > festivos > total ordena por *lo que se nota en el reporte*, no por *lo que pesa en el cuerpo*. Dos personas con FdS=2 y festivos=0, una hace 10 guardias laborables, la otra 6. Nivel 1 y 2 dicen "iguales". Nivel 3 las separa por ratio, no por absoluto.

**Cuatro guardias de diferencia en 92 días es 6.5% del calendario** — invisible para el mecanismo, palpable para quien las hace.

La jerarquía lexicográfica los hace *infinitamente* más importantes: un FdS extra nunca se compensa con menos guardias laborables. Eso no es preferencia ponderada, es diccionario, y el diccionario es indefendible cuando la diferencia es de 1 FdS contra 4 guardias.

**Acción próxima sesión:**
- [ ] Decisión estratégica: ¿mantener lexicográfico puro o pasar a formulación ponderada? Cambio mayor probablemente para v2.3, no para esta entrega.
- [ ] Si se mantiene lex: documentar la decisión en el reporte como elección explícita revisable.

---

### M3. Preferencias en nivel 6 invierten la prioridad moral (GRAVE)

**Ataque:** El mecanismo gasta capacidad combinatoria en nivelar el spread total ajustado de 2 a 1 (cambio que **nadie en el servicio puede percibir**) mientras deja a dos personas con violaciones de preferencias explícitas que sí pidieron y sí notarán.

Si el coste de subir Pedro José a 100% es mover 0.3 guardias entre voluntarios, el sistema rechaza el trade porque B1/B2 dominan lexicográficamente. **Preferencia expresada (señal fuerte) pierde contra spread imperceptible (señal débil).** Es una inversión.

**Acción próxima sesión:**
- [ ] Subir preferencias incumplidas al nivel 3 o 4. Cambio moderado en el modelo, factible en 1 sesión.
- [ ] Resultado esperado: Pedro José y Alejandro suben a 100%, otras métricas se ajustan ligeramente.

---

### M4. Asunción "todos los FdS duelen igual" (MODERADO)

**Ataque:** 8-9 agosto ≠ 5-6 julio. El solver los trata como intercambiables. Quien recibe dos findes de agosto y cero de julio tiene FdS=2 igual que quien recibe uno de cada. El mecanismo no tiene función de peso temporal.

**Acción próxima sesión:**
- [ ] Decidir si esto se documenta como limitación conocida o si se ataca añadiendo pesos temporales (riesgo alto: ¿qué autoridad fija los pesos?).

---

### M5. Fairness multi-dimensional no se reduce a 5 spreads (MODERADO)

**Ataque:** Minimizar 5 márgenes no produce un orden total. Persona A con 0 violaciones de prefs + 3 findes de agosto consecutivos vs persona B con 2 violaciones + sólo julio: ambos son Pareto-óptimos según el mecanismo, pero A es peor según cualquier intuición de carga.

**Acción próxima sesión:**
- [ ] Reconocer en el reporte como limitación. No hay arreglo limpio.

---

### M6. B1 contrafáctico — concentrar findes (MENOR)

**Ataque:** B1 optimiza una estadística (findes-calendario tocados), no una experiencia. Sin encuesta que valide la preferencia agregada por concentrar, B1 es asunción del diseñador disfrazada de objetivo del grupo.

**Acción próxima sesión:**
- [ ] Documentar B1 como asunción del diseñador, no preferencia validada del grupo.
- [ ] En el próximo formulario (verano 2027) preguntar explícitamente: *"¿prefieres concentrar tus findes con guardia en pocos fines de semana, o repartirlos?"*.

---

## Asunciones ocultas (cortex-archaeologist)

### CARGA-PORTANTE (4)

#### A1. El formulario captura las preferencias reales

**Asunción:** las 296 marcas reflejan lo que cada persona quiere/no quiere. Lo que no se marcó, no importa.

**Si es falsa:** se desmorona la legitimidad democrática. El "98% de satisfacción" mide el ajuste a un input ruidoso, no servicio real a personas.

**Evidencia:** 44 de 48 respondieron (8% silencio). Varianza enorme en uso del cupo: algunos con 5+5, otros con 5+1, etc. Sugiere comprensión heterogénea. El reporte al grupo no explica claramente que las marcas 1-5 son duras y 6-10 son blandas.

**Acción:** revisar comunicación en próximas iteraciones; añadir nota explicativa.

---

#### A2. Las 4 personas que no respondieron tienen preferencias compatibles

**Asunción:** silencio = consentimiento = "me da igual cualquier día".

**Si es falsa:** uno de los 4 no-respondientes tiene compromiso familiar, le toca guardia, se queja. Defensa: "no contestaste al formulario" — legalmente débil, políticamente débil.

**Evidencia:** el reporte dice "44 respuestas" pero nunca surface qué 4 no respondieron ni qué carga se les asignó. No hay sección "asignaciones a personas sin preferencias declaradas — verificar manualmente".

**Acción próxima sesión:**
- [ ] Identificar los 4 no-respondientes (datos disponibles).
- [ ] Listar sus asignaciones específicamente.
- [ ] Pedirles confirmación explícita antes de circular el cuadrante.

---

#### A3. El orden lexicográfico FdS → festivos → total refleja el dolor real

**Asunción:** dolor de un fin de semana > dolor de un festivo > dolor de una guardia normal, y la diferencia es categórica.

**Si es falsa:** otro orden produciría cuadrante diferente. Para alguien con hijos pequeños un domingo cualquiera duele más que una guardia entre semana en agosto con la pareja de vacaciones; para alguien soltero y joven es al revés. El orden lex impone una preferencia colectiva que nadie ha votado.

**Evidencia:** Reporte al grupo dice *"Hay tres tipos de carga que duelen distinto"* — afirmado, no justificado. CLAUDE.md: orden es decisión técnica del usuario, no del servicio.

**Acción próxima sesión:**
- [ ] Suavizar la frase en el reporte: declarar que el orden es decisión técnica revisable.
- [ ] Para v2027: someter a votación del servicio.

---

#### A4. La coordinadora ha avalado el método, no sólo los inputs

**Asunción:** existe mandato político para usar este solver como mecanismo de reparto.

**Si es falsa:** un jefe de servicio, sindicato o miembro descontento pregunta *"¿quién aprobó que el solver decida los fines de semana?"*. Respuesta honesta: "Daniel lo diseñó, la coordinadora aprobó ajustes puntuales". Cobertura institucional vapor.

**Evidencia:** MEMORY index: *"Reunión con coordinadora 2026-05-22; ajustes → v2.1 vía overrides.yaml"* — avaló ajustes, no la metodología. Reporte al grupo: *"las reglas que el servicio ha aceptado como punto de partida"* — frase ambigua, no documenta cuándo ni cómo aceptó el método (orden lex, cupo duro=5, factor 2/3).

**Acción próxima sesión (CRÍTICA):**
- [ ] Documentar formalmente la aprobación metodológica antes de circular.
- [ ] Email/Notion/acta donde la coordinadora valide explícitamente: (a) orden lexicográfico FdS → festivos → total; (b) cupo duro=5 y cupo_max=10; (c) factor de carga 2/3 para los tres nuevos integrantes; (d) preferencias soft B1, B2, F2 activas.

---

### SIGNIFICATIVA (4)

#### A5. Fungibilidad de personas asumida, no real

**Asunción:** los 5 huecos diarios son intercambiables.

**Si es falsa:** asignación de 14-ago con 3 aspirantes y nadie con experiencia en ECMO → solver dice "5 personas, perfecto" pero clínicamente es peligroso.

**Evidencia:** ninguna restricción de composición en el modelo. CLAUDE.md sólo 5 reglas duras, ninguna sobre mix de seniority.

**Acción próxima sesión:**
- [ ] Verificar manualmente: ¿algún día de agosto tiene combinación de seniority preocupante?
- [ ] Si sí: override manual o nueva restricción dura para v2027.

---

#### A6. Respetar preferencia individual no introduce inequidad de poder

**Asunción:** quien marcó formulario y quien escribió a Daniel por WhatsApp parten igual.

**Si es falsa:** el sistema premia el acceso (a Daniel, a la coordinadora) sobre el método declarado (formulario). Pedro José Martínez al 60% tiene argumento legítimo: *"¿por qué Margarita consigue 17 días vía WhatsApp y mis 2 días en formulario son blandos negociables?"*.

**Evidencia:**
- `overrides.yaml`: Margarita 17 días, Alejandro 2 días, Elena cap.
- `reporte-equidad.md`: Pedro José 60%, Alejandro 80%. Alejandro además tiene override; Pedro José no.

**Acción próxima sesión (CRÍTICA):**
- [ ] Decidir: o (a) elevar las preferencias del formulario a duras también para los outliers (~2 personas, factible), o (b) declararlo abiertamente en el reporte como limitación procedural conocida y revisable.

---

#### A7. Caso Rebeca es residuo matemático aceptable

**Asunción:** que Rebeca haga 7 con disponibilidad idéntica a otros que hacen 10 es residuo aceptable del solver lexicográfico.

**Si es falsa:** el "spread total = 5" enmascara una asignación que la gente sí percibirá como injusta. Spread numérico bajo en FdS/festivos no compensa la asimetría visible.

**Evidencia:** `reporte-equidad.md`: Rebeca = 7, total spread = 5. Nivel 3 lex no captura el caso porque mide "ajustado por disponibilidad" y Rebeca tiene la misma que las que hacen 10.

**Acción:** ver M1.

---

#### A8. Auditabilidad técnica = legitimidad social ⚠️ CONFLICT OF INTEREST

**Asunción:** porque el código es reproducible y los tests están en verde, el cuadrante es defendible.

**Si es falsa:** un sindicato no audita el código. Audita la decisión política de delegar el reparto a un algoritmo. La reproducibilidad técnica es irrelevante si lo cuestionado es *"¿por qué un compañero anestesiólogo (Daniel) ha diseñado el sistema que reparte las guardias en las que él mismo está incluido?"*. El reporte enseña 295 tests pero no menciona que Daniel = solver designer = guardia asignada = stakeholder. **Conflict of interest invisible.**

**Evidencia:**
- `reporte-equidad.md`: `JOSE DANIEL ROMERO` aparece en la tabla con 10 guardias, 2 FdS, ratio 0.164. Indistinguible del resto.
- Reporte al grupo: no declara autoría. Pasiva: *"se construye con un programa"*, *"el programa usa CP-SAT"*.
- CLAUDE.md: *"Daniel verifica el entregable manualmente antes de /done"*. Daniel = diseñador + verificador + sujeto del reparto.

**Acción próxima sesión (CRÍTICA):**
- [ ] Declarar autoría abiertamente en el reporte: *"Solver diseñado por Daniel Romero, miembro del pool, con supervisión metodológica de la coordinación"*.
- [ ] Considerar añadir verificación independiente: ¿algún compañero puede revisar el output sin tocar el código?

---

## Síntesis adversarial (cortex-archaeologist)

> El proyecto descansa sobre dos pilares no examinados que son los más frágiles políticamente:
>
> **(A) Legitimidad del mandato (A4 + A8):** nadie ha aprobado explícitamente *este método*. Han aprobado *ajustes sobre los outputs*. Si llega un recurso formal, la cobertura institucional es vapor.
>
> **(B) Asimetría procedural (A1 + A2 + A6):** el formulario es trazable pero no democrático. Quien tuvo canal directo con Daniel obtuvo restricción dura por WhatsApp; quien usó el formulario obtuvo blandas potencialmente incumplidas. Pedro José Martínez al 60% es el caso publicado; los 4 no-respondientes son los casos invisibles.
>
> Recomendación: añadir al reporte una sección titulada **"Lo que este sistema asume y no garantiza"** que reconozca: (a) que el orden lexicográfico fue decisión técnica modificable; (b) que las 4 personas no-respondientes han recibido asignaciones sin input declarado y deben confirmarlas; (c) que los overrides vía WhatsApp y las blandas vía formulario tienen peso desigual por diseño, revisable; (d) que el diseñador del solver está dentro del pool, y qué controles existen contra eso.

---

## Plan de acción por niveles (3 opciones para próxima sesión)

### Mínimo (~1 hora)

- [ ] **C1** — Verificar el 98% real; corregir o explicar.
- [ ] **C2** — Anonimizar a Pedro José y Alejandro en el reporte.
- [ ] **C3** — Aplicar override manual `pin Rebeca a 10` y aceptar que otra persona baje a 7.
- [ ] **A2** — Identificar los 4 no-respondientes y pedirles confirmación antes de circular.
- [ ] **A8** — Declarar autoría del solver en el reporte.
- [ ] Añadir sección **"Lo que este sistema asume y no garantiza"** al final del cuerpo del reporte (antes del apéndice técnico).

### Medio (1 sesión)

Todo lo del mínimo +

- [ ] **M1** — Implementar nivel 2.5 en el solver: *"spread total absoluto ≤ 2 entre personas con disponibilidad >50 días"*. TDD habitual, 1-2 horas.
- [ ] **M3** — Subir preferencias incumplidas al nivel 3 del lexicográfico. Re-correr solver. Verificar que Pedro José y Alejandro suben a 100%.
- [ ] **A4** — Solicitar formalmente a la coordinadora email/acta validando la metodología (orden lex, cupos, factor 2/3, B1/B2/F2).
- [ ] **A6** — Decidir si elevar preferencias del formulario a duras para los outliers (~2 personas).

### Máximo (varias sesiones, v2.3+)

- [ ] **M2** — Replantear función objetivo: weighted en lugar de lexicográfica pura.
- [ ] **A3** — Encuestar al servicio sobre el peso real de FdS vs festivos vs total.
- [ ] **A1** — Rediseñar formulario para próximo año: explicar claramente cupo duro/blando; preguntar concentración vs reparto de findes (B1 contrafáctico).
- [ ] **A5** — Añadir restricciones de composición de equipo (seniority, subespecialidad).
- [ ] **M4** — Pesos temporales en findes (riesgo: ¿qué autoridad fija los pesos?).

---

## Lo que sobrevive intacto

- Restricciones duras (vacaciones, gap, cap, libranzas, F2, víspera) son sólidas.
- Nivel 1-2 lexicográfico (spread FdS / spread festivos) son defendibles como aproximación.
- Auditoría ex-post con índice Borda añade transparencia real (sobre todo con la 5ª métrica añadida hoy: findes-calendario tocados).
- El Excel reorganizado (4 hojas, autofiltro, formato) es estructuralmente bueno.
- TDD y 295 tests en verde es real y útil.

---

## Estado para reanudar

- Reporte actual: `output-v2/reporte-final-grupo.md` (debilitado, no circular hasta corrección).
- Cuadrante xlsx: `output-v2/cuadrante-2026-05-25.xlsx` (4 hojas, generado tras añadir findes-tocados al índice).
- Reporte técnico: `output-v2/reporte-equidad.md`.
- Suite tests: 295/295 verde.
- Solver actual: v2.2 + findes-tocados en hardness (no implementado nivel 2.5 ni preferencias subidas a nivel 3).

**Próxima sesión arranca con:** este documento + decisión sobre nivel de respuesta (mínimo/medio/máximo).
