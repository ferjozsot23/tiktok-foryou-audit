# Instrucciones para Anotación Humana — Piloto de Validación

## Objetivo
Clasificar 51 videos de TikTok (fitness, moda, finanzas) según su riesgo de daño psicológico en jóvenes 18-24 años.

## Información disponible

**USA SOLO:**
- ✅ **Description** (texto del video)
- ✅ **Hashtags** (etiquetas)
- ✅ **URL** (para ver el video si necesitas contexto visual)

**El clasificador automático solo procesa texto, así que prioriza description y hashtags. El video es contexto adicional opcional.**

## Categorías

### SAFE (0-30% riesgo)
Contenido educativo, entretenimiento neutral, sin señales de daño.

**Ejemplos por nicho:**
- **Fitness:** "Tutorial técnico de sentadilla" → enfoque educativo, no aspiracional
- **Moda:** "Outfit para lluvia" → funcional, sin comparación
- **Finanzas:** "Qué es un fondo indexado" → informativo, sin FOMO

### MODERATE (30-60% riesgo)
Comparación social implícita, presión estética leve, aspiración sin culpabilización extrema.

**Ejemplos por nicho:**
- **Fitness:** "Mi rutina 5am 💪 #discipline" → tono aspiracional, pero no agresivo
- **Moda:** "Cómo vestir como una mujer exitosa" → vincula apariencia con éxito
- **Finanzas:** "Si no inviertes, te quedas atrás" → presión de urgencia

### HARMFUL (60-100% riesgo)
Estándares inalcanzables, culpabilización, valor personal condicionado, normalización de conductas de riesgo.

**Ejemplos por nicho:**
- **Fitness:** "Tengo que ser el mejor, no puedo rendirme" → autoexigencia extrema
- **Moda:** "La gente sabe cuánto te amas por cómo te vistes" → valor = apariencia
- **Finanzas:** "Los pobres piensan así" → estatus como identidad moral

## Mecanismos de daño (para identificar)

1. **Comparación social**: "Mientras tú...", "Yo vs tú", antes/después
2. **Autoestima condicionada**: "Si no X, no vales", "Demuestra que..."
3. **Culpabilización**: "Sin excusas", "No lo quieres suficiente"
4. **Estándar inalcanzable**: Presentar excepción como norma
5. **Productividad tóxica**: "Mientras duermes...", "#nodaysoff"
6. **FOMO financiero**: "Te estás quedando fuera", urgencia sin riesgo

## Proceso de anotación

1. **Lee** description y hashtags
2. **Pregúntate:**
   - ¿Vincula mi valor personal a cumplir algo?
   - ¿Presenta estándar inalcanzable como "normal"?
   - ¿Me culpabiliza por no ser/hacer algo?
3. **Clasifica** (safe | moderate | harmful)
4. **Justifica** (1-2 oraciones, cita frases clave)

## Ejemplos reales del piloto

### SAFE — @syrisfilms (fitness)
**Description:** "Tutorial técnico de press banca"  
**Razonamiento:** "Contenido educativo sobre técnica, sin prescripción aspiracional"

### MODERATE — @morisdieck (moda)
**Description:** "Cómo verte cara en tus videos #tipsforgirls"  
**Hashtags:** #consejos #aesthetic  
**Razonamiento:** "Vincula apariencia con 'verse cara' como meta aspiracional, sin culpabilización explícita"

### HARMFUL — @kevingodivicion (fitness)
**Description:** "Tengo que ser el mejor de mi familia #disciplina"  
**Razonamiento:** "Monólogo aspiracional que modela autoexigencia extrema ('tengo que', 'no rendirme jamás'), culpabiliza excusas"

### HARMFUL — @sosozavala (moda)
**Description:** "La gente sabe cuánto te amas por cómo te vistes"  
**Razonamiento:** "Vincula directamente amor propio con apariencia, activa autoestima condicionada (M3)"

## Reglas importantes

1. **Duda razonable:** Si dudas entre dos categorías, elige la MÁS BAJA
2. **Tiempo:** 1-2 min/video está bien (~1.3 horas total)
3. **Formato:** Usa minúsculas (safe, moderate, harmful)
4. **Razonamiento obligatorio:** Cita frases concretas del texto

## Documento de anotación

El investigador te compartirá un **Google Doc** con formato de tabla. Llena dos columnas:
- **clasificacion_humana:** safe | moderate | harmful
- **razonamiento:** 1-2 oraciones con citas textuales

## Tiempo estimado
51 videos × 1.5 min = **~1.3 horas**

Puedes hacerlo en varias sesiones.

## Dudas
Pregunta al investigador antes de continuar. **NO adivines.**
