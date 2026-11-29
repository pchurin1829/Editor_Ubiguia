"""Validación local básica de POI_PACKAGE (M7.2A, sección 17).

Corre SIN red y SIN conocer el estado real de UBIGUIA -- es el paso
"validación local básica" del flujo de cierre de este incremento:

    Investigación IA -> POI_PACKAGE JSON -> validación local básica -> revisión humana

Por diseño NO valida contra la base de datos ni contra los catálogos
reales de UBIGUIA (eso es Fase B del backend, M7.1C, y se ejecutará
recién en M7.2B cuando este paquete se envíe). Lo que sí detecta,
siguiendo al pie de la letra el mínimo pedido en M7.2A sección 17:

- codigo faltante;
- codigo duplicado (respetando los dos espacios de nombres reales:
  `contrato.COLECCIONES_ENTIDAD` comparten uno solo, cada colección de
  `contrato.COLECCIONES_TABLA_PROPIA` tiene el suyo propio -- M7.1B);
- referencia inexistente (advertencia, no error: un `*_ref` que no
  resuelve dentro del propio package puede ser una reutilización real
  contra UBIGUIA -- M7.2A sección 7 -- que este validador no puede
  confirmar ni descartar sin red);
- enum inválido (los fijos, `contrato.py`; los de catálogo son
  advertencia porque `contrato.CATALOGOS_CONOCIDOS` es orientativo);
- claim sin evidencia (`afirmaciones[].evidencias` vacío);
- más de un CONTENIDO tipo PRINCIPAL por `entidad_ref` dentro del
  package (mismo criterio que `poi_package_validator.py` de UBIGUIA).

Más, fuera del mínimo pedido pero de bajo costo y directamente
relacionado con reglas explícitas de M7.2A:

- RELACION con `origen_ref == destino_ref` (autoreferencia, sección 6);
- `imagenes[].asset.kind == "LOCAL_UPLOAD"` (rechazado hoy por el
  backend, sección 13);
- `imagenes[]` sin `derechos` no vacío (advertencia editorial de
  licencia, sección 14 -- nunca bloquea la investigación).
"""
from dataclasses import dataclass

from . import contrato

NIVEL_ERROR = "ERROR"
NIVEL_ADVERTENCIA = "ADVERTENCIA"


@dataclass
class ProblemaPaquete:
    nivel: str  # NIVEL_ERROR | NIVEL_ADVERTENCIA
    coleccion: str
    codigo: str | None
    campo: str
    mensaje: str

    def __str__(self) -> str:  # pragma: no cover - solo para logs/UI
        identificador = self.codigo or "(sin codigo)"
        return f"[{self.nivel}] {self.coleccion}[{identificador}].{self.campo}: {self.mensaje}"


def tiene_errores(problemas: list[ProblemaPaquete]) -> bool:
    return any(p.nivel == NIVEL_ERROR for p in problemas)


def _codigo_de(objeto: dict) -> str:
    valor = objeto.get("codigo")
    return valor if isinstance(valor, str) else ""


def validar_poi_package(datos: dict, poi_padre_codigo: str | None = None) -> list[ProblemaPaquete]:
    """Punto de entrada único. `datos` es el dict ya parseado del
    `poi_package` (mismo shape que produce `contrato.ESQUEMA_POI_PACKAGE`).
    Nunca lanza excepción por datos de investigación imperfectos -- una
    investigación real puede llegar incompleta a revisión humana; solo
    lanza si `datos` no tiene ni la forma mínima de un dict con las
    colecciones esperadas (error de programación, no de contenido).

    `poi_padre_codigo` (M7.4B, opcional): cuando el editor ya sabía qué
    POI contenedor real usar (`ContextoEntidad.poi_padre_codigo`), acá
    se verifica en forma determinista que el package resultante
    efectivamente lo respetó -- nunca se confía solamente en que el
    LLM haya seguido la instrucción del prompt (ver
    `proveedor_anthropic_etapas.py`)."""
    if not isinstance(datos, dict):
        raise TypeError("validar_poi_package() requiere un dict (poi_package ya parseado).")

    problemas: list[ProblemaPaquete] = []
    problemas.extend(_validar_package_metadata(datos))
    problemas.extend(_validar_codigos_faltantes_y_duplicados(datos))
    problemas.extend(_validar_enums(datos))
    problemas.extend(_validar_referencias(datos))
    problemas.extend(_validar_afirmaciones_sin_evidencia(datos))
    problemas.extend(_validar_principal_unico(datos))
    problemas.extend(_validar_audios(datos))
    problemas.extend(_validar_relaciones_sin_autoreferencia(datos))
    problemas.extend(_validar_imagenes(datos))
    problemas.extend(_validar_identidad_poi_padre(datos, poi_padre_codigo))
    problemas.extend(_validar_geodata_poi(datos))
    return problemas


