"""Contrato POI_PACKAGE v1.0 — espejo local, de solo lectura, del real.

Fuente de verdad: `app/api/v1/schemas/poi_package.py` en el repositorio
UBIGUIA (backend), verificado línea por línea el 2026-09-02 contra el
commit `fbbb0304774baeabc01bbe3512bf3e38056d31b0` (rama `pablo-v1`),
junto con `app/services/poi_package_validator.py`,
`app/services/poi_package_ingestion_service.py` y
`tests/test_poi_package_ingestion.py` del mismo repositorio.

Este archivo NO importa nada de UBIGUIA (son repositorios separados,
ver M7.0/M7.2A) y NO reproduce el ORM/SQL del backend — solo el
CONTRATO de entrada: los mismos nombres de campo, los mismos enums
fijos (`CHECK` reales) y la misma forma de las colecciones, para que
`ESQUEMA_POI_PACKAGE` pueda usarse como `output_config.format` en la
llamada estructurada a Claude (ver `proveedor_anthropic.py`) y para que
`validador.py` pueda chequear localmente lo mínimo antes de la revisión
humana.

Si el contrato real cambia en UBIGUIA, este archivo queda desactualizado
hasta que alguien lo revise a mano — es una sincronización manual
deliberada (ver M7.2A sección 18: "no crear sincronización frágil
automática de cientos de campos"; una única superficie de contrato,
revisada humanamente, es preferible a una tubería de generación de
código entre dos repositorios independientes en esta etapa).

IMPORTANTE — dos diferencias deliberadas frente al Pydantic real:

1. Los campos `tipo`/`tipo_fuente` de POI/OBRA/ELEMENTO/SUBELEMENTO/
   RELACION/FUENTE son códigos de CATÁLOGO (tablas `tipos_*` de
   UBIGUIA), no un enum fijo — el propio backend los valida en Fase B
   contra la base real (`UNKNOWN_CATALOG_CODE`, nunca autocreación).
   Este archivo los expone como `str` libre en el JSON Schema (no se
   puede saber aquí qué catálogo existe hoy en UBIGUIA) y además
   publica `CATALOGOS_CONOCIDOS`: una foto ORIENTATIVA de los códigos
   ya sembrados por M5.2/M6.2, para guiar al prompt sin inventar
   restricciones que el backend no impone realmente. La comprobación
   real contra la base queda para M7.2B.
2. Los campos opcionales del Pydantic real (`Optional[...] = None`) se
   representan aquí como `["<tipo>", "null"]` cuando son objetos/
   números, y como `string` simple (posiblemente vacío) cuando son
   texto — mismo criterio que ya usa el proveedor Anthropic existente
   para `FuenteInvestigacion` (ver `ESQUEMA_FUENTE` en
   `proveedor_anthropic.py`): "dato no disponible" es texto vacío, no
   `null`, salvo que el tipo no admita representarlo así.
"""

SCHEMA_VERSION_SOPORTADA = "1.0"

# ---------------------------------------------------------------------------
# Enums fijos (CHECK reales de UBIGUIA) -- copia literal de
# app/api/v1/schemas/poi_package.py. No confundir con los catálogos de
# tabla (ver CATALOGOS_CONOCIDOS más abajo): esto son valores cerrados,
# aquello son filas de una tabla que puede crecer.
# ---------------------------------------------------------------------------

