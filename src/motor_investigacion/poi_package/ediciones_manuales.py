"""Edición manual de contenidos ya generados (Bloque D del cierre de
producción, sección 1.2/D1 del plan de cierre).

Hasta este bloque, la única forma de corregir un texto de
`poi_package.json` era volver a investigar con Anthropic (sin garantía
de reproducir el resto sin cambios, ver M7.4B) o editar el JSON a mano
fuera del Editor. Este módulo permite editar `titulo`/`texto` de un
`CONTENIDO` (`PRINCIPAL`/`SABER_MAS`) ya ensamblado, sin volver a
llamar a ningún proveedor de IA y sin tocar ninguna otra colección.

No cambia códigos ni referencias (`entidad_ref`/`afirmaciones_ref`
quedan intactos): es edición de texto puro. Si el contenido editado
tiene un audio asociado (`audios[].contenido_ref == codigo`), se
registra localmente (`_research/avisos_edicion.json`, fuera del
contrato POI v1.0 -- nunca se envía a UBIGUIA) que ese audio puede
haber quedado desactualizado; nunca se borra el MP3 ni se regenera
nada automáticamente (sección "Audios" del Bloque D).

D2 (sección D2 del plan de cierre) extiende el mismo criterio a
`obras`/`elementos`/`personas` -- ver `CAMPOS_EDITABLES_POR_COLECCION`,
`listar_entidades_editables()`/`aplicar_edicion_entidad()`: nunca
`codigo` ni ningún `*_ref`, solo un allowlist chico de campos de texto/
booleanos por colección."""
import copy
import json
from pathlib import Path

from motor_investigacion.entidades.poi import adaptador as adaptador_poi
from motor_investigacion.estados import escribir_archivo_atomico
from motor_investigacion.poi_package import contrato
from motor_investigacion.poi_package.validador import NIVEL_ERROR, validar_poi_package

ARCHIVO_AVISOS = "avisos_edicion.json"

# D2 (sección D2 del plan de cierre): campos de texto/booleanos
# editables por colección de entidad -- nunca `codigo` ni ningún
# `*_ref` (identidad y referencias quedan siempre intactas). Acotado a
# "obras", "elementos" y "personas" por ahora (priorizadas
# explícitamente para el futuro piloto Recoleta); otras colecciones de
# entidad (`subelementos`/`simbolos`/`relaciones`) quedan fuera de
# alcance de este bloque -- no hay ningún indicio de que se necesiten
# antes, y agregarlas es solo extender este mismo diccionario cuando
# haga falta, no un cambio de arquitectura.
CAMPOS_EDITABLES_POR_COLECCION = {
    "obras": ("nombre",),
    "elementos": ("nombre", "observable"),
    "subelementos": ("nombre",),
    "personas": ("nombre", "nombre_alternativo", "resumen_identificacion"),
    "simbolos": ("nombre", "descripcion_general"),
    "historias": ("titulo", "resumen"),
    "acontecimientos": ("titulo", "descripcion_breve"),
}
# Campo que identifica a la entidad para el operador (nunca puede quedar
# vacío). VIS-12: `tipo` de catálogo, fechas de acontecimientos y
# relaciones no se editan todavía (cambian clasificación/semántica).
CAMPO_NOMBRE = {"historias": "titulo", "acontecimientos": "titulo"}

# Creación manual controlada (VIS-12): solo colecciones cuyos campos
# obligatorios se pueden completar sin decisiones editoriales nuevas.
# `tipo` se elige del catálogo conocido de UBIGUIA (`contrato.
# CATALOGOS_CONOCIDOS`); la referencia al padre debe existir. Subelementos
# no se crean: `tipos_subelemento` no tiene valores conocidos.
CREACION_POR_COLECCION = {
    "obras": {"prefijo": "obra", "catalogo": "tipos_obra", "ref": ("poi_ref", "poi")},
    "elementos": {"prefijo": "elemento", "catalogo": "tipos_elemento", "ref": ("obra_ref", "obras")},
    "personas": {"prefijo": "persona", "catalogo": None, "ref": None},
    "simbolos": {"prefijo": "simbolo", "catalogo": None, "ref": None},
}
IDIOMAS_CONTENIDO = ("es", "en", "pt")


class ErrorEdicionManual(ValueError):
    """La edición solicitada no se puede aplicar (contenido
    inexistente, o la edición introduce un error estructural nuevo)
    -- nunca se escribe nada parcial."""