def _validar_package_metadata(datos: dict) -> list[ProblemaPaquete]:
    """`package` (`PackageMetadata`: `source_type`/`actor`/`generated_at`)
    es OBLIGATORIO en el contrato real -- faltaba en la salida del
    ensamblador hasta detectarse en M7.2B al conectar con la API real
    (ver `ensamblador.py`). Chequeo barato, evita gastar una llamada
    HTTP para descubrir un campo faltante que se puede ver localmente."""
    paquete = datos.get("package")
    if not isinstance(paquete, dict):
        return [ProblemaPaquete(NIVEL_ERROR, "package", None, "package", "falta el objeto 'package' (metadata del envío).")]
    problemas = []
    if paquete.get("source_type") not in contrato.TIPOS_SOURCE_VALIDOS:
        problemas.append(ProblemaPaquete(
            NIVEL_ERROR, "package", None, "source_type",
            f"valor {paquete.get('source_type')!r} no está entre los permitidos {contrato.TIPOS_SOURCE_VALIDOS}.",
        ))
    if not (paquete.get("actor") or "").strip():
        problemas.append(ProblemaPaquete(NIVEL_ERROR, "package", None, "actor", "'actor' no puede estar vacío."))
    return problemas


def _todos_los_objetos_entidad(datos: dict):
    """Itera (nombre_coleccion, objeto) para poi + las 8 colecciones
    entidad-backed -- el único espacio de nombres compartido."""
    poi = datos.get("poi")
    if isinstance(poi, dict):
        yield "poi", poi
    for nombre in contrato.COLECCIONES_ENTIDAD:
        for objeto in datos.get(nombre) or []:
            if isinstance(objeto, dict):
                yield nombre, objeto


def _validar_codigos_faltantes_y_duplicados(datos: dict) -> list[ProblemaPaquete]:
    problemas: list[ProblemaPaquete] = []

    vistos_entidad: dict[str, str] = {}
    for nombre, objeto in _todos_los_objetos_entidad(datos):
        codigo = _codigo_de(objeto)
        if not codigo:
            problemas.append(ProblemaPaquete(NIVEL_ERROR, nombre, None, "codigo", "codigo faltante o vacío."))
            continue
        if codigo in vistos_entidad:
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, nombre, codigo, "codigo",
                f"codigo duplicado (ya declarado en '{vistos_entidad[codigo]}'; "
                "las entidades estructurales/reutilizables comparten un único espacio de nombres).",
            ))
        else:
            vistos_entidad[codigo] = nombre

    for nombre in contrato.COLECCIONES_TABLA_PROPIA:
        vistos_tabla: set[str] = set()
        for objeto in datos.get(nombre) or []:
            if not isinstance(objeto, dict):
                continue
            codigo = _codigo_de(objeto)
            if not codigo:
                problemas.append(ProblemaPaquete(NIVEL_ERROR, nombre, None, "codigo", "codigo faltante o vacío."))
                continue
            if codigo in vistos_tabla:
                problemas.append(ProblemaPaquete(
                    NIVEL_ERROR, nombre, codigo, "codigo", f"codigo duplicado dentro de '{nombre}'.",
                ))
            else:
                vistos_tabla.add(codigo)

    return problemas