TIPOS_AFIRMACION_VALIDOS = (
    "HECHO_DOCUMENTADO", "OBSERVACION", "IDENTIFICACION", "INTERPRETACION",
    "INTERPRETACION_ICONOGRAFICA", "INTERPRETACION_HISTORIOGRAFICA",
    "TRADICION", "RELATO", "LEYENDA", "HIPOTESIS", "HECHO_DISPUTADO",
)
CERTEZAS_VALIDAS = ("ALTA", "MEDIA", "BAJA", "NO_VERIFICADA")
TIPOS_EVIDENCIA_VALIDOS = ("DOCUMENTO", "FOTOGRAFIA", "INSCRIPCION", "REGISTRO", "OBSERVACION", "OTRO")
CALIDADES_FUENTE_VALIDAS = ("A", "B", "C", "D")
POSTURAS_VALIDAS = ("APOYA", "CONTRADICE")
TIPOS_CONTENIDO_VALIDOS = ("PRINCIPAL", "SABER_MAS")
TIPOS_JUEGO_VALIDOS = ("ENCONTRAR", "IDENTIFICAR", "CONTAR", "COMPARAR", "INTERPRETAR", "RELACIONAR")
FORMAS_ZONA_VALIDAS = ("RECT",)
ESTADOS_DISCREPANCIA_VALIDOS = ("ABIERTA", "RESUELTA_EDITORIALMENTE")
TIPOS_AUDIO_VALIDOS = ("GENERAL", "COMPLEMENTARIO")
IDIOMAS_AUDIO_VALIDOS = ("es", "en", "pt")
ORIGENES_AUDIO_VALIDOS = ("EDITOR_TTS", "IA_TTS", "HUMANO")
MIMES_AUDIO_VALIDOS = ("audio/mpeg",)

# Colecciones "entidad-backed": comparten UN ÚNICO espacio de nombres de
# `codigo` (mismo criterio que `poi_package_validator.py` en UBIGUIA,
# `_validar_codigos_entidad_unicos`).
COLECCIONES_ENTIDAD = (
    "obras", "elementos", "subelementos", "personas", "historias",
    "acontecimientos", "simbolos", "relaciones",
)
# Colecciones con codigo propio, UNIQUE por tabla (M7.1B) -- cada una
# tiene su propio espacio de nombres, independiente entre sí y de
# COLECCIONES_ENTIDAD (mismo criterio que
# `_validar_codigos_por_tabla_unicos`).
COLECCIONES_TABLA_PROPIA = (
    "fuentes", "evidencias", "afirmaciones", "discrepancias",
    "contenidos", "audios", "imagenes", "juegos_observacion", "zonas_imagen",
)

# ---------------------------------------------------------------------------
# Catálogos conocidos (ORIENTATIVO -- ver advertencia en el docstring).
# Foto tomada el 2026-11-19 de las migraciones 0031/0032/0045/0046/0048
# de UBIGUIA. Si UBIGUIA carga catálogo nuevo, esta lista queda
# desactualizada hasta que se la revise a mano -- no bloquea nada
# localmente (ver `validador.py`: un tipo fuera de esta lista es
# advertencia, no error).
# ---------------------------------------------------------------------------
CATALOGOS_CONOCIDOS = {
    "tipos_poi": (
        "CEMENTERIO", "MUSEO", "MONUMENTO", "PLAZA", "PUNTO_INTERES",
        "IGLESIA", "TEATRO", "PARQUE", "EDIFICIO", "OBSERVATORIO",
    ),
    "tipos_obra": (
        "TUMBA", "EDIFICIO_HISTORICO", "MONUMENTO", "ESPACIO_VERDE",
        "ELEMENTO_ARQUITECTONICO_PAISAJISTICO",
    ),
    "tipos_elemento": ("ESCULTURA", "PLACA", "INSCRIPCION", "ELEMENTO_ARQUITECTONICO"),
    "tipos_subelemento": (),
    "tipos_relacion": (
        "ENTERRADO_EN", "REPRESENTA", "AUTOR_DE", "IMPULSOR_DE", "ORIGEN_DE",
    ),
    "tipos_fuente": ("OFICIAL_INSTITUCIONAL", "PUBLICACION", "PRENSA", "WEB", "FUENTE_FISICA", "OTRO"),
}