def _clave_problema(p) -> tuple:
    return (p.nivel, p.coleccion, p.codigo, p.campo, p.mensaje)


def _verificar_sin_errores_nuevos(paquete_antes: dict, paquete_despues: dict) -> list[str]:
    """Validación incremental de una edición manual local.

    Rechaza la edición solo si introduce ERRORES que el package no
    tenía antes (estructura/referencias). Los errores preexistentes y
    ajenos a la edición (p. ej. audio sin URL servible o imagen sin
    REMOTE_URL de un POI todavía no publicable) no bloquean el guardado
    local: se devuelven como pendientes para mostrarlos. La validación
    estricta de exportación/importación/publicación no pasa por acá y
    sigue exigiendo un package sin errores."""
    previos = {_clave_problema(p) for p in validar_poi_package(paquete_antes) if p.nivel == NIVEL_ERROR}
    errores = [p for p in validar_poi_package(paquete_despues) if p.nivel == NIVEL_ERROR]
    nuevos = [p for p in errores if _clave_problema(p) not in previos]
    if nuevos:
        detalle = "; ".join(str(p) for p in nuevos)
        raise ErrorEdicionManual(f"La edición introduce errores estructurales nuevos: {detalle}")
    return [str(p) for p in errores]


def _ruta_avisos(poi_dir: Path) -> Path:
    return adaptador_poi.ruta_research(poi_dir) / ARCHIVO_AVISOS


def _leer_avisos(poi_dir: Path) -> dict:
    ruta = _ruta_avisos(poi_dir)
    if not ruta.exists():
        return {"audios_posiblemente_desactualizados": []}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return {"audios_posiblemente_desactualizados": []}
    datos.setdefault("audios_posiblemente_desactualizados", [])
    return datos


def _escribir_avisos(poi_dir: Path, avisos: dict) -> None:
    escribir_archivo_atomico(_ruta_avisos(poi_dir), json.dumps(avisos, ensure_ascii=False, indent=2))


def audios_posiblemente_desactualizados(poi_dir: Path) -> list[str]:
    """Códigos de audio marcados como posiblemente desactualizados por
    una edición manual de texto posterior a su grabación."""
    return list(_leer_avisos(poi_dir).get("audios_posiblemente_desactualizados", []))


def marcar_audio_revisado(poi_dir: Path, codigo_audio: str) -> None:
    """El editor confirma que ya revisó/regrabó el audio -- quita el
    aviso. No valida que el audio todavía exista; solo limpia el
    aviso local."""
    avisos = _leer_avisos(poi_dir)
    pendientes = avisos.get("audios_posiblemente_desactualizados", [])
    avisos["audios_posiblemente_desactualizados"] = [c for c in pendientes if c != codigo_audio]
    _escribir_avisos(poi_dir, avisos)


def listar_contenidos_editables(poi_dir: Path) -> list[dict]:
    """Los `CONTENIDO` (`PRINCIPAL`/`SABER_MAS`) del `poi_package.json`
    ya ensamblado, con la info mínima que necesita la UI para listarlos.
    `[]` si todavía no hay `poi_package.json`."""
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if not paquete:
        return []
    avisos_audio = {
        a["contenido_ref"] for a in paquete.get("audios", [])
        if a.get("contenido_ref") in audios_posiblemente_desactualizados(poi_dir)
        or a.get("codigo") in audios_posiblemente_desactualizados(poi_dir)
    }
    pendientes = set(audios_posiblemente_desactualizados(poi_dir))
    resultado = []
    for contenido in paquete.get("contenidos", []):
        audios_contenido = [a for a in paquete.get("audios", []) if a.get("contenido_ref") == contenido["codigo"]]
        resultado.append({
            "codigo": contenido["codigo"],
            "tipo": contenido["tipo"],
            "entidad_ref": contenido["entidad_ref"],
            "titulo": (contenido.get("titulo") or {}).get("es", ""),
            "texto": (contenido.get("texto") or {}).get("es", ""),
            "titulos": dict(contenido.get("titulo") or {}),
            "textos": dict(contenido.get("texto") or {}),
            "orden": contenido.get("orden", 0),
            "audios": [a["codigo"] for a in audios_contenido],
            "audios_por_idioma": {
                i: [a["codigo"] for a in audios_contenido if a.get("idioma") == i] for i in IDIOMAS_CONTENIDO
            },
            "audios_pendientes_por_idioma": {
                i: [a["codigo"] for a in audios_contenido if a.get("idioma") == i and a["codigo"] in pendientes]
                for i in IDIOMAS_CONTENIDO
            },
            "tiene_aviso_audio": contenido["codigo"] in avisos_audio,
        })
    return resultado