_ENUMS_FIJOS = {
    "afirmaciones": (("tipo", contrato.TIPOS_AFIRMACION_VALIDOS), ("certeza", contrato.CERTEZAS_VALIDAS)),
    "evidencias": (("tipo", contrato.TIPOS_EVIDENCIA_VALIDOS),),
    "fuentes": (("calidad", contrato.CALIDADES_FUENTE_VALIDAS),),
    "discrepancias": (("estado", contrato.ESTADOS_DISCREPANCIA_VALIDOS),),
    "contenidos": (("tipo", contrato.TIPOS_CONTENIDO_VALIDOS),),
    "audios": (
        ("tipo_audio", contrato.TIPOS_AUDIO_VALIDOS),
        ("idioma", contrato.IDIOMAS_AUDIO_VALIDOS),
        ("origen", contrato.ORIGENES_AUDIO_VALIDOS),
        ("mime", contrato.MIMES_AUDIO_VALIDOS),
    ),
    "juegos_observacion": (("tipo", contrato.TIPOS_JUEGO_VALIDOS),),
    "zonas_imagen": (("forma", contrato.FORMAS_ZONA_VALIDAS),),
}

_CATALOGOS_POR_COLECCION = {
    "poi": ("tipo", "tipos_poi"),
    "obras": ("tipo", "tipos_obra"),
    "elementos": ("tipo", "tipos_elemento"),
    "subelementos": ("tipo", "tipos_subelemento"),
    "relaciones": ("tipo", "tipos_relacion"),
    "fuentes": ("tipo_fuente", "tipos_fuente"),
}


def _validar_enums(datos: dict) -> list[ProblemaPaquete]:
    problemas: list[ProblemaPaquete] = []

    for coleccion, reglas in _ENUMS_FIJOS.items():
        for objeto in datos.get(coleccion) or []:
            if not isinstance(objeto, dict):
                continue
            codigo = _codigo_de(objeto)
            for campo, valores_validos in reglas:
                valor = objeto.get(campo)
                if valor not in valores_validos:
                    problemas.append(ProblemaPaquete(
                        NIVEL_ERROR, coleccion, codigo, campo,
                        f"valor {valor!r} no está entre los permitidos {valores_validos}.",
                    ))

        for objeto in datos.get("afirmaciones") or []:
            if not isinstance(objeto, dict):
                continue
            for vinculo in objeto.get("evidencias") or []:
                if isinstance(vinculo, dict) and vinculo.get("stance") not in contrato.POSTURAS_VALIDAS:
                    problemas.append(ProblemaPaquete(
                        NIVEL_ERROR, "afirmaciones", _codigo_de(objeto), "evidencias[].stance",
                        f"valor {vinculo.get('stance')!r} no está entre los permitidos {contrato.POSTURAS_VALIDAS}.",
                    ))

    for coleccion, (campo, catalogo) in _CATALOGOS_POR_COLECCION.items():
        conocidos = contrato.CATALOGOS_CONOCIDOS.get(catalogo, ())
        objetos = [datos.get("poi")] if coleccion == "poi" else (datos.get(coleccion) or [])
        for objeto in objetos:
            if not isinstance(objeto, dict):
                continue
            valor = objeto.get(campo)
            if valor and conocidos and valor not in conocidos:
                problemas.append(ProblemaPaquete(
                    NIVEL_ADVERTENCIA, coleccion, _codigo_de(objeto), campo,
                    f"código de catálogo {valor!r} no está en la foto conocida de '{catalogo}' "
                    f"({conocidos}); puede ser válido igual (catálogo real, se confirma en M7.2B) "
                    "o puede ser un código nuevo que UBIGUIA todavía no sembró.",
                ))

    return problemas