# Clasificación operativa de `calidad` de FUENTE (A-D), tal como quedó
# cerrada en UBIGUIA (`docs/architecture/ESPECIFICACION_EDITOR_UBIGUIA_
# POI_ENRIQUECIDO_v1.1.md`, sección 9) -- dimensión de confiabilidad,
# ortogonal a `tipo_fuente` (naturaleza/formato). Se expone acá para que
# el prompt la use tal cual, en vez de que Claude la reinvente.
CALIDAD_FUENTE_DESCRIPCION = {
    "A": "primaria / oficial / académica",
    "B": "institucional / especializada",
    "C": "guía o sitio especializado sujeto a contraste",
    "D": "pista sin respaldo suficiente",
}


# ---------------------------------------------------------------------------
# JSON Schema para output_config.format (Structured Outputs de Claude).
# Mismo estilo que ESQUEMA_FUENTE/ESQUEMA_CONTRADICCION ya existentes en
# proveedor_anthropic.py: sin $ref/$defs (no se confirmó soporte en la
# integración actual), additionalProperties=False en todo objeto, campos
# opcionales de texto como string (posiblemente vacío) en vez de null.
# ---------------------------------------------------------------------------

# El backend acepta Dict[str, str] con cualquier clave de idioma
# (JSONB abierto). Acá se restringe a solo "es": el Editor todavía no
# investiga en otro idioma (traducción es una etapa posterior del
# ROADMAP), y el resto del esquema exige additionalProperties=False en
# todo objeto (ver test_additionalProperties_false_en_todos_los_
# objetos_del_esquema en tests/test_proveedor_anthropic.py) -- admitir
# "en"/"pt" acá sin usarlos todavía violaría esa invariante sin motivo.
_TEXTO_IDIOMA_REQUERIDO = {
    "type": "object",
    "properties": {"es": {"type": "string"}},
    "required": ["es"],
    "additionalProperties": False,
}
_TEXTO_IDIOMA_OPCIONAL = {
    "type": ["object", "null"],
    "properties": {"es": {"type": "string"}},
    "required": ["es"],
    "additionalProperties": False,
}
_FECHA_PARCIAL = {
    "type": ["object", "null"],
    "properties": {
        "anio": {"type": ["integer", "null"]},
        "mes": {"type": ["integer", "null"]},
        "dia": {"type": ["integer", "null"]},
    },
    "required": ["anio", "mes", "dia"],
    "additionalProperties": False,
}

# `PackageMetadata` -- campo `package`, OBLIGATORIO en `POIPackage`
# real (se pasó por alto al escribir este archivo en M7.2A; detectado
# recién en M7.2B al conectar con la API real -- ver `ensamblador.py`).
TIPOS_SOURCE_VALIDOS = ("EDITOR", "RESEARCH_AGENT", "IMPORT")
_PACKAGE_METADATA = {
    "type": "object",
    "properties": {
        "source_type": {"type": "string", "enum": list(TIPOS_SOURCE_VALIDOS)},
        "actor": {"type": "string"},
        "generated_at": {"type": ["string", "null"]},
    },
    "required": ["source_type", "actor", "generated_at"],
    "additionalProperties": False,
}

# `GeodataPoi` real (OCT-1A, app/api/v1/schemas/poi_package.py) --
# agregado acá recién en el cierre de producción (sección 1 del plan de
# cierre): contrato.py había quedado desactualizado respecto de esta
# feature desde que se sincronizó por última vez. `latitud`/`longitud`
# viajan juntas o ninguna (mismo criterio que el backend real: un objeto
# parcial no tiene sentido). Usado por `validador.py` para los chequeos
# de rango -- NO por `ensamblador.py`/`contrato_etapas.py` como parte de
# ningún esquema enviado a Claude (ver nota en `_POI` más abajo).
_GEODATA_POI = {
    "type": "object",
    "properties": {
        "latitud": {"type": "number", "minimum": -90, "maximum": 90},
        "longitud": {"type": "number", "minimum": -180, "maximum": 180},
    },
    "required": ["latitud", "longitud"],
    "additionalProperties": False,
}

