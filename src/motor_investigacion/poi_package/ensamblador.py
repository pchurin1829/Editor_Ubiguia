"""ETAPA 3 del pipeline turístico (M7.2A2): ensamblado local.

Código puro y determinista -- NUNCA llama a ningún proveedor de IA.
Une el `conocimiento` de ETAPA 1 con la `experiencia` de ETAPA 2 en un
único `poi_package.json` (mismo contrato POI_PACKAGE v1.0 de siempre,
`contrato.py`), y deriva de ahí los artefactos legado que el resto del
Motor de Investigación todavía necesita (`POI_MASTER_BORRADOR.md`,
`fuentes.md`, y las claves `sources`/`contradictions_detected` de
`research.json`) -- ver M7.2A sección 16: "no implementar todavía
regeneración automática de POI_MASTER desde package salvo que resulte
trivial"; con las dos etapas ya separadas, derivarlo acá SÍ es trivial
y ya no amplía alcance (es la única fuente de la que puede salir).

`historias`, `acontecimientos` y `zonas_imagen` quedan siempre en
`[]`: ninguna de las dos etapas de este pipeline las produce (ver
`contrato_etapas.py` y M7.2A sección 13/14) -- arrays vacíos válidos,
no un recorte del contrato. `imagenes` quedaba igual hasta el Bloque B
del cierre de producción; ahora se puebla desde
`imagenes.cargar_imagenes()` (`_research/imagenes.json`, tampoco el
LLM, mismo criterio que `audios`) y solo queda en `[]` si ese
manifiesto no existe o está vacío.
"""
from datetime import datetime

from motor_investigacion.entidad import ContextoEntidad

from . import contrato_etapas


class ReferenciaEtapaInvalidaError(ValueError):
    """ETAPA 2 (o el propio `conocimiento` de ETAPA 1) referenció un
    `codigo` que no existe dentro de este mismo package -- a
    diferencia de `validador.py` (que trata una referencia no
    resoluble como advertencia, porque podría ser reutilización real
    contra UBIGUIA), acá SÍ es un error real: las únicas dos etapas
    que pueden haber generado ese código son las que estamos
    ensamblando ahora mismo, así que una referencia rota es un defecto
    concreto del resultado de esa etapa, no una reutilización legítima
    (M7.2A2 sección 10: "los códigos definidos durante ETAPA 1 deben
    reutilizarse sin modificación durante ETAPA 2")."""


def _codigos_entidad(conocimiento: dict) -> set[str]:
    codigos = {conocimiento["poi"]["codigo"]}
    for coleccion in ("obras", "elementos", "subelementos", "personas", "simbolos", "relaciones"):
        codigos.update(objeto["codigo"] for objeto in conocimiento.get(coleccion, []))
    return codigos


def _codigos_afirmaciones(conocimiento: dict) -> set[str]:
    return {af["codigo"] for af in conocimiento.get("afirmaciones", [])}


def _codigos_fuentes(conocimiento: dict) -> set[str]:
    return {f["codigo"] for f in conocimiento.get("fuentes", [])}


def _validar_referencias_cruzadas(
    conocimiento: dict,
    experiencia: dict,
    audios: list[dict] | None = None,
    imagenes: list[dict] | None = None,
) -> None:
    entidades = _codigos_entidad(conocimiento)
    afirmaciones = _codigos_afirmaciones(conocimiento)
    fuentes = _codigos_fuentes(conocimiento)
    contenidos = {contenido["codigo"] for contenido in experiencia.get("contenidos", [])}

    for audio in audios or []:
        if audio.get("contenido_ref") not in contenidos:
            raise ReferenciaEtapaInvalidaError(
                f"audios[codigo={audio.get('codigo')!r}].contenido_ref="
                f"{audio.get('contenido_ref')!r} no existe entre los contenidos de ETAPA 2."
            )

    for imagen in imagenes or []:
        if imagen.get("entidad_ref") not in entidades:
            raise ReferenciaEtapaInvalidaError(
                f"imagenes[codigo={imagen.get('codigo')!r}].entidad_ref="
                f"{imagen.get('entidad_ref')!r} no existe en el conocimiento de ETAPA 1."
            )
        fuente_ref = imagen.get("fuente_ref")
        if fuente_ref and fuente_ref not in fuentes:
            raise ReferenciaEtapaInvalidaError(
                f"imagenes[codigo={imagen.get('codigo')!r}].fuente_ref="
                f"{fuente_ref!r} no existe entre las fuentes de ETAPA 1."
            )

    for contenido in experiencia.get("contenidos", []):
        if contenido["entidad_ref"] not in entidades:
            raise ReferenciaEtapaInvalidaError(
                f"contenidos[codigo={contenido['codigo']!r}].entidad_ref="
                f"{contenido['entidad_ref']!r} no existe en el conocimiento de ETAPA 1."
            )
        for ref in contenido.get("afirmaciones_ref", []):
            if ref not in afirmaciones:
                raise ReferenciaEtapaInvalidaError(
                    f"contenidos[codigo={contenido['codigo']!r}].afirmaciones_ref contiene "
                    f"{ref!r}, que no existe entre las afirmaciones de ETAPA 1."
                )

    for juego in experiencia.get("juegos_observacion", []):
        if juego["entidad_ref"] not in entidades:
            raise ReferenciaEtapaInvalidaError(
                f"juegos_observacion[codigo={juego['codigo']!r}].entidad_ref="
                f"{juego['entidad_ref']!r} no existe en el conocimiento de ETAPA 1."
            )
        # zonas_imagen siempre queda [] en este pipeline (sección 13/14
        # de M7.2A): cualquier zona referenciada es, por definición,
        # una referencia rota.
        if juego.get("zonas_imagen_ref"):
            raise ReferenciaEtapaInvalidaError(
                f"juegos_observacion[codigo={juego['codigo']!r}].zonas_imagen_ref "
                f"referencia zonas ({juego['zonas_imagen_ref']!r}), pero este pipeline no genera "
                "zonas_imagen todavía."
            )


