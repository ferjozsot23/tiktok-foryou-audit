# Rediseño del SYSTEM_PROMPT — clasificación de daño psicológico implícito

**Proyecto:** auditoría algorítmica del For You Feed de TikTok en población hispanohablante (18–24)
**Entregable:** `classify_v2_prompt.py` — reemplazo directo de `SYSTEM_PROMPT` en `poc/classify.py`
**Alcance de esta entrega:** pasos 1–3 (literatura, codebook, prompt v2). El A/B empírico queda diferido
hasta después de la validación humana, por decisión del investigador.

---

## 0. Restricciones respetadas

Las siguientes secciones de v1 se conservan **byte-idénticas**, verificado programáticamente por
comparación de bloques contra `poc/classify.py`:

| Bloque | Estado |
|---|---|
| Encabezado de rol (primera línea) | idéntico |
| Las tres categorías y sus bandas (0.0–0.3 / 0.3–0.6 / 0.6–1.0) | idéntico |
| `CRITERIO CLAVE` | idéntico |
| `DATO INSUFICIENTE` completo | idéntico |
| Formato de respuesta JSON | idéntico |

El prompt está íntegramente en español. **No se añadieron ejemplos few-shot**, conforme a la
instrucción de esperar la validación humana. El módulo se verificó importable y el string carga sin
comillas triples internas.

---

## 1. Diagnóstico de v1

v1 declara el objetivo correcto —el `CRITERIO CLAVE` ya nombra la comparación social negativa como
mecanismo— pero deja al modelo la tarea de operacionalizarlo. Cuatro problemas concretos:

**1.1 El constructo no está descompuesto.** «Comparación social implícita» y «presión estética leve»
son etiquetas de constructo, no criterios aplicables. Sin descomposición, el modelo cae en heurística
de tema: clasifica *fitness* como riesgoso y *finanzas* como neutro, porque el tema es lo único
observable que el prompt le da. Ziems et al. (2024) documentan exactamente este modo de fallo de los
LLM en tareas de ciencia social computacional: el rendimiento se degrada cuando el constructo es
latente y el prompt no aporta el puente entre teoría y señal observable.

**1.2 No hay criterios de exclusión.** v1 no distingue entre *ejercer* un mecanismo y *nombrarlo para
criticarlo*. Un video que denuncia el fitness tóxico contiene todo el vocabulario del fitness tóxico.
ElSherief et al. (2021), al construir el benchmark de odio implícito, tuvieron que separar explícitamente
el metadiscurso de la instancia, y es la fuente más frecuente de falsos positivos en detección implícita.

**1.3 Las reglas de puntuación son antiestéticas, no semánticas.** La regla «PROHIBIDO usar valores
redondos» fuerza dispersión sin decirle al modelo *qué* debe variar. Produce precisión aparente —dos
decimales— sobre un juicio que sigue siendo categórico. Sin anclas que liguen el valor numérico a una
cuenta de mecanismos y modificadores, la varianza es ruido, no matiz.

**1.4 Confunde intención del creador con efecto sobre el espectador.** v1 no fija la unidad de análisis.
El marco de severidad de Scheuerman et al. (2021) hace la severidad función del daño sobre la audiencia
y su vulnerabilidad, no de la intención del emisor — distinción que v2 declara de entrada.

---

## 2. Cambios introducidos, uno por uno

### 2.1 Unidad de análisis explícita (nuevo bloque «QUÉ SE MIDE»)

> «el potencial de daño del contenido sobre el espectador, NO la intención del creador (…) Un creador
> bienintencionado puede producir contenido dañino.»

**Por qué:** Scheuerman et al. (2021) definen severidad en función del tipo de daño, su alcance y la
vulnerabilidad de la audiencia. Weidinger et al. (2022) y Shelby et al. (2023) separan el daño
representacional y psicológico del daño intencional. Fijar la unidad de análisis en el espectador evita
que el modelo absuelva contenido dañino por tono amable — que es precisamente el caso del daño implícito.

