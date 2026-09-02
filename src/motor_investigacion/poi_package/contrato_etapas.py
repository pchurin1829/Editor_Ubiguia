"""Esquemas de Structured Outputs para el pipeline de 3 etapas (M7.2A2).

M7.2A intentó pedirle a Claude las 17 colecciones de POI_PACKAGE en una
única llamada estructurada: la API la rechaza (`400 "The compiled
grammar is too large"`, ver `proveedor_anthropic.py`). M7.2A2 midió
empíricamente (preflight de `output_config.format`, cero tokens
facturados en cada intento) varias particiones posibles antes de
elegir esta -- **con la herramienta `web_search` incluida** (Etapa 1
la necesita en producción; el presupuesto de "compiled grammar" lo
comparten el esquema Y la herramienta, medido aparte: sin la
herramienta el techo es más alto):

- "estructura + relaciones, SIN historias/acontecimientos" (7
  colecciones: poi/obras/elementos/subelementos/personas/simbolos/
  relaciones) -- 2177 caracteres de JSON Schema, CON `web_search` --
  SÍ compila.
- Agregar historias U acontecimientos (8 colecciones) todavía compila
  (2434 / 2966 caracteres); agregar las DOS (9 colecciones, 3223
  caracteres) ya NO compila con la herramienta activa -- aunque ese
  mismo esquema de 9 colecciones SÍ compilaba sin la herramienta. Por
  eso ETAPA 1A directamente no las pide: coincide con la propia lista
  "principalmente" de la sección 3 de este incremento (que tampoco
  menciona historias/acontecimientos) y con que son, en la práctica,
  las dos colecciones menos usadas de todo el modelo (0 en el piloto
  Sarmiento completo). Siguen siendo colecciones válidas del contrato
  POI_PACKAGE real -- este pipeline las deja en `[]` (arrays vacíos
  válidos, M7.2A2 sección 6), no las elimina del contrato.
- "epistemología" (fuentes/evidencias/afirmaciones/discrepancias) --
  2665 caracteres, CON `web_search` -- SÍ compila.
- "experiencia" (contenidos/juegos_observacion, 2 colecciones, SIN
  herramienta -- Etapa 2 no busca en la web) -- 1725 caracteres -- SÍ
  compila.

Por eso ETAPA 1 (Investigación) hace DOS llamadas Structured Outputs
más chicas puertas adentro (`ESQUEMA_ETAPA1A_ESTRUCTURA` +
`ESQUEMA_ETAPA1B_EPISTEMOLOGIA`) en vez de una sola -- sigue siendo UNA
etapa del pipeline de cara al Motor/UI (un solo `research_knowledge.json`,
una sola transición de estado), solo cambia cuántas llamadas HTTP hace
por dentro. ETAPA 2 (Experiencia) sigue siendo una única llamada.

No se copian campos nuevos: cada esquema reutiliza exactamente los
mismos sub-esquemas ya definidos en `contrato.py` (que sigue siendo la
única fuente de verdad del contrato POI_PACKAGE v1.0 real) -- esto es
solo una reagrupación de esas mismas piezas en sobres más chicos.
"""
from . import contrato

ESQUEMA_ETAPA1A_ESTRUCTURA = {
    "type": "object",
    "properties": {
        "poi": contrato._POI,
        "obras": {"type": "array", "items": contrato._OBRA},
        "elementos": {"type": "array", "items": contrato._ELEMENTO},
        "subelementos": {"type": "array", "items": contrato._SUBELEMENTO},
        "personas": {"type": "array", "items": contrato._PERSONA},
        "simbolos": {"type": "array", "items": contrato._SIMBOLO},
        "relaciones": {"type": "array", "items": contrato._RELACION},
    },
    "required": ["poi", "obras", "elementos", "subelementos", "personas", "simbolos", "relaciones"],
    "additionalProperties": False,
}

ESQUEMA_ETAPA1B_EPISTEMOLOGIA = {
    "type": "object",
    "properties": {
        "fuentes": {"type": "array", "items": contrato._FUENTE},
        "evidencias": {"type": "array", "items": contrato._EVIDENCIA},
        "afirmaciones": {"type": "array", "items": contrato._AFIRMACION},
        "discrepancias": {"type": "array", "items": contrato._DISCREPANCIA},
    },
    "required": ["fuentes", "evidencias", "afirmaciones", "discrepancias"],
    "additionalProperties": False,
}

ESQUEMA_ETAPA2_EXPERIENCIA = {
    "type": "object",
    "properties": {
        "contenidos": {"type": "array", "items": contrato._CONTENIDO},
        "juegos_observacion": {"type": "array", "items": contrato._JUEGO_OBSERVACION},
    },
    "required": ["contenidos", "juegos_observacion"],
    "additionalProperties": False,
}

# Las 7 + 4 colecciones que produce ETAPA 1 (conocimiento) -- historias
# y acontecimientos quedan siempre en [] en este pipeline (ver
# docstring del módulo) -- y las 2 que produce ETAPA 2 (experiencia).
# Usadas por el ensamblador y por quien arme el contexto de ETAPA 2 a
# partir del resultado de ETAPA 1.
COLECCIONES_ETAPA1 = (
    "obras", "elementos", "subelementos", "personas",
    "simbolos", "relaciones", "fuentes", "evidencias", "afirmaciones", "discrepancias",
)
COLECCIONES_ETAPA2 = ("contenidos", "juegos_observacion")