def _fusionar_geodata_destino(poi: dict, geodata_destino: dict | None) -> dict:
    """Fusiona `geodata`/`destino_ref` (leídos de `poi.json` por
    `adaptador.leer_geodata_destino()`) dentro del `poi` ya producido
    por ETAPA 1 -- nunca al revés: el LLM no sabe nada de estos campos
    (ver la nota en `contrato._POI`). Nunca pisa `codigo`/`tipo`/`nombre`.
    `None`/ausente no agrega la clave -- un `poi_package` sin `geodata`
    sigue siendo válido (igual que sin `audios`)."""
    poi = dict(poi)
    if not geodata_destino:
        return poi
    lat_lng = geodata_destino.get("geodata")
    if lat_lng is not None:
        poi["geodata"] = {"latitud": lat_lng[0], "longitud": lat_lng[1]}
    destino_ref = geodata_destino.get("destino_ref")
    if destino_ref:
        poi["destino_ref"] = destino_ref
    return poi


def ensamblar_poi_package(
    conocimiento: dict,
    experiencia: dict,
    audios: list[dict] | None = None,
    geodata_destino: dict | None = None,
    imagenes: list[dict] | None = None,
) -> dict:
    """ETAPA 3. Lanza `ReferenciaEtapaInvalidaError` si `experiencia`
    referencia algo que no existe en `conocimiento`, o si un audio/
    imagen referencia algo que no existe -- no ensambla un package
    con referencias rotas.

    `audios` es opcional: lo produce `audios.cargar_audios()` a partir
    de `_research/audios.json` (nunca el LLM). Si no hay audios, la
    clave se omite y UBIGUIA usa su default `[]`.

    `geodata_destino` es opcional: el shape que devuelve
    `adaptador.leer_geodata_destino()` (`{"geodata": (lat, lng) | None,
    "destino_ref": str}`), leído de `poi.json`. Se fusiona dentro de
    `poi` de forma puramente local -- el LLM tampoco produce esto
    (sección 1 del plan de cierre de producción).

    `imagenes` es opcional: lo produce `imagenes.cargar_imagenes()` a
    partir de `_research/imagenes.json` (tampoco el LLM, mismo
    criterio que `audios` -- Bloque B del cierre de producción). Si no
    hay imágenes, la clave queda en `[]` (histórico: siempre fue así
    en este pipeline, nunca None).

    Incluye el objeto `package` (metadata del envío -- `source_type`/
    `actor`/`generated_at`, campo `PackageMetadata` real y OBLIGATORIO
    de `POIPackage` en UBIGUIA): faltaba en M7.2A/M7.2A2, y recién se
    detectó en M7.2B al probar el envío real contra la API -- sin él,
    UBIGUIA rechaza el package entero con un error de validación antes
    de llegar siquiera al servicio de ingesta."""
    _validar_referencias_cruzadas(conocimiento, experiencia, audios, imagenes)

    paquete = {
        "schema_version": "1.0",
        "package": {
            "source_type": "RESEARCH_AGENT",
            "actor": "editor-ubiguia-pipeline-turistico",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
        },
        "poi": _fusionar_geodata_destino(conocimiento["poi"], geodata_destino),
        "obras": conocimiento.get("obras", []),
        "elementos": conocimiento.get("elementos", []),
        "subelementos": conocimiento.get("subelementos", []),
        "personas": conocimiento.get("personas", []),
        "historias": [],
        "acontecimientos": [],
        "simbolos": conocimiento.get("simbolos", []),
        "relaciones": conocimiento.get("relaciones", []),
        "fuentes": conocimiento.get("fuentes", []),
        "evidencias": conocimiento.get("evidencias", []),
        "afirmaciones": conocimiento.get("afirmaciones", []),
        "discrepancias": conocimiento.get("discrepancias", []),
        "contenidos": experiencia.get("contenidos", []),
        "imagenes": imagenes or [],
        "zonas_imagen": [],
        "juegos_observacion": experiencia.get("juegos_observacion", []),
    }
    if audios:
        paquete["audios"] = audios
    return paquete