def aplicar_edicion_contenido(
    poi_dir: Path, codigo_contenido: str, *, titulo: str | None = None, texto: str | None = None,
    idioma: str = "es",
) -> dict:
    """Edita `titulo.es`/`texto.es` del `CONTENIDO` `codigo_contenido`
    dentro de `poi_package.json`, sin tocar ninguna otra colección ni
    referencia. `titulo=None` deja el título como estaba (no lo
    borra); pasar `""` explícito sí lo vacía. `texto=None` deja el
    texto como estaba -- a diferencia del título, `texto` es
    obligatorio en el contrato real (`PoiPackageContenido.texto`), así
    que un `texto=""` explícito se rechaza acá antes de escribir nada.

    Devuelve `{"audios_afectados": [...], "errores_pendientes": [...]}`
    -- los `codigo` de audio que pasaron a estar "posiblemente
    desactualizados" por este cambio (solo si `texto` efectivamente
    cambió) y los errores preexistentes que el package conserva (ver
    `_verificar_sin_errores_nuevos`).

    `idioma` (VIS-05): solo se modifica esa clave de `titulo`/`texto`;
    los demás idiomas quedan intactos y nunca se traduce nada. En
    inglés/portugués un texto vacío elimina esa traducción (el español
    es obligatorio). Solo los audios de ESE idioma pasan a revisión."""
    if idioma not in IDIOMAS_CONTENIDO:
        raise ErrorEdicionManual(f"Idioma no soportado: {idioma!r}.")
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        raise ErrorEdicionManual(f"'{poi_dir}' no tiene poi_package.json todavía.")
    paquete_antes = copy.deepcopy(paquete)

    contenido = next((c for c in paquete.get("contenidos", []) if c["codigo"] == codigo_contenido), None)
    if contenido is None:
        raise ErrorEdicionManual(f"No existe ningún CONTENIDO con codigo={codigo_contenido!r} en este package.")

    texto_cambio = False
    if titulo is not None:
        titulos = dict(contenido.get("titulo") or {})
        if titulo.strip():
            titulos[idioma] = titulo
        else:
            titulos.pop(idioma, None)
        contenido["titulo"] = titulos or None
    if texto is not None:
        textos = dict(contenido.get("texto") or {})
        anterior = textos.get(idioma, "")
        if not texto.strip():
            if idioma == "es":
                raise ErrorEdicionManual("'texto' es obligatorio -- no puede quedar vacío.")
            textos.pop(idioma, None)
            texto_cambio = bool(anterior)
        else:
            textos[idioma] = texto
            texto_cambio = texto != anterior
        contenido["texto"] = textos

    errores_pendientes = _verificar_sin_errores_nuevos(paquete_antes, paquete)

    adaptador_poi.escribir_poi_package(poi_dir, paquete)

    audios_afectados = []
    if texto_cambio:
        audios_afectados = [
            a["codigo"] for a in paquete.get("audios", [])
            if a.get("contenido_ref") == codigo_contenido and a.get("idioma", "es") == idioma
        ]
        if audios_afectados:
            avisos = _leer_avisos(poi_dir)
            pendientes = set(avisos.get("audios_posiblemente_desactualizados", []))
            pendientes.update(audios_afectados)
            avisos["audios_posiblemente_desactualizados"] = sorted(pendientes)
            _escribir_avisos(poi_dir, avisos)

    return {"audios_afectados": audios_afectados, "errores_pendientes": errores_pendientes}


def listar_entidades_editables(poi_dir: Path, coleccion: str) -> list[dict]:
    """Las entidades de `coleccion` (`"obras"`/`"elementos"`/
    `"personas"`) del `poi_package.json` ya ensamblado, con solo
    `codigo` + los campos editables de `CAMPOS_EDITABLES_POR_COLECCION`.
    `[]` si no hay `poi_package.json` o `coleccion` no es editable."""
    if coleccion not in CAMPOS_EDITABLES_POR_COLECCION:
        return []
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if not paquete:
        return []
    campos = CAMPOS_EDITABLES_POR_COLECCION[coleccion]
    return [
        {"codigo": objeto["codigo"], **{campo: objeto.get(campo) for campo in campos}}
        for objeto in paquete.get(coleccion, [])
    ]