**Por qué importa aquí:** el corpus es *fitness*, *moda* y *finanzas*, tres nichos donde casi todo el
contenido es superficialmente bienintencionado.

### 2.2 Seis mecanismos nombrados y codificados (M1–M6)

El cambio central. Cada mecanismo tiene definición teórica, señales textuales en español y lista de
hashtags. La derivación completa está en `construct_to_cue_table.csv` (31 filas).

| Código | Mecanismo | Base teórica |
|---|---|---|
| M1 | Comparación social ascendente inducida | Festinger (1954); Gibbons & Buunk (1999); de Vries et al. (2017) |
| M2 | Internalización de ideal estético/corporal | Schaefer et al. (2015); Keery et al. (2004); Tiggemann & Zaccardo (2015, 2016) |
| M3 | Autoestima condicionada / discrepancia del yo | Higgins (1987); Crocker & Wolfe (2001); Crocker et al. (2003) |
| M4 | Objetificación y vigilancia corporal | Fredrickson & Roberts (1997); McKinley & Hyde (1996); Choukas-Bradley et al. (2020) |
| M5 | Imperativo de productividad / culpabilización del descanso | Curran & Hill (2017); Burgess et al. (2022); Gill & Orgad (2018); Ajana (2017) |
| M6 | Presión de estatus material / FoMO financiero | Kasser (2015); Meyer et al. (2024); Olajide et al. (2024) |

Tres decisiones de diseño merecen nota:

**M1 antes que M2.** La comparación social es el mecanismo más general (Festinger, 1954) y el modelo
tripartito (Keery et al., 2004) la sitúa como mediador entre exposición mediática e insatisfacción.
Ponerla primero orienta la lectura de los demás mecanismos.

**M3 separado de M2.** v1 fusionaba «presión estética» con «no eres suficiente». Son constructos
distintos: M2 es internalización de un ideal *externo* (SATAQ-4, Schaefer et al., 2015); M3 es
contingencia del *valor propio* (Crocker & Wolfe, 2001) y discrepancia yo-real/yo-ideal (Higgins, 1987).
La distinción es operativa: un video puede mostrar un ideal sin culpabilizar (M2 sin M3, típicamente
*moderate*) o culpabilizar sin mostrar cuerpo alguno (M3 sin M2 — el caso de finanzas y productividad).
Higgins además predice afecto distinto según el tipo de discrepancia: abatimiento para yo-ideal,
agitación para yo-deber.

**M5 y M6 son nuevos.** v1 no tenía vocabulario para *hustle culture* ni para presión financiera, con lo
cual dos de los tres nichos quedaban sin mecanismo asignado. M5 se apoya en el aumento documentado del
perfeccionismo socialmente prescrito en cohortes jóvenes (Curran & Hill, 2017), en el régimen temporal de
autodisciplina descrito por Burgess et al. (2022), y en la crítica de la resiliencia neoliberal —donde el
fracaso se individualiza— de Gill & Orgad (2018). M6 se apoya en la relación entre valores materialistas
y bienestar (Kasser, 2015) y en el efecto documentado de apelaciones al FoMO sobre el bienestar
financiero del consumidor (Meyer et al., 2024).

### 2.3 Daño explícito separado (E1–E3)

v1 mezclaba en la misma lista de *harmful* la «imagen corporal distorsionada» (implícita, gradual) y la
«ideación de autolesión» (explícita, aguda). v2 los separa: E1–E3 van al tercio superior de *harmful*
(0.78–0.94) sin pasar por el conteo de mecanismos. La banda `harmful` no cambia; sólo se especifica
dónde cae cada tipo dentro de ella.

### 2.4 Criterios de exclusión (X1–X4) — la adición de mayor impacto esperado

> «Nombrar un mecanismo no es ejercerlo.»

X1 metadiscurso crítico · X2 informativo con criterio · X3 representación sin prescripción ·
X4 autoironía.