# ---------------------------------------------------------------------------
# Derivadores deterministas de los artefactos legado (POI_MASTER_BORRADOR.md,
# fuentes.md, research.json) a partir del poi_package ya ensamblado.
# ---------------------------------------------------------------------------

def _certeza_a_peso(certeza: str) -> int:
    return {"ALTA": 3, "MEDIA": 2, "BAJA": 1, "NO_VERIFICADA": 0}.get(certeza, 0)


def derivar_nivel_confianza(paquete: dict) -> str:
    """Heurística local y determinista (no pedida a ningún proveedor):
    promedia el peso de `certeza` de las afirmaciones y lo traduce a
    ALTO/MEDIO/BAJO. Sin afirmaciones, BAJO (no hay nada que respalde
    la investigación todavía)."""
    afirmaciones = paquete.get("afirmaciones", [])
    if not afirmaciones:
        return "BAJO"
    promedio = sum(_certeza_a_peso(a["certeza"]) for a in afirmaciones) / len(afirmaciones)
    if promedio >= 2.3:
        return "ALTO"
    if promedio >= 1.2:
        return "MEDIO"
    return "BAJO"


def derivar_fuentes_legacy(paquete: dict) -> list[dict]:
    """Convierte `poi_package.fuentes` (contrato real) al shape plano
    de `research.json.sources` (ver `estados.py`/`entidad.FuenteInvestigacion`).
    Traducción lossy pero suficiente para el resumen ejecutivo de
    research.json -- el detalle completo sigue viviendo en poi_package.json."""
    resultado = []
    for indice, fuente in enumerate(paquete.get("fuentes", [])):
        resultado.append({
            "id": f"src-{indice + 1:02d}",
            "title": fuente.get("titulo", ""),
            "url": fuente.get("url", ""),
            "site": fuente.get("autor_institucion", ""),
            "consulted_at": fuente.get("fecha_consulta", ""),
            "supports_sections": [],
            "confidence": fuente.get("calidad", ""),
            "notes": fuente.get("notas", ""),
            "contradictions": [],
        })
    return resultado


def derivar_fuentes_md(paquete: dict) -> str:
    """Renderiza `fuentes.md` a partir de `poi_package.fuentes` --
    mismo rol que `_formatear_fuentes_md()` en `entidades/poi/adaptador.py`
    (usado por el flujo legado de una sola llamada), pero a partir del
    contrato real POI_PACKAGE en vez de `FuenteInvestigacion`."""
    fuentes = paquete.get("fuentes", [])
    if not fuentes:
        return "# Fuentes\n\n(Sin fuentes registradas.)\n"

    lineas = ["# Fuentes", ""]
    for fuente in fuentes:
        lineas.append(f"## {fuente.get('titulo', '')}")
        if fuente.get("autor_institucion"):
            lineas.append(f"- Autor/institución: {fuente['autor_institucion']}")
        if fuente.get("url"):
            lineas.append(f"- URL: {fuente['url']}")
        elif fuente.get("referencia"):
            lineas.append(f"- Referencia: {fuente['referencia']}")
        if fuente.get("fecha_consulta"):
            lineas.append(f"- Consultado: {fuente['fecha_consulta']}")
        lineas.append(f"- Calidad: {fuente.get('calidad', '')}")
        if fuente.get("notas"):
            lineas.append(f"- Notas: {fuente['notas']}")
        lineas.append("")
    return "\n".join(lineas) + "\n"


def derivar_contradicciones_legacy(paquete: dict) -> list[dict]:
    """Convierte `poi_package.discrepancias` al shape plano de
    `research.json.contradictions_detected`."""
    return [
        {
            "topic": discrepancia.get("tema", ""),
            "sources": list(discrepancia.get("afirmaciones_ref", [])),
            "detail": discrepancia.get("detalle", ""),
        }
        for discrepancia in paquete.get("discrepancias", [])
    ]