def aplicar_edicion_entidad(poi_dir: Path, coleccion: str, codigo: str, **campos) -> dict:
    """Edita uno o más campos de texto/booleanos de una entidad de
    `coleccion` (`"obras"`/`"elementos"`/`"personas"`) dentro de
    `poi_package.json`. Nunca `codigo` ni ningún `*_ref` -- solo los
    campos listados en `CAMPOS_EDITABLES_POR_COLECCION[coleccion]`.
    `nombre` (presente en las tres colecciones) nunca puede quedar
    vacío; el resto de los campos sí admiten cadena vacía (son
    opcionales en el contrato real).

    Devuelve `{"errores_pendientes": [...]}` (errores preexistentes que
    el package conserva; ver `_verificar_sin_errores_nuevos`)."""
    permitidos = CAMPOS_EDITABLES_POR_COLECCION.get(coleccion)
    if permitidos is None:
        raise ErrorEdicionManual(f"'{coleccion}' no es una colección editable en este bloque.")
    desconocidos = set(campos) - set(permitidos)
    if desconocidos:
        raise ErrorEdicionManual(f"Campos no editables para '{coleccion}': {sorted(desconocidos)}.")

    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        raise ErrorEdicionManual(f"'{poi_dir}' no tiene poi_package.json todavía.")

    objeto = next((o for o in paquete.get(coleccion, []) if o["codigo"] == codigo), None)
    if objeto is None:
        raise ErrorEdicionManual(f"No existe ningún elemento con codigo={codigo!r} en '{coleccion}'.")

    campo_nombre = CAMPO_NOMBRE.get(coleccion, "nombre")
    if campo_nombre in campos and not (campos[campo_nombre] or "").strip():
        raise ErrorEdicionManual(f"'{campo_nombre}' no puede quedar vacío.")

    paquete_antes = copy.deepcopy(paquete)
    objeto.update(campos)

    errores_pendientes = _verificar_sin_errores_nuevos(paquete_antes, paquete)

    adaptador_poi.escribir_poi_package(poi_dir, paquete)
    return {"errores_pendientes": errores_pendientes}


def _slug(texto: str) -> str:
    import unicodedata
    base = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)).lower()
    partes = "".join(c if c.isalnum() else "-" for c in base).split("-")
    return "-".join(p for p in partes if p)[:60] or "sin-nombre"


def _codigos_entidad(paquete: dict) -> set[str]:
    codigos = {paquete.get("poi", {}).get("codigo")}
    for coleccion in contrato.COLECCIONES_ENTIDAD:
        codigos |= {o.get("codigo") for o in paquete.get(coleccion) or [] if isinstance(o, dict)}
    return {c for c in codigos if c}


def opciones_creacion(poi_dir: Path, coleccion: str) -> dict | None:
    """Lo que necesita la UI para crear una entidad de `coleccion`:
    `{"tipos": [...], "referencias": [(codigo, nombre), ...], "campo_ref": str|None}`,
    o `None` si la colección no admite creación manual."""
    regla = CREACION_POR_COLECCION.get(coleccion)
    if regla is None:
        return None
    paquete = adaptador_poi.leer_poi_package(poi_dir) or {}
    tipos = list(contrato.CATALOGOS_CONOCIDOS.get(regla["catalogo"], ())) if regla["catalogo"] else []
    referencias, campo_ref = [], None
    if regla["ref"]:
        campo_ref, origen = regla["ref"]
        padres = [paquete.get("poi")] if origen == "poi" else (paquete.get(origen) or [])
        referencias = [(p["codigo"], p.get("nombre") or p["codigo"]) for p in padres if isinstance(p, dict) and p.get("codigo")]
    return {"tipos": tipos, "referencias": referencias, "campo_ref": campo_ref}