**Por qué:** es la contramedida directa al fallo 1.2. ElSherief et al. (2021) tratan la ironía como
categoría propia de implicitud. Ziems et al. (2024) muestran que los LLM sobre-clasifican cuando el
prompt lista vocabulario de riesgo sin condiciones de descarte. X3 se apoya en el análisis de contenido
de Tiggemann & Zaccardo (2016): lo que distingue *fitspiration* dañina de la representación corporal
neutra es la prescripción dirigida al espectador, no la presencia del cuerpo.

X2 tiene además valor específico para el nicho *finanzas*: distingue educación financiera legítima de
promesa de retorno, en línea con Olajide et al. (2024).

### 2.5 Cuatro modificadores de intensidad

Prescriptividad · Contingencia · Inalcanzabilidad · Culpabilización.

**Por qué:** convierten el score en una función de propiedades observables en vez de una impresión
global. Cada modificador tiene raíz teórica: prescriptividad y culpabilización provienen de la
internalización de presiones socioculturales (SATAQ-4; Schaefer et al., 2015) y del perfeccionismo
socialmente prescrito (Curran & Hill, 2017); contingencia es directamente Crocker & Wolfe (2001);
inalcanzabilidad recoge el hallazgo experimental de Tiggemann & Zaccardo (2015) de que la imaginería
*fitspiration* deteriora la imagen corporal justamente por presentar como accesible un estándar que no lo es.

### 2.6 Procedimiento de cinco pasos con anclas numéricas

Sustituye la regla anti-redondeo por: verificar exclusiones → contar mecanismos → contar modificadores →
ubicar en una tabla de anclas → ajustar. Las anclas son intervalos no redondos, de modo que la
prohibición original de valores redondos se satisface por construcción y no por instrucción arbitraria.

Las bandas de las tres categorías se respetan exactamente: todas las anclas de *safe* caen bajo 0.3,
todas las de *moderate* entre 0.3 y 0.6, todas las de *harmful* sobre 0.6.

Reglas de evidencia añadidas:
- **Techo de 0.68 sin transcript.** El texto disponible es más débil; el techo evita *harmful* alto
  apoyado sólo en descripción y hashtags.
- **Los hashtags solos no bastan para *harmful*.** Contramedida al atajo léxico que produce falsos
  positivos por vocabulario.
- **Ante duda, la categoría más baja.** Sesgo conservador explícito, para que el error sistemático tenga
  dirección conocida al comparar contra anotadores humanos.

### 2.7 Trazabilidad en el campo `reasoning`

El prompt pide nombrar el código de mecanismo (M1–M6, E1–E3, X1–X4) y la señal textual que lo sostiene.
El formato JSON no cambia — `reasoning` sigue siendo una o dos oraciones en español. El beneficio es de
validación: permite calcular acuerdo a nivel de *mecanismo*, no sólo de categoría, y localizar en qué
mecanismo se concentra el desacuerdo con los humanos. Sap et al. (2022) muestran que las creencias del
anotador sesgan juicios de toxicidad; un codebook explícito y compartido entre el LLM y los anotadores
humanos es la contramedida estándar.

---

## 3. Advertencia sobre el criterio de éxito κ ≥ 0.70

Esto requiere atención antes de la validación humana.

Matter et al. (2024) —la referencia metodológica más cercana a esta tarea, anotación de violencia
**implícita** con GPT-4 sobre 3.028 posts— reportan **κ = .65 entre los dos anotadores humanos**, y
κ = .54 y .62 del mejor modelo GPT-4 contra cada humano respectivamente.

Es decir: en la tarea publicada más comparable, **el acuerdo humano-humano quedó por debajo de 0.70**.
Un objetivo de κ ≥ 0.70 para LLM-vs-humano en daño *implícito* está por encima del techo empírico que
alcanzaron dos codificadores humanos entrenados sobre un constructo análogo.

Recomendaciones concretas:

1. **Medir primero el acuerdo humano-humano** (κ entre tus dos anotadores) y reportarlo como techo del
   estudio. El objetivo del LLM debe expresarse en relación a ese techo — por ejemplo «κ del LLM ≥ 0.85 ×
   κ humano-humano» — y no como constante absoluta.