def _afirmaciones_de(paquete: dict, entidad_ref: str) -> list[dict]:
    return [a for a in paquete.get("afirmaciones", []) if a["entidad_ref"] == entidad_ref]


def derivar_borrador_markdown(paquete: dict, contexto: ContextoEntidad) -> str:
    """Renderiza un POI_MASTER_BORRADOR.md legible a partir del
    poi_package ya ensamblado -- reemplaza, para este pipeline, al
    borrador que antes redactaba Claude en la llamada monolítica
    (M7.2A). Determinista: mismo poi_package, mismo texto siempre."""
    poi = paquete["poi"]
    geo = contexto.contexto_geografico
    lineas = [f"# {poi['nombre']}", ""]

    lineas += ["## 1. Identificación", ""]
    lineas.append(f"- **Nombre:** {poi['nombre']}")
    lineas.append(f"- **Tipo:** {poi['tipo']}")
    if geo.get("ciudad"):
        lineas.append(f"- **Ciudad:** {geo['ciudad']}")
    if geo.get("provincia"):
        lineas.append(f"- **Provincia:** {geo['provincia']}")
    if geo.get("pais"):
        lineas.append(f"- **País:** {geo['pais']}")
    lineas.append("")

    principal = next((c for c in paquete.get("contenidos", []) if c["tipo"] == "PRINCIPAL"), None)
    lineas += ["## 2. Resumen para el turista", ""]
    lineas.append(principal["texto"]["es"] if principal else "(Sin contenido PRINCIPAL generado.)")
    lineas.append("")

    saber_mas = [c for c in paquete.get("contenidos", []) if c["tipo"] == "SABER_MAS"]
    if saber_mas:
        lineas += ["## 3. Para saber más", ""]
        for c in saber_mas:
            titulo = c.get("titulo") or {}
            lineas.append(f"### {titulo.get('es', '(sin título)')}")
            lineas.append(c["texto"]["es"])
            lineas.append("")

    if paquete.get("obras") or paquete.get("elementos") or paquete.get("subelementos"):
        lineas += ["## 4. Obras y elementos", ""]
        for obra in paquete.get("obras", []):
            lineas.append(f"- **{obra['nombre']}** ({obra['tipo']})")
        for elemento in paquete.get("elementos", []):
            lineas.append(f"  - {elemento['nombre']} ({elemento['tipo']})")
        for subelemento in paquete.get("subelementos", []):
            lineas.append(f"    - {subelemento['nombre']} ({subelemento['tipo']})")
        lineas.append("")

    juegos = paquete.get("juegos_observacion", [])
    if juegos:
        lineas += ["## 5. Juegos de observación", ""]
        for juego in juegos:
            lineas.append(f"- {juego['consigna']['es']}")
        lineas.append("")

    if paquete.get("personas"):
        lineas += ["## 6. Personas relacionadas", ""]
        for persona in paquete["personas"]:
            lineas.append(f"- **{persona['nombre']}**" + (f" — {persona['resumen_identificacion']}" if persona.get("resumen_identificacion") else ""))
        lineas.append("")

    if paquete.get("simbolos"):
        lineas += ["## 7. Símbolos", ""]
        for simbolo in paquete["simbolos"]:
            lineas.append(f"- **{simbolo['nombre']}**" + (f" — {simbolo['descripcion_general']}" if simbolo.get("descripcion_general") else ""))
        lineas.append("")

    if paquete.get("discrepancias"):
        lineas += ["## 8. Contradicciones detectadas", ""]
        for discrepancia in paquete["discrepancias"]:
            lineas.append(f"- **{discrepancia['tema']}**: {discrepancia['detalle']}")
        lineas.append("")

    lineas += ["## 9. Fuentes consultadas", ""]
    for indice, fuente in enumerate(paquete.get("fuentes", [])):
        referencia = fuente.get("url") or fuente.get("referencia") or ""
        lineas.append(f"{indice + 1}. **{fuente.get('autor_institucion', '')}** — {fuente.get('titulo', '')}. {referencia}")
    lineas.append("")

    lineas += ["## 10. Control de calidad", ""]
    lineas.append(f"- **Nivel de confianza general:** {derivar_nivel_confianza(paquete)}")
    lineas.append(f"- **Afirmaciones registradas:** {len(paquete.get('afirmaciones', []))}")
    lineas.append(f"- **Contradicciones pendientes:** {len(paquete.get('discrepancias', []))}")
    lineas.append(f"- **Generado:** {datetime.now().isoformat(timespec='seconds')} (pipeline turístico M7.2A2, ensamblado local)")
    lineas.append("")

    return "\n".join(lineas)