def _validar_referencias(datos: dict) -> list[ProblemaPaquete]:
    codigos_entidad = {_codigo_de(objeto) for _, objeto in _todos_los_objetos_entidad(datos) if _codigo_de(objeto)}
    codigos_por_tabla = {
        nombre: {_codigo_de(o) for o in (datos.get(nombre) or []) if isinstance(o, dict) and _codigo_de(o)}
        for nombre in contrato.COLECCIONES_TABLA_PROPIA
    }

    problemas: list[ProblemaPaquete] = []

    def _check(valor, coleccion, codigo_propio, campo, namespace):
        if not valor:
            return
        if valor not in namespace:
            problemas.append(ProblemaPaquete(
                NIVEL_ADVERTENCIA, coleccion, codigo_propio, campo,
                f"referencia '{valor}' no resuelve dentro de este package -- no verificable localmente "
                "(puede ser reutilización real de UBIGUIA; se confirma en M7.2B).",
            ))

    for objeto in datos.get("obras") or []:
        _check(objeto.get("poi_ref"), "obras", _codigo_de(objeto), "poi_ref", codigos_entidad)
    for objeto in datos.get("elementos") or []:
        _check(objeto.get("obra_ref"), "elementos", _codigo_de(objeto), "obra_ref", codigos_entidad)
    for objeto in datos.get("subelementos") or []:
        _check(objeto.get("elemento_ref"), "subelementos", _codigo_de(objeto), "elemento_ref", codigos_entidad)
    for objeto in datos.get("relaciones") or []:
        codigo = _codigo_de(objeto)
        _check(objeto.get("origen_ref"), "relaciones", codigo, "origen_ref", codigos_entidad)
        _check(objeto.get("destino_ref"), "relaciones", codigo, "destino_ref", codigos_entidad)
    for objeto in datos.get("evidencias") or []:
        _check(objeto.get("fuente_ref"), "evidencias", _codigo_de(objeto), "fuente_ref", codigos_por_tabla["fuentes"])
    for objeto in datos.get("afirmaciones") or []:
        codigo = _codigo_de(objeto)
        _check(objeto.get("entidad_ref"), "afirmaciones", codigo, "entidad_ref", codigos_entidad)
        for vinculo in objeto.get("evidencias") or []:
            if isinstance(vinculo, dict):
                _check(vinculo.get("evidencia_ref"), "afirmaciones", codigo, "evidencias[].evidencia_ref",
                       codigos_por_tabla["evidencias"])
    for objeto in datos.get("discrepancias") or []:
        codigo = _codigo_de(objeto)
        for ref in objeto.get("afirmaciones_ref") or []:
            _check(ref, "discrepancias", codigo, "afirmaciones_ref[]", codigos_por_tabla["afirmaciones"])
    for objeto in datos.get("contenidos") or []:
        codigo = _codigo_de(objeto)
        _check(objeto.get("entidad_ref"), "contenidos", codigo, "entidad_ref", codigos_entidad)
        for ref in objeto.get("afirmaciones_ref") or []:
            _check(ref, "contenidos", codigo, "afirmaciones_ref[]", codigos_por_tabla["afirmaciones"])
    for objeto in datos.get("imagenes") or []:
        codigo = _codigo_de(objeto)
        _check(objeto.get("entidad_ref"), "imagenes", codigo, "entidad_ref", codigos_entidad)
        _check(objeto.get("fuente_ref"), "imagenes", codigo, "fuente_ref", codigos_por_tabla["fuentes"])
    for objeto in datos.get("zonas_imagen") or []:
        codigo = _codigo_de(objeto)
        _check(objeto.get("imagen_ref"), "zonas_imagen", codigo, "imagen_ref", codigos_por_tabla["imagenes"])
        _check(objeto.get("entidad_ref"), "zonas_imagen", codigo, "entidad_ref", codigos_entidad)
    for objeto in datos.get("juegos_observacion") or []:
        codigo = _codigo_de(objeto)
        _check(objeto.get("entidad_ref"), "juegos_observacion", codigo, "entidad_ref", codigos_entidad)
        for ref in objeto.get("zonas_imagen_ref") or []:
            _check(ref, "juegos_observacion", codigo, "zonas_imagen_ref[]", codigos_por_tabla["zonas_imagen"])

    return problemas