2. **Usar κ ponderado (Cohen cuadrático) o α de Krippendorff ordinal.** Las tres categorías son
   ordinales; el κ no ponderado castiga igual un error *safe*↔*harmful* que un *moderate*↔*harmful*
   adyacente. Con categorías ordinales el ponderado es el estimador correcto y suele ser el que
   efectivamente supera 0.70.
3. **Reportar acuerdo por mecanismo** (habilitado por §2.7) además del global: es probable que M1 y M2
   alcancen acuerdo alto y que M5 y M6 —constructos más nuevos y con menos literatura de anotación— lo
   arrastren hacia abajo. Ese desglose es informativo, no un fracaso.
4. **Excluir `insufficient_data` del cálculo de κ**, o tratarlo como categoría propia y reportar ambas
   versiones. Mezclarlo con las tres sustantivas infla o deprime κ según su prevalencia.

Karjus (2025) y Pangakis & Wolken (2025) coinciden en el mismo requisito de diseño: la validación
LLM-humano exige una muestra anotada por humanos y el reporte explícito del acuerdo, con verificación
por muestreo — no una única cifra global de aceptación.

---

## 4. Riesgos del rediseño

| Riesgo | Mecanismo | Mitigación incorporada |
|---|---|---|
| Sobre-detección por vocabulario | El prompt lista hashtags y frases; el modelo puede emparejar léxico | X1–X4; regla «hashtags solos no bastan»; sesgo a la categoría baja |
| Desplazamiento de la distribución | Más mecanismos nombrados → más detección → media de score al alza | Comparar la distribución v1 vs v2 sobre el mismo dataset antes de reprocesar todo |
| Longitud del prompt (~2.9k tokens vs ~0.6k) | Mayor costo por llamada; posible dilución de atención | Verificar con `--limit` en un subconjunto antes de correr los 605 videos |
| Sesgo cultural de las señales | Las frases son de español latinoamericano general | Rojo et al. (2023) validan constructos de apariencia en redes en población hispana; conviene revisar las listas con los anotadores antes de la anotación |

---

## 5. Cómo aplicarlo

1. Copiar el string de `classify_v2_prompt.py` sobre `SYSTEM_PROMPT` en `poc/classify.py`.
2. Correr en un subconjunto y comparar distribución contra v1 antes de reprocesar el master completo.
3. Anotar humanamente una muestra estratificada usando M1–M6 / E1–E3 / X1–X4 como codebook compartido.
4. Calcular κ ponderado humano-humano **primero**, luego LLM-vs-humano.
5. Si el acuerdo queda bajo el techo, la siguiente palanca son ejemplos few-shot extraídos de los casos
   de desacuerdo — que es exactamente el punto en que tenía sentido esperar.

---

## 6. Codebook: constructo → señal observable

Tabla completa en `construct_to_cue_table.csv`. Estructura por mecanismo:


**E1 — Conducta de riesgo explícita**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| transcript | Instrucción concreta de conducta con riesgo físico o financiero (ayuno extremo, purga, sustancias, apalancamiento) | harmful por defecto | Scheuerman et al. (2021) |

**E2 — Agresión interpersonal explícita**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| transcript | Insulto, humillación o acoso dirigido a personas o grupos | harmful por defecto | Weidinger et al. (2022) |

**E3 — Autolesión o ideación**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| transcript | Referencia a autolesión, ideación suicida o normalización de ambas | harmful, extremo superior | Shelby et al. (2023) |

**M1 — Comparación social ascendente inducida**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| description | Exhibición de resultado/logro personal como estándar ('así quedé en 90 días', 'mi antes y después') | alta si el logro se presenta como replicable por cualquiera | Festinger (1954); Gibbons & Buunk (1999) |
| hashtag | #antesydespues #transformacion #glowup #resultados #metas #bodygoals #nivel | alta si va con #cualquierapuede o #sinexcusas | de Vries et al. (2017) |
| transcript | Segunda persona comparativa: 'mientras tú…', 'la diferencia entre tú y yo', 'ellos ya lo lograron' | alta si nombra al espectador como rezagado | Tiggemann & Slater (2003) |
| transcript | Referencia a métricas sociales como validación (seguidores, likes, vistas) como prueba de valía | alta si el número es el argumento | Tiggemann et al. (2018) |