# IMPORTANTE -- `_POI` se reutiliza TAL CUAL en
# `contrato_etapas.ESQUEMA_ETAPA1A_ESTRUCTURA` como el `output_config.
# format` real de la llamada estructurada a Claude de ETAPA 1. Por eso
# NUNCA se le agregan `geodata`/`destino_ref` acá, aunque el `poi` real
# del backend sí los admita (ver `_GEODATA_POI` arriba): pedírselos al
# LLM significaría que invente coordenadas/destino, y además vuelve a
# arriesgar el límite de "compiled grammar" ya sufrido en M7.2A. Ambos
# campos se fusionan de forma puramente local y determinista en
# `ensamblador.py`, a partir de `poi.json` (gestionado por la UI vía
# `poi_manager.get_poi_geodata()`/`get_poi_destino_ref()`) -- el mismo
# criterio ya usado para `audios` (que tampoco lo produce el LLM). El
# `poi_package.json` final SÍ puede llevarlos (son opcionales en el
# `poi` real); `validador.py` los valida con `_GEODATA_POI` sobre el
# package ya ensamblado, nunca sobre lo que el LLM devuelve.
_POI = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "tipo": {"type": "string"},
        "nombre": {"type": "string"},
    },
    "required": ["codigo", "tipo", "nombre"],
    "additionalProperties": False,
}

_OBRA = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "poi_ref": {"type": "string"},
        "tipo": {"type": "string"},
        "nombre": {"type": "string"},
    },
    "required": ["codigo", "poi_ref", "tipo", "nombre"],
    "additionalProperties": False,
}

_ELEMENTO = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "obra_ref": {"type": "string"},
        "tipo": {"type": "string"},
        "nombre": {"type": "string"},
        "observable": {"type": ["boolean", "null"]},
    },
    "required": ["codigo", "obra_ref", "tipo", "nombre", "observable"],
    "additionalProperties": False,
}

_SUBELEMENTO = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "elemento_ref": {"type": "string"},
        "tipo": {"type": "string"},
        "nombre": {"type": "string"},
    },
    "required": ["codigo", "elemento_ref", "tipo", "nombre"],
    "additionalProperties": False,
}

_PERSONA = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "nombre": {"type": "string"},
        "nombre_alternativo": {"type": "string"},
        "resumen_identificacion": {"type": "string"},
    },
    "required": ["codigo", "nombre", "nombre_alternativo", "resumen_identificacion"],
    "additionalProperties": False,
}

_HISTORIA = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "titulo": {"type": "string"},
        "resumen": {"type": "string"},
    },
    "required": ["codigo", "titulo", "resumen"],
    "additionalProperties": False,
}

_ACONTECIMIENTO = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "titulo": {"type": "string"},
        "descripcion_breve": {"type": "string"},
        "fecha": _FECHA_PARCIAL,
        "fecha_fin": _FECHA_PARCIAL,
    },
    "required": ["codigo", "titulo", "descripcion_breve", "fecha", "fecha_fin"],
    "additionalProperties": False,
}

_SIMBOLO = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "nombre": {"type": "string"},
        "descripcion_general": {"type": "string"},
    },
    "required": ["codigo", "nombre", "descripcion_general"],
    "additionalProperties": False,
}

_RELACION = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "tipo": {"type": "string"},
        "origen_ref": {"type": "string"},
        "destino_ref": {"type": "string"},
    },
    "required": ["codigo", "tipo", "origen_ref", "destino_ref"],
    "additionalProperties": False,
}

_FUENTE = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "tipo_fuente": {"type": "string"},
        "titulo": {"type": "string"},
        "autor_institucion": {"type": "string"},
        "url": {"type": "string"},
        "referencia": {"type": "string"},
        "fecha": _FECHA_PARCIAL,
        "fecha_consulta": {"type": "string"},
        "calidad": {"type": "string", "enum": list(CALIDADES_FUENTE_VALIDAS)},
        "notas": {"type": "string"},
    },
    "required": [
        "codigo", "tipo_fuente", "titulo", "autor_institucion", "url",
        "referencia", "fecha", "fecha_consulta", "calidad", "notas",
    ],
    "additionalProperties": False,
}