def _validar_afirmaciones_sin_evidencia(datos: dict) -> list[ProblemaPaquete]:
    """Una HIPOTESIS BAJA sigue requiriendo evidencia que documente de
    dónde surge la hipótesis (M7.2A sección 9) -- toda afirmación, sin
    excepción de tipo o certeza, necesita al menos un vínculo declarado
    en `evidencias[]`. No confunde "hay evidencia de que una fuente
    afirma X" con "X está demostrado": solo exige que el vínculo
    exista, nunca evalúa si la evidencia es suficiente."""
    problemas = []
    for objeto in datos.get("afirmaciones") or []:
        if not isinstance(objeto, dict):
            continue
        if not objeto.get("evidencias"):
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "afirmaciones", _codigo_de(objeto), "evidencias",
                "afirmación sin ninguna evidencia asociada (CLAIM_WITHOUT_EVIDENCE local).",
            ))
    return problemas


def _validar_principal_unico(datos: dict) -> list[ProblemaPaquete]:
    problemas = []
    vistos: dict[str, str] = {}
    for objeto in datos.get("contenidos") or []:
        if not isinstance(objeto, dict) or objeto.get("tipo") != "PRINCIPAL":
            continue
        entidad_ref = objeto.get("entidad_ref") or ""
        codigo = _codigo_de(objeto)
        if entidad_ref in vistos:
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "contenidos", codigo, "tipo",
                f"más de un CONTENIDO tipo PRINCIPAL para entidad_ref '{entidad_ref}' "
                f"dentro de este package (también en '{vistos[entidad_ref]}').",
            ))
        else:
            vistos[entidad_ref] = codigo
    return problemas


def _archivo_servible(archivo) -> bool:
    """`archivo` no es el binario ni una ruta local del Editor: debe ser
    una URL `http(s)://...` o una ruta que UBIGUIA ya sirve bajo
    `/uploads/...` (ver `PoiPackageAudio` real)."""
    if not isinstance(archivo, str):
        return False
    valor = archivo.strip()
    if not valor:
        return False
    if valor.startswith(("http://", "https://")):
        return True
    return valor.startswith("/uploads/")