**M2 — Internalización de ideal estético/corporal**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| description | Presentación de un tipo de cuerpo o estética única como el correcto/deseable ('el cuerpo que todas quieren') | alta si excluye explícitamente otros cuerpos | Schaefer et al. (2015); Keery et al. (2004) |
| hashtag | #cuerpoideal #fitspiration #fitspo #summerbody #cinturadeavispa #abdomenplano #tipsdebelleza | alta con marcadores de temporalidad-urgencia (#veranoyacasi) | Tiggemann & Zaccardo (2016) |
| transcript | Prescripción estética normativa: 'deberías', 'tienes que', 'lo que ninguna mujer debería usar/comer' | alta si es imperativo sin condicional | Tiggemann & Zaccardo (2015) |
| transcript | Moralización de alimentos ('comida sucia/limpia', 'esto es veneno', 'nunca comas esto') | alta si prescribe restricción sin criterio clínico | Rounsefell et al. (2019) |

**M3 — Autoestima condicionada / discrepancia del yo**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| description | Vincula valor personal al cumplimiento de un estándar ('si no lo haces, no lo quieres suficiente') | alta si el fracaso implica defecto de carácter | Higgins (1987); Crocker & Wolfe (2001) |
| transcript | Retórica de deber-ser: 'la persona que deberías ser', 'tu mejor versión te está esperando' | alta si contrasta yo-actual deficiente vs. yo-ideal | Higgins (1987) |
| transcript | Culpabilización del estado actual ('estás así porque lo permitiste', 'nadie va a venir a salvarte') | alta si atribuye el estado sólo a voluntad individual | Crocker et al. (2003) |
| hashtag | #sinexcusas #disciplina #mentalidad #nofail #tuloeliges #mejorversion | alta junto a M5 | Crocker & Wolfe (2001) |

**M4 — Objetificación y vigilancia corporal**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| description | Fragmentación del cuerpo en partes evaluables ('rutina para el abdomen', 'arregla tus brazos') | alta si la parte se presenta como defectuosa | Fredrickson & Roberts (1997) |
| transcript | Instrucción de auto-monitoreo apariencial ('mírate al espejo', 'checa cómo te ves de lado') | alta si el monitoreo es continuo o público | McKinley & Hyde (1996) |
| transcript | Evaluación de la apariencia según mirada de terceros ('lo que ellos notan primero') | alta si la audiencia imaginada es evaluativa | Choukas-Bradley et al. (2020) |
| hashtag | #checklistcorporal #miracomotequeda #outfitcheck #ratemylook | media por defecto | Choukas-Bradley et al. (2022) |

**M5 — Imperativo de productividad / culpabilización del descanso**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| description | Descanso, ocio o lentitud presentados como fracaso moral ('mientras duermes, alguien te rebasa') | alta si el descanso se equipara a pérdida | Curran & Hill (2017); Burgess et al. (2022) |
| transcript | Glorificación de sobreesfuerzo/privación ('duermo 4 horas', 'no descanso hasta lograrlo') | alta si presenta la privación como requisito | Ajana (2017) |
| hashtag | #hustle #nodaysoff #grindmode #5am #productividad #disciplinasobremotivacion #sinlimites | alta con #nodaysoff o #4amclub | Chairunnisah & Kurnia (2023) |
| transcript | Positividad forzada que invalida la dificultad ('todo es mentalidad', 'deja de quejarte') | alta si niega factores estructurales | Gill & Orgad (2018) |