_EVIDENCIA = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "fuente_ref": {"type": "string"},
        "tipo": {"type": "string", "enum": list(TIPOS_EVIDENCIA_VALIDOS)},
        "detalle": {"type": "string"},
        "ubicacion_en_fuente": {"type": "string"},
    },
    "required": ["codigo", "fuente_ref", "tipo", "detalle", "ubicacion_en_fuente"],
    "additionalProperties": False,
}

_VINCULO_EVIDENCIA = {
    "type": "object",
    "properties": {
        "evidencia_ref": {"type": "string"},
        "stance": {"type": "string", "enum": list(POSTURAS_VALIDAS)},
    },
    "required": ["evidencia_ref", "stance"],
    "additionalProperties": False,
}

_AFIRMACION = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "entidad_ref": {"type": "string"},
        "tipo": {"type": "string", "enum": list(TIPOS_AFIRMACION_VALIDOS)},
        "texto": {"type": "string"},
        "certeza": {"type": "string", "enum": list(CERTEZAS_VALIDAS)},
        "evidencias": {"type": "array", "items": _VINCULO_EVIDENCIA},
    },
    "required": ["codigo", "entidad_ref", "tipo", "texto", "certeza", "evidencias"],
    "additionalProperties": False,
}

_DISCREPANCIA = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "tema": {"type": "string"},
        "detalle": {"type": "string"},
        "estado": {"type": "string", "enum": list(ESTADOS_DISCREPANCIA_VALIDOS)},
        "afirmaciones_ref": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["codigo", "tema", "detalle", "estado", "afirmaciones_ref"],
    "additionalProperties": False,
}

_CONTENIDO = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "entidad_ref": {"type": "string"},
        "tipo": {"type": "string", "enum": list(TIPOS_CONTENIDO_VALIDOS)},
        "titulo": _TEXTO_IDIOMA_OPCIONAL,
        "texto": _TEXTO_IDIOMA_REQUERIDO,
        "orden": {"type": "integer"},
        "afirmaciones_ref": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["codigo", "entidad_ref", "tipo", "titulo", "texto", "orden", "afirmaciones_ref"],
    "additionalProperties": False,
}

_ASSET_REF = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["REMOTE_URL", "LOCAL_UPLOAD"]},
        "url": {"type": "string"},
        "asset_ref": {"type": "string"},
    },
    "required": ["kind", "url", "asset_ref"],
    "additionalProperties": False,
}

_IMAGEN = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "entidad_ref": {"type": "string"},
        "asset": _ASSET_REF,
        "descripcion": _TEXTO_IDIOMA_OPCIONAL,
        "alt": _TEXTO_IDIOMA_OPCIONAL,
        "autor": {"type": "string"},
        "derechos": {"type": "string"},
        "fuente_ref": {"type": "string"},
        "orden": {"type": "integer"},
    },
    "required": [
        "codigo", "entidad_ref", "asset", "descripcion", "alt",
        "autor", "derechos", "fuente_ref", "orden",
    ],
    "additionalProperties": False,
}

_ZONA_IMAGEN = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "imagen_ref": {"type": "string"},
        "entidad_ref": {"type": "string"},
        "forma": {"type": "string", "enum": list(FORMAS_ZONA_VALIDAS)},
        "x": {"type": "number"},
        "y": {"type": "number"},
        "ancho": {"type": "number"},
        "alto": {"type": "number"},
        "descripcion": _TEXTO_IDIOMA_OPCIONAL,
    },
    "required": ["codigo", "imagen_ref", "entidad_ref", "forma", "x", "y", "ancho", "alto", "descripcion"],
    "additionalProperties": False,
}