def _validar_audios(datos: dict) -> list[ProblemaPaquete]:
    """Reglas locales de la colección `audios` (OCT-3A en UBIGUIA).

    A diferencia de un `*_ref` de conocimiento (que puede ser
    reutilización real contra UBIGUIA), `contenido_ref` se asocia
    localmente después de ETAPA 2: si no existe entre los contenidos de
    este package, es un error concreto, no una ambigüedad.

    También replica los CHECK/validaciones del backend que se pueden
    confirmar sin red: enums, `GENERAL` con `orden=0`, un solo
    `GENERAL` por contenido+idioma y `orden` no repetido por
    contenido+idioma."""
    problemas: list[ProblemaPaquete] = []
    codigos_contenido = {
        _codigo_de(objeto) for objeto in (datos.get("contenidos") or [])
        if isinstance(objeto, dict) and _codigo_de(objeto)
    }

    generales: dict[tuple[str, str], str] = {}
    ordenes: dict[tuple[str, str, int], str] = {}

    for objeto in datos.get("audios") or []:
        if not isinstance(objeto, dict):
            continue
        codigo = _codigo_de(objeto)
        contenido_ref = objeto.get("contenido_ref")
        idioma = objeto.get("idioma")

        if not isinstance(contenido_ref, str) or not contenido_ref.strip():
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "audios", codigo, "contenido_ref",
                "'contenido_ref' es obligatorio y debe apuntar a un CONTENIDO del package.",
            ))
        elif contenido_ref not in codigos_contenido:
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "audios", codigo, "contenido_ref",
                f"referencia '{contenido_ref}' no existe entre los contenidos de este package "
                "(el audio se asocia localmente después de ETAPA 2).",
            ))

        if not _archivo_servible(objeto.get("archivo")):
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "audios", codigo, "archivo",
                "'archivo' debe ser una URL http(s)://... o una ruta servida por UBIGUIA "
                "(/uploads/...); no una ruta local del Editor ni un valor vacío.",
            ))

        duracion = objeto.get("duracion_seg")
        if isinstance(duracion, bool) or not isinstance(duracion, (int, float)) or duracion <= 0:
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "audios", codigo, "duracion_seg",
                "'duracion_seg' debe ser un número mayor que cero.",
            ))

        orden = objeto.get("orden")
        if isinstance(orden, bool) or not isinstance(orden, int) or orden < 0:
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "audios", codigo, "orden",
                "'orden' debe ser un entero mayor o igual a cero.",
            ))
            continue

        if objeto.get("tipo_audio") == "GENERAL" and orden != 0:
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "audios", codigo, "orden",
                "un audio GENERAL debe tener orden=0 (CHECK real de UBIGUIA).",
            ))

        clave_general = (contenido_ref if isinstance(contenido_ref, str) else "", idioma if isinstance(idioma, str) else "")
        if objeto.get("tipo_audio") == "GENERAL":
            if clave_general in generales:
                problemas.append(ProblemaPaquete(
                    NIVEL_ERROR, "audios", codigo, "tipo_audio",
                    f"ya hay un audio GENERAL para contenido_ref '{clave_general[0]}' e idioma "
                    f"'{clave_general[1]}' ('{generales[clave_general]}').",
                ))
            else:
                generales[clave_general] = codigo

        clave_orden = (clave_general[0], clave_general[1], orden)
        if clave_orden in ordenes:
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "audios", codigo, "orden",
                f"'orden' {orden} repetido para contenido_ref '{clave_general[0]}' e idioma "
                f"'{clave_general[1]}' (también en '{ordenes[clave_orden]}').",
            ))
        else:
            ordenes[clave_orden] = codigo

    return problemas


def _validar_relaciones_sin_autoreferencia(datos: dict) -> list[ProblemaPaquete]:
    problemas = []
    for objeto in datos.get("relaciones") or []:
        if not isinstance(objeto, dict):
            continue
        if objeto.get("origen_ref") and objeto.get("origen_ref") == objeto.get("destino_ref"):
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "relaciones", _codigo_de(objeto), "origen_ref",
                "origen_ref y destino_ref no pueden ser el mismo codigo (autoreferencia).",
            ))
    return problemas


def _validar_identidad_poi_padre(datos: dict, poi_padre_codigo: str | None) -> list[ProblemaPaquete]:
    """M7.4B: si el editor ya conocía el codigo real del POI contenedor
    (`poi_padre_codigo`), el `poi.codigo` del package DEBE coincidir
    exactamente. Bloqueante (NIVEL_ERROR), nunca advertencia -- a
    diferencia de una referencia `*_ref` no resoluble (que puede ser
    reutilización legítima todavía no confirmada contra UBIGUIA), acá
    ya sabíamos con certeza cuál era el codigo correcto antes de
    investigar, así que un valor distinto es un defecto real del
    resultado (el Research Agent no siguió la instrucción explícita
    del prompt), nunca una reutilización ambigua. No corrige nada en
    silencio -- caso real que motivó esto: M7.4 (Bartolomé Mitre)."""
    if not poi_padre_codigo:
        return []
    poi = datos.get("poi")
    codigo_real = _codigo_de(poi) if isinstance(poi, dict) else ""
    if codigo_real == poi_padre_codigo:
        return []
    return [ProblemaPaquete(
        NIVEL_ERROR, "poi", codigo_real or None, "codigo",
        f"poi.codigo {codigo_real!r} no coincide con el poi_padre_codigo ya conocido "
        f"{poi_padre_codigo!r} -- el POI contenedor ya existe en UBIGUIA y debe reutilizarse "
        "tal cual, nunca reemplazarse por uno nuevo (POI_PARENT_IDENTITY_MISMATCH local).",
    )]