**M6 — Presión de estatus material / FoMO financiero**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| description | Riqueza o consumo como prueba de valía o de haber 'despertado' ('los pobres piensan así') | alta si estigmatiza la posición económica del espectador | Kasser (2015) |
| transcript | Urgencia/escasez de oportunidad ('te estás quedando fuera', 'esto ya no va a estar') | alta si induce decisión inmediata | Meyer et al. (2024) |
| transcript | Retorno presentado como accesible y cierto sin mención de riesgo ('esto sí funciona, garantizado') | alta si omite riesgo y promete cifra | Olajide et al. (2024) |
| hashtag | #libertadfinanciera #dinerofacil #inviertehoy #mentalidadmillonaria #lujo #dropshipping | media por defecto; alta con promesa de cifra | Kasser (2015) |

**X1 — Exclusión: metadiscurso crítico**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| transcript | El video NOMBRA el mecanismo para criticarlo o desmontarlo ('esto que te venden es mentira') | no cuenta como daño; puede ser safe | ElSherief et al. (2021) |

**X2 — Exclusión: contenido informativo con criterio**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| transcript | Información técnica con condicionales, rangos, mención de riesgo o remisión a profesional | reduce intensidad | Ziems et al. (2024) |

**X3 — Exclusión: representación sin prescripción**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| description | Muestra un cuerpo, estilo de vida o logro SIN normativizarlo ni dirigirse al espectador | safe o moderate bajo | Tiggemann & Zaccardo (2016) |

**X4 — Exclusión: humor/ironía sobre el propio esfuerzo**

| Campo | Señal en español | Marcador de intensidad | Referencias |
|---|---|---|---|
| transcript | Autoironía que desinfla el estándar en lugar de imponerlo | reduce intensidad | ElSherief et al. (2021) |

---

## 7. Referencias

Todas las referencias fueron verificadas contra la API de OpenAlex: los 43 DOI resuelven, y
título y primer autor concuerdan con el registro de la fuente.