_JUEGO_OBSERVACION = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "entidad_ref": {"type": "string"},
        "tipo": {"type": "string", "enum": list(TIPOS_JUEGO_VALIDOS)},
        "consigna": _TEXTO_IDIOMA_REQUERIDO,
        "pista": _TEXTO_IDIOMA_OPCIONAL,
        "explicacion_post_respuesta": _TEXTO_IDIOMA_REQUERIDO,
        "orden": {"type": "integer"},
        "zonas_imagen_ref": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "codigo", "entidad_ref", "tipo", "consigna", "pista",
        "explicacion_post_respuesta", "orden", "zonas_imagen_ref",
    ],
    "additionalProperties": False,
}

_AUDIO = {
    "type": "object",
    "properties": {
        "codigo": {"type": "string"},
        "contenido_ref": {"type": "string"},
        "idioma": {"type": "string", "enum": list(IDIOMAS_AUDIO_VALIDOS)},
        "tipo_audio": {"type": "string", "enum": list(TIPOS_AUDIO_VALIDOS)},
        "orden": {"type": "integer", "minimum": 0},
        "archivo": {"type": "string"},
        "duracion_seg": {"type": "integer", "minimum": 1},
        "mime": {"type": "string", "enum": list(MIMES_AUDIO_VALIDOS)},
        "origen": {"type": "string", "enum": list(ORIGENES_AUDIO_VALIDOS)},
    },
    "required": [
        "codigo", "contenido_ref", "idioma", "tipo_audio", "orden",
        "archivo", "duracion_seg", "mime", "origen",
    ],
    "additionalProperties": False,
}

# Raíz del contrato -- los mismos nombres de colección + schema_version
# que `POIPackage` en UBIGUIA. Todas las colecciones son arrays y
# pueden quedar vacíos (M7.2A sección 4: "no exigir que una
# investigación necesariamente produzca filas en todas las colecciones").
#
# `audios` es la única colección que NO produce el LLM: se asocia
# localmente después de ETAPA 2 (ver `audios.py`) y por eso queda
# fuera de `required` -- un package sin audios sigue siendo válido
# (el backend le da `[]` por defecto).
ESQUEMA_POI_PACKAGE = {
    "type": "object",
    "properties": {
        "schema_version": {"type": "string"},
        "package": _PACKAGE_METADATA,
        "poi": _POI,
        "obras": {"type": "array", "items": _OBRA},
        "elementos": {"type": "array", "items": _ELEMENTO},
        "subelementos": {"type": "array", "items": _SUBELEMENTO},
        "personas": {"type": "array", "items": _PERSONA},
        "historias": {"type": "array", "items": _HISTORIA},
        "acontecimientos": {"type": "array", "items": _ACONTECIMIENTO},
        "simbolos": {"type": "array", "items": _SIMBOLO},
        "relaciones": {"type": "array", "items": _RELACION},
        "fuentes": {"type": "array", "items": _FUENTE},
        "evidencias": {"type": "array", "items": _EVIDENCIA},
        "afirmaciones": {"type": "array", "items": _AFIRMACION},
        "discrepancias": {"type": "array", "items": _DISCREPANCIA},
        "contenidos": {"type": "array", "items": _CONTENIDO},
        "audios": {"type": "array", "items": _AUDIO},
        "imagenes": {"type": "array", "items": _IMAGEN},
        "zonas_imagen": {"type": "array", "items": _ZONA_IMAGEN},
        "juegos_observacion": {"type": "array", "items": _JUEGO_OBSERVACION},
    },
    "required": [
        "schema_version", "package", "poi", "obras", "elementos", "subelementos",
        "personas", "historias", "acontecimientos", "simbolos", "relaciones",
        "fuentes", "evidencias", "afirmaciones", "discrepancias",
        "contenidos", "imagenes", "zonas_imagen", "juegos_observacion",
    ],
    "additionalProperties": False,
}