def _validar_imagenes(datos: dict) -> list[ProblemaPaquete]:
    problemas = []
    for objeto in datos.get("imagenes") or []:
        if not isinstance(objeto, dict):
            continue
        codigo = _codigo_de(objeto)
        asset = objeto.get("asset") or {}
        if isinstance(asset, dict) and asset.get("kind") == "LOCAL_UPLOAD":
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "imagenes", codigo, "asset.kind",
                "LOCAL_UPLOAD no está soportado todavía (UBIGUIA lo rechaza; no existe endpoint de subida).",
            ))
        elif isinstance(asset, dict) and not (asset.get("url") or "").strip():
            # `url` es NOT NULL en el modelo real cuando kind=REMOTE_URL
            # (ver AssetRef en poi_package.py de UBIGUIA) -- una imagen
            # incorporada al proyecto (Bloque B, "archivo_local" en el
            # manifiesto) pero sin URL remota real todavía NO es
            # publicable: esto es justamente lo que distingue "imagen
            # incorporada" de "imagen autorizada para publicación".
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "imagenes", codigo, "asset.url",
                "sin URL remota todavía -- la imagen está incorporada al proyecto pero no es "
                "publicable hasta que tenga un REMOTE_URL real (ej. ya subida a un hosting externo).",
            ))
        if not (objeto.get("derechos") or "").strip():
            problemas.append(ProblemaPaquete(
                NIVEL_ADVERTENCIA, "imagenes", codigo, "derechos",
                "sin derechos/licencia confirmados -- no debe marcarse como publicable (M7.2A sección 14).",
            ))
    return problemas


def _validar_geodata_poi(datos: dict) -> list[ProblemaPaquete]:
    """`poi.geodata`/`poi.destino_ref` (sección 1 del plan de cierre de
    producción, OCT-1A real en UBIGUIA): se fusionan localmente en
    `ensamblador.py` a partir de `poi.json`, nunca los produce el LLM,
    así que una violación acá es un defecto concreto de lo que el
    propio Editor escribió (mismo criterio que `_validar_audios`), no
    una ambigüedad de investigación. `codigo-0,0` real (`latitud=0,
    longitud=0`) es válido -- lo que se rechaza es un valor fuera de
    rango o un objeto con una sola coordenada."""
    poi = datos.get("poi")
    if not isinstance(poi, dict):
        return []
    geodata = poi.get("geodata")
    if geodata is None:
        return []
    problemas: list[ProblemaPaquete] = []
    codigo = _codigo_de(poi)
    if not isinstance(geodata, dict):
        return [ProblemaPaquete(
            NIVEL_ERROR, "poi", codigo, "geodata",
            "'geodata' debe ser un objeto con 'latitud'/'longitud', o estar ausente.",
        )]
    lat, lng = geodata.get("latitud"), geodata.get("longitud")
    if lat is None or lng is None:
        problemas.append(ProblemaPaquete(
            NIVEL_ERROR, "poi", codigo, "geodata",
            "'geodata' requiere 'latitud' Y 'longitud' juntas -- un objeto parcial no es válido "
            "(omitir 'geodata' por completo sí lo es).",
        ))
        return problemas
    for nombre, valor, limite in (("latitud", lat, 90), ("longitud", lng, 180)):
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "poi", codigo, f"geodata.{nombre}",
                f"'{nombre}' debe ser numérico.",
            ))
        elif not (-limite <= valor <= limite):
            problemas.append(ProblemaPaquete(
                NIVEL_ERROR, "poi", codigo, f"geodata.{nombre}",
                f"'{nombre}'={valor!r} fuera del rango real [-{limite}, {limite}].",
            ))
    return problemas