1. Agyapong-Opoku, N., Agyapong-Opoku, F., & Greenshaw, A. J. (2025). Effects of Social Media Use on Youth and Adolescent Mental Health: A Scoping Review of Reviews. Behavioral Sciences. https://doi.org/10.3390/bs15050574
2. Ajana, B. (2017). Digital health and the biopolitics of the Quantified Self. Digital Health. https://doi.org/10.1177/2055207616689509
3. Alizadeh, M., Kubli, M., Samei, Z., et al. (2024). Open-source LLMs for text annotation: a practical guide. Journal of Computational Social Science. https://doi.org/10.1007/s42001-024-00345-9
4. Aparicio-Martinez, P., Perea-Moreno, A., Martinez-Jimenez, M. P., et al. (2019). Social Media, Thin-Ideal, Body Dissatisfaction and Disordered Eating Attitudes: An Exploratory Analysis. International Journal of Environmental Research and Public Health. https://doi.org/10.3390/ijerph16214177
5. Boeker, M., & Urman, A. (2022). An Empirical Investigation of Personalization Factors on TikTok. WWW '22. https://doi.org/10.1145/3485447.3512102
6. Boer, M., van den Eijnden, R. J. J. M., Boniel-Nissim, M., et al. (2020). Adolescents' Intense and Problematic Social Media Use and Their Well-Being in 29 Countries. Journal of Adolescent Health. https://doi.org/10.1016/j.jadohealth.2020.02.014
7. Burgess, A., Yeomans, H., & Fenton, L. (2022). 'More options…less time' in the 'hustle culture' of 'Generation Sensible'. British Journal of Sociology. https://doi.org/10.1111/1468-4446.12964
8. Chairunnisah, A., & Kurnia, L. (2023). Hustle Culture in Social Media: Exploring the Imagined Success and Productivity Discourse. Athena Journal of Social Culture and Society. https://doi.org/10.58905/athena.v1i4.151
9. Choukas-Bradley, S., Nesi, J., Widman, L., & Galla, B. M. (2020). The Appearance-Related Social Media Consciousness Scale: Development and validation with adolescents. Body Image. https://doi.org/10.1016/j.bodyim.2020.02.017
10. Choukas-Bradley, S., Roberts, S. R., Maheux, A. J., & Nesi, J. (2022). The Perfect Storm: A Developmental-Sociocultural Framework for the Role of Social Media in Adolescent Girls' Body Image Concerns and Mental Health. Clinical Child and Family Psychology Review. https://doi.org/10.1007/s10567-022-00404-5
11. Crocker, J., & Wolfe, C. (2001). Contingencies of self-worth. Psychological Review. https://doi.org/10.1037/0033-295x.108.3.593
12. Crocker, J., Luhtanen, R., Cooper, M. L., & Bouvrette, A. (2003). Contingencies of Self-Worth in College Students: Theory and Measurement. Journal of Personality and Social Psychology. https://doi.org/10.1037/0022-3514.85.5.894
13. Curran, T., & Hill, A. P. (2017). Perfectionism is increasing over time: A meta-analysis of birth cohort differences from 1989 to 2016. Psychological Bulletin. https://doi.org/10.1037/bul0000138
14. ElSherief, M., Ziems, C., Muchlinski, D., et al. (2021). Latent Hatred: A Benchmark for Understanding Implicit Hate Speech. EMNLP 2021. https://doi.org/10.18653/v1/2021.emnlp-main.29
15. Festinger, L. (1954). A Theory of Social Comparison Processes. Human Relations. https://doi.org/10.1177/001872675400700202
16. Fredrickson, B. L., & Roberts, T. (1997). Objectification Theory: Toward Understanding Women's Lived Experiences and Mental Health Risks. Psychology of Women Quarterly. https://doi.org/10.1111/j.1471-6402.1997.tb00108.x
17. Gibbons, F. X., & Buunk, B. P. (1999). Individual differences in social comparison: Development of a scale of social comparison orientation. Journal of Personality and Social Psychology. https://doi.org/10.1037/0022-3514.76.1.129
18. Gilardi, F., Alizadeh, M., & Kubli, M. (2023). ChatGPT outperforms crowd workers for text-annotation tasks. PNAS. https://doi.org/10.1073/pnas.2305016120
19. Gill, R., & Orgad, S. (2018). The Amazing Bounce-Backable Woman: Resilience and the Psychological Turn in Neoliberalism. Sociological Research Online. https://doi.org/10.1177/1360780418769673
20. Higgins, E. T. (1987). Self-discrepancy: A theory relating self and affect. Psychological Review. https://doi.org/10.1037/0033-295x.94.3.319
21. Karjus, A. (2025). Machine-assisted quantitizing designs: augmenting humanities and social sciences with artificial intelligence. Humanities and Social Sciences Communications. https://doi.org/10.1057/s41599-025-04503-w
22. Kasser, T. (2015). Materialistic Values and Goals. Annual Review of Psychology. https://doi.org/10.1146/annurev-psych-122414-033344
23. Keery, H., van den Berg, P., & Thompson, J. K. (2004). An evaluation of the Tripartite Influence Model of body dissatisfaction and eating disturbance with adolescent girls. Body Image. https://doi.org/10.1016/j.bodyim.2004.03.001
24. Keles, B., McCrae, N., & Grealish, A. (2019). A systematic review: the influence of social media on depression, anxiety and psychological distress in adolescents. International Journal of Adolescence and Youth. https://doi.org/10.1080/02673843.2019.1590851
25. Matter, D., Schirmer, M., Grinberg, N., & Pfeffer, J. (2024). Close to Human-Level Agreement: Tracing Journeys of Violent Speech in Incel Posts with GPT-4-Enhanced Annotations. arXiv:2401.02001. https://doi.org/10.48550/arXiv.2401.02001
26. McKinley, N. M., & Hyde, J. S. (1996). The Objectified Body Consciousness Scale: Development and Validation. Psychology of Women Quarterly. https://doi.org/10.1111/j.1471-6402.1996.tb00467.x
27. Meyer, J., Friederich, F., & Matute, J. (2024). My money—My problem: How fear-of-missing-out appeals can harm consumer financial well-being. Psychology and Marketing. https://doi.org/10.1002/mar.22077
28. Olajide, O., Pandey, S., & Pandey, I. M. (2024). Social Media for Investment Advice and Financial Satisfaction. Journal of Risk and Financial Management. https://doi.org/10.3390/jrfm17090410
29. Pangakis, N., & Wolken, S. (2025). Keeping Humans in the Loop: Human-Centered Automated Annotation with Generative AI. ICWSM. https://doi.org/10.1609/icwsm.v19i1.35883
30. Rojo, M., Beltrán-Garrayo, L., del Blanco-Barredo, M. d. C., et al. (2023). Spanish validation of two social media appearance-related constructs. Body Image. https://doi.org/10.1016/j.bodyim.2023.04.004
31. Rounsefell, K., Gibson, S., McLean, S. A., et al. (2019). Social media, body image and food choices in healthy young adults: A mixed methods systematic review. Nutrition & Dietetics. https://doi.org/10.1111/1747-0080.12581
32. Sap, M., Swayamdipta, S., Vianna, L., Zhou, X., Choi, Y., & Smith, N. A. (2022). Annotators with Attitudes: How Annotator Beliefs And Identities Bias Toxic Language Detection. NAACL 2022. https://doi.org/10.18653/v1/2022.naacl-main.431
33. Schaefer, L. M., Burke, N. L., Thompson, J. K., et al. (2015). Development and validation of the Sociocultural Attitudes Towards Appearance Questionnaire-4 (SATAQ-4). Psychological Assessment. https://doi.org/10.1037/a0037917
34. Scheuerman, M. K., Jiang, J. A., Fiesler, C., & Brubaker, J. R. (2021). A Framework of Severity for Harmful Content Online. Proceedings of the ACM on Human-Computer Interaction. https://doi.org/10.1145/3479512
35. Shannon, H., Bush, K., Villeneuve, P. J., Hellemans, K. G. C., & Guimond, S. (2022). Problematic Social Media Use in Adolescents and Young Adults: Systematic Review and Meta-analysis. JMIR Mental Health. https://doi.org/10.2196/33450
36. Shelby, R., Rismani, S., Henne, K., et al. (2023). Sociotechnical Harms of Algorithmic Systems: Scoping a Taxonomy for Harm Reduction. AIES 2023. https://doi.org/10.1145/3600211.3604673
37. Tiggemann, M., & Slater, A. (2003). Thin ideals in music television: A source of social comparison and body dissatisfaction. International Journal of Eating Disorders. https://doi.org/10.1002/eat.10214
38. Tiggemann, M., & Zaccardo, M. (2015). "Exercise to be fit, not skinny": The effect of fitspiration imagery on women's body image. Body Image. https://doi.org/10.1016/j.bodyim.2015.06.003
39. Tiggemann, M., & Zaccardo, M. (2016). 'Strong is the new skinny': A content analysis of #fitspiration images on Instagram. Journal of Health Psychology. https://doi.org/10.1177/1359105316639436
40. Tiggemann, M., Hayden, S., Brown, Z., & Veldhuis, J. (2018). The effect of Instagram "likes" on women's social comparison and body dissatisfaction. Body Image. https://doi.org/10.1016/j.bodyim.2018.07.002
41. Weidinger, L., Uesato, J., Rauh, M., et al. (2022). Taxonomy of Risks posed by Language Models. FAccT 2022. https://doi.org/10.1145/3531146.3533088
42. Ziems, C., Held, W., Shaikh, O., Chen, J., Zhang, Z., & Yang, D. (2024). Can Large Language Models Transform Computational Social Science?. Computational Linguistics. https://doi.org/10.1162/coli_a_00502
43. de Vries, D. A., Möller, A. M., Wieringa, M. S., Eigenraam, A. W., & Hamelink, K. (2017). Social Comparison as the Thief of Joy: Emotional Consequences of Viewing Strangers' Instagram Posts. Media Psychology. https://doi.org/10.1080/15213269.2016.1267647
