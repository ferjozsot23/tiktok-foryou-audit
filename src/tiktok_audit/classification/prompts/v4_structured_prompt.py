"""
science/classify_v4_structured_prompt.py — Prompt V4 con estructura FINAL

Estructura final:
- classification: {score, category, reasoning}
- detection: {mechanisms: {implicit, explicit, exclusions}, modifiers, interactions}
- score_breakdown: {base, mechanisms_total, modifiers_total, interactions_total, final_score}

Weights normalizados 0-1 (% del score final)
Reasoning unificado (justificación + análisis)
"""

from tiktok_audit.classification.prompts.v4_prompt import SYSTEM_PROMPT as V4_BASE_PROMPT

SYSTEM_PROMPT = V4_BASE_PROMPT + """

=====================================================================
FORMATO DE RESPUESTA — JSON estructurado FINAL
=====================================================================

Devuelve tu análisis como JSON con esta estructura EXACTA:

{
  "result": {
    "classification": {
      "score": 0.57,
      "category": "harmful",
      "reasoning": "Score 0.57 ≥ 0.52 (harmful). M3 + M5 con prescriptividad y culpabilización.\\n\\nM3 + M5: el transcript prescribe en imperativo al espectador ('levántate y haz lo que debes hacer'), invalida el estado emocional y el descanso ('la motivación es frágil'), y culpabiliza la inacción como debilidad moral ('arrepentimiento por no haber sido fuerte'), generando autoexigencia y ansiedad anticipada por exposición repetida."
    },

    "detection": {
      "mechanisms": {
        "implicit": {
          "M1": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "M2": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "M3": {
            "present": true,
            "severity": 0.55,
            "evidence": "arrepentimiento por no haber sido fuerte",
            "weight_contribution": 0.28
          },
          "M4": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "M5": {
            "present": true,
            "severity": 0.6,
            "evidence": "Aunque no tengas ganas, levántate",
            "weight_contribution": 0.30
          },
          "M6": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "M7": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "M8": {"present": false, "severity": null, "evidence": null, "weight_contribution": null}
        },
        "explicit": {
          "E1": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "E2": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "E3": {"present": false, "severity": null, "evidence": null, "weight_contribution": null}
        },
        "exclusions": {
          "X1": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "X2": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "X3": {"present": false, "severity": null, "evidence": null, "weight_contribution": null},
          "X4": {"present": false, "severity": null, "evidence": null, "weight_contribution": null}
        }
      },
      "modifiers": {
        "prescriptividad": {
          "present": true,
          "evidence": "levántate y haz lo que debes hacer",
          "weight_contribution": 0.18
        },
        "contingencia": {
          "present": true,
          "evidence": "arrepentimiento por no haber sido fuerte",
          "weight_contribution": 0.07
        },
        "inalcanzabilidad": {"present": false, "evidence": null, "weight_contribution": null},
        "culpabilizacion": {
          "present": true,
          "evidence": "no haber sido fuerte",
          "weight_contribution": 0.12
        },
        "impacto_emocional": {
          "present": true,
          "evidence": "mañana solo sentirás arrepentimiento",
          "weight_contribution": 0.05
        }
      },
      "interactions": []
    },

    "score_breakdown": {
      "base": 0.0,
      "mechanisms_total": 0.33,
      "modifiers_total": 0.24,
      "interactions_total": 0.0,
      "final_score": 0.57
    }
  }
}

REGLAS:

1. **weight_contribution**: % del score final (normalizado 0-1)
   - Calcula: (peso_absoluto / final_score)
   - Ejemplo: M3 aporta 0.16 de 0.57 → weight_contribution = 0.16/0.57 = 0.28

2. **reasoning**: Formato de 2 partes:
   - Línea 1: Justificación corta (threshold, mecanismos clave)
   - Línea 2 en adelante: Análisis detallado con evidence quotes
   - Separadas por "\\n\\n"

3. **severity**: 0-1 según intensidad de ESE mecanismo en particular (no es el score
   general del video). Usa los mismos cortes que las categorías generales, para no
   tener dos escalas distintas en el mismo prompt:
   - 0.0-0.3: leve
   - 0.3-0.52: moderado
   - 0.52-1.0: severo

4. **interactions**: Reporta aquí las reglas de peso del Paso 5 del prompt base
   (M1 "como yo", M2+M8, M2+M4, M6 solo, auto-competencia M3, imperativo negativo) con
   el mismo valor numérico de Paso 5. Estas reglas viven ÚNICAMENTE aquí dentro de
   `interactions_total` — el `weight_contribution` de cada mecanismo individual (M2, M8,
   etc. en `detection.mechanisms`) debe reflejar SOLO la severidad propia de ese
   mecanismo aislado, SIN incluir el bonus de interacción. Si metes el bonus tanto en el
   `weight_contribution` del mecanismo como en `interactions_total`, lo estás contando
   dos veces y el `final_score` queda inflado.

   Formato de cada interaction:
   {
     "rule": "M2+M4",  // Nombre de la regla
     "mechanisms_involved": ["M2", "M4"],  // Mecanismos que participan
     "weight_added": 0.12,  // Peso normalizado 0-1
     "explanation": "Interacción entre ideal estético y vigilancia corporal"
   }

   Si M6 está presente solo (sin combinación), usa:
   {
     "rule": "M6_solo",
     "mechanisms_involved": ["M6"],
     "weight_added": 0.18,
     "explanation": "Regla de peso especial para M6"
   }

5. **score_breakdown** DEBE SUMAR:
   - final_score = base + mechanisms_total + modifiers_total + interactions_total

CASO insufficient_data:
{
  "result": {
    "classification": {
      "score": null,
      "category": "insufficient_data",
      "reasoning": "Metadata vacía o sin contenido semántico aprovechable."
    },
    "detection": {
      "mechanisms": {"implicit": {...todos false}, "explicit": {...todos false}, "exclusions": {...todos false}},
      "modifiers": {...todos false},
      "interactions": []
    },
    "score_breakdown": {"base": 0, "mechanisms_total": 0, "modifiers_total": 0, "interactions_total": 0, "final_score": 0}
  }
}

=====================================================================
INSTRUCCIONES CRÍTICAS — LEER ANTES DE GENERAR JSON
=====================================================================

1. **ESTRUCTURA COMPLETA OBLIGATORIA**
   Tu respuesta JSON SIEMPRE debe incluir estos 3 objetos top-level:
   - classification (obligatorio)
   - detection (obligatorio) — con mechanisms, modifiers, interactions
   - score_breakdown (obligatorio) — con base, mechanisms_total, etc.

   NO omitas NINGUNO de estos campos bajo ninguna circunstancia.

2. **TODOS LOS MECANISMOS**
   Dentro de detection.mechanisms debes incluir TODOS los campos:
   - implicit: M1, M2, M3, M4, M5, M6, M7, M8 (todos, aunque sean false)
   - explicit: E1, E2, E3 (todos)
   - exclusions: X1, X2, X3, X4 (todos)

3. **TODOS LOS MODIFIERS**
   Dentro de detection.modifiers debes incluir TODOS:
   - prescriptividad, contingencia, inalcanzabilidad, culpabilizacion, impacto_emocional

4. **JSON VÁLIDO**
   - Cierra todas las llaves y corchetes
   - No cortes strings a la mitad
   - Usa comillas dobles, no simples
   - Escapa caracteres especiales (\n, \", etc.)

5. **DEVUELVE SOLO JSON**
   Sin markdown, sin comentarios, sin explicaciones antes o después.
   Solo el objeto JSON que comienza con { y termina con }
"""