def crear_entidad(poi_dir: Path, coleccion: str, *, nombre: str, tipo: str | None = None,
                  ref: str | None = None, **extras) -> str:
    """Crea una entidad nueva (VIS-12) con código único derivado del
    nombre (nunca modifica códigos existentes). Exige `tipo` del
    catálogo conocido y una referencia al padre existente cuando la
    colección los requiere. Devuelve el código creado."""
    opciones = opciones_creacion(poi_dir, coleccion)
    if opciones is None:
        raise ErrorEdicionManual(f"No se pueden crear entidades de '{coleccion}' desde el Editor todavía.")
    if not (nombre or "").strip():
        raise ErrorEdicionManual("El nombre es obligatorio.")
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        raise ErrorEdicionManual(f"'{poi_dir}' no tiene poi_package.json todavía.")
    regla = CREACION_POR_COLECCION[coleccion]
    if regla["catalogo"] and tipo not in opciones["tipos"]:
        raise ErrorEdicionManual(f"Elegí un tipo del catálogo de UBIGUIA ({', '.join(opciones['tipos'])}).")
    if opciones["campo_ref"] and ref not in {c for c, _ in opciones["referencias"]}:
        raise ErrorEdicionManual("Elegí la entidad a la que pertenece (debe existir en este POI).")
    permitidos = set(CAMPOS_EDITABLES_POR_COLECCION.get(coleccion, ())) - {"nombre"}
    if set(extras) - permitidos:
        raise ErrorEdicionManual(f"Campos no admitidos al crear: {sorted(set(extras) - permitidos)}.")

    existentes = _codigos_entidad(paquete)
    base = f"{regla['prefijo']}-{_slug(nombre)}"
    codigo, n = base, 2
    while codigo in existentes:
        codigo, n = f"{base}-{n}", n + 1

    nuevo = {"codigo": codigo}
    if opciones["campo_ref"]:
        nuevo[opciones["campo_ref"]] = ref
    if regla["catalogo"]:
        nuevo["tipo"] = tipo
    nuevo["nombre"] = nombre.strip()
    defaults = {"elementos": {"observable": None}, "personas": {"nombre_alternativo": "", "resumen_identificacion": ""},
                "simbolos": {"descripcion_general": ""}}
    nuevo.update(defaults.get(coleccion, {}))
    nuevo.update(extras)

    paquete_antes = copy.deepcopy(paquete)
    paquete.setdefault(coleccion, []).append(nuevo)
    _verificar_sin_errores_nuevos(paquete_antes, paquete)
    adaptador_poi.escribir_poi_package(poi_dir, paquete)
    return codigo


def referencias_a(poi_dir: Path, codigo: str) -> list[str]:
    """Todo lo que referencia a la entidad `codigo` (cualquier campo
    `*_ref` del package, más los manifiestos de imágenes). Lista vacía =
    se puede eliminar sin romper referencias."""
    from motor_investigacion.poi_package import imagenes as imagenes_package

    paquete = adaptador_poi.leer_poi_package(poi_dir) or {}
    encontradas = []
    for coleccion, objetos in paquete.items():
        if not isinstance(objetos, list):
            continue
        for objeto in objetos:
            if not isinstance(objeto, dict) or objeto.get("codigo") == codigo:
                continue
            for clave, valor in objeto.items():
                if clave.endswith("_ref") and (valor == codigo or (isinstance(valor, list) and codigo in valor)):
                    encontradas.append(f"{coleccion}: {objeto.get('codigo') or '(sin código)'} ({clave})")
    # Imágenes del manifiesto todavía no sincronizadas al package.
    ya_vistas = {i.get("codigo") for i in paquete.get("imagenes") or [] if isinstance(i, dict)}
    for entrada in imagenes_package.leer_entradas_crudas(Path(poi_dir)):
        if entrada.get("entidad_ref") == codigo and (not entrada.get("codigo") or entrada["codigo"] not in ya_vistas):
            encontradas.append(f"imagenes.json: {entrada.get('codigo') or entrada.get('archivo_local')} (entidad_ref)")
    return encontradas


def eliminar_entidad(poi_dir: Path, coleccion: str, codigo: str) -> None:
    """Elimina una entidad creada o investigada SOLO si nada la
    referencia (nunca en cascada). No afecta a UBIGUIA si el POI ya fue
    importado: la importación es aditiva."""
    if coleccion not in CAMPOS_EDITABLES_POR_COLECCION:
        raise ErrorEdicionManual(f"'{coleccion}' no admite eliminación desde el Editor.")
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        raise ErrorEdicionManual(f"'{poi_dir}' no tiene poi_package.json todavía.")
    if not any(o.get("codigo") == codigo for o in paquete.get(coleccion, [])):
        raise ErrorEdicionManual(f"No existe '{codigo}' en '{coleccion}'.")
    dependientes = referencias_a(poi_dir, codigo)
    if dependientes:
        raise ErrorEdicionManual(
            "No se elimina: otras partes del POI la referencian (no hay eliminación en cascada):\n- "
            + "\n- ".join(dependientes)
        )
    paquete_antes = copy.deepcopy(paquete)
    paquete[coleccion] = [o for o in paquete[coleccion] if o.get("codigo") != codigo]
    _verificar_sin_errores_nuevos(paquete_antes, paquete)
    adaptador_poi.escribir_poi_package(poi_dir, paquete)
