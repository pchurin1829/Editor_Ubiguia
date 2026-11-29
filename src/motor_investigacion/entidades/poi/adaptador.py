"""Adaptador de la entidad POI para el Motor de Investigación de UBIGUIA.

Único adaptador concreto implementado en v1.0. Es el único componente del
Motor de Investigación que sabe dónde y cómo vive un POI en el filesystem
de TURISMO. Reutiliza constants.py y filesystem.py ya existentes en el
proyecto.
"""
import json
from datetime import datetime
from pathlib import Path

from constants import POI_JSON, POI_MASTER_FILE
from filesystem import ensure_dir

from motor_investigacion.entidad import ContextoEntidad, ResultadoInvestigacion
from motor_investigacion.estados import escribir_archivo_atomico

NOMBRE_CARPETA_RESEARCH = "_research"
ARCHIVO_BORRADOR_MASTER = "POI_MASTER_BORRADOR.md"
ARCHIVO_FUENTES = "fuentes.md"
ARCHIVO_OBSERVACIONES = "observaciones.md"
ARCHIVO_METRICAS = "metricas.json"
ESQUEMA_METRICAS = "1.0"
# M7.2A: artefacto estructurado canónico de la investigación, separado
# de research.json (que sigue siendo únicamente metadata de ejecución
# -- estado, proveedor, fuentes planas, contradicciones -- ver
# estados.py). POI_MASTER.md/POI_MASTER_BORRADOR.md siguen siendo la
# vista humana/legado durante la transición (no se eliminan).
ARCHIVO_POI_PACKAGE = "poi_package.json"
# M7.2A2: artefactos intermedios del pipeline de 3 etapas -- el máximo
# permitido por el incremento (sección 12: "como máximo
# research_knowledge.json, research_experience.json"). Persistir
# research_knowledge.json ANTES de intentar ETAPA 2 es lo que permite
# reintentar solo ETAPA 2 sin repetir ETAPA 1 (sección 13).
ARCHIVO_CONOCIMIENTO = "research_knowledge.json"
ARCHIVO_EXPERIENCIA = "research_experience.json"


def ruta_research(poi_dir: Path) -> Path:
    return poi_dir / NOMBRE_CARPETA_RESEARCH


def asegurar_carpeta_research(poi_dir: Path) -> Path:
    """Creación controlada de _research/: crea la carpeta si no existe,
    sin tocar nada más dentro del POI."""
    carpeta = ruta_research(poi_dir)
    ensure_dir(carpeta)
    return carpeta


def _leer_poi_json(poi_dir: Path) -> dict:
    ruta = poi_dir / POI_JSON
    if not ruta.exists():
        return {}
    # utf-8-sig: varios poi.json reales del proyecto fueron guardados con
    # BOM UTF-8 (por el editor usado); utf-8-sig lo descarta si está
    # presente y lee igual de bien archivos sin BOM.
    return json.loads(ruta.read_text(encoding="utf-8-sig"))


def construir_contexto(poi_dir: Path) -> ContextoEntidad:
    """Lee poi.json y POI_MASTER.md (sin modificarlos) para construir el
    contexto genérico que consume un proveedor de investigación."""
    datos_poi = _leer_poi_json(poi_dir)
    ruta_master = poi_dir / POI_MASTER_FILE
    ficha_actual = ruta_master.read_text(encoding="utf-8") if ruta_master.exists() else ""

    return ContextoEntidad(
        tipo_entidad="POI",
        id_entidad=datos_poi.get("poi_id", ""),
        nombre=datos_poi.get("poi_name", poi_dir.name),
        contexto_geografico={
            "ciudad": datos_poi.get("city", ""),
            "provincia": datos_poi.get("province", ""),
            "pais": datos_poi.get("country", ""),
            "categoria": datos_poi.get("category", ""),
        },
        ficha_actual=ficha_actual,
        # M7.4B: ausente en poi.json (carpetas creadas antes de este
        # incremento) o vacío -> None, mismo significado ("POI nuevo,
        # sin padre conocido").
        poi_padre_codigo=(datos_poi.get("poi_padre_codigo") or "").strip() or None,
    )


def leer_geodata_destino(poi_dir: Path) -> dict:
    """Lee `lat`/`lng`/`destino_ref` de `poi.json` (gestionados por la UI
    vía `poi_manager.set_poi_geodata()`/`set_poi_destino_ref()`), para que
    `ensamblador.py` los fusione dentro de `poi_package.poi` en ETAPA 3 --
    mismo criterio que `audios.py` con `_research/audios.json`: ninguno de
    los dos lo produce el LLM, se agregan localmente después.

    Devuelve `{"geodata": (lat, lng) | None, "destino_ref": str}`. `lat`/
    `lng` son `None` si falta alguno de los dos o no son numéricos (nunca
    se completa con `0.0`: ver `poi_manager.get_poi_geodata()` para el
    mismo criterio del lado de la UI)."""
    datos_poi = _leer_poi_json(poi_dir)
    lat, lng = datos_poi.get("lat", ""), datos_poi.get("lng", "")
    geodata = None
    if lat not in ("", None) and lng not in ("", None):
        try:
            geodata = (float(lat), float(lng))
        except (TypeError, ValueError):
            geodata = None
    return {
        "geodata": geodata,
        "destino_ref": (datos_poi.get("destino_ref") or "").strip(),
    }


def ruta_master(poi_dir: Path) -> Path:
    return poi_dir / POI_MASTER_FILE


def ruta_borrador_master(poi_dir: Path) -> Path:
    return ruta_research(poi_dir) / ARCHIVO_BORRADOR_MASTER


def ruta_fuentes(poi_dir: Path) -> Path:
    return ruta_research(poi_dir) / ARCHIVO_FUENTES


def ruta_observaciones(poi_dir: Path) -> Path:
    return ruta_research(poi_dir) / ARCHIVO_OBSERVACIONES


def ruta_metricas(poi_dir: Path) -> Path:
    return ruta_research(poi_dir) / ARCHIVO_METRICAS


def ruta_poi_package(poi_dir: Path) -> Path:
    return ruta_research(poi_dir) / ARCHIVO_POI_PACKAGE


def escribir_poi_package(poi_dir: Path, paquete_poi: dict) -> None:
    """Escribe `_research/poi_package.json` de forma atómica.
    `paquete_poi` ya es un dict con el shape de
    `motor_investigacion.poi_package.contrato.ESQUEMA_POI_PACKAGE` --
    este módulo no lo valida ni lo interpreta, solo lo persiste."""
    asegurar_carpeta_research(poi_dir)
    escribir_archivo_atomico(ruta_poi_package(poi_dir), json.dumps(paquete_poi, ensure_ascii=False, indent=2))


def leer_poi_package(poi_dir: Path) -> dict | None:
    """Devuelve el `poi_package.json` ya parseado, o None si la
    investigación de este POI todavía no produjo uno (por ejemplo, una
    investigación previa a M7.2A)."""
    ruta = ruta_poi_package(poi_dir)
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def ruta_conocimiento(poi_dir: Path) -> Path:
    return ruta_research(poi_dir) / ARCHIVO_CONOCIMIENTO


def escribir_conocimiento(poi_dir: Path, conocimiento: dict) -> None:
    """Persiste el resultado de ETAPA 1 (`research_knowledge.json`)
    ANTES de intentar ETAPA 2 -- es lo que permite reintentar ETAPA 2
    sola si falla, sin repetir ETAPA 1 (M7.2A2 sección 13)."""
    asegurar_carpeta_research(poi_dir)
    escribir_archivo_atomico(ruta_conocimiento(poi_dir), json.dumps(conocimiento, ensure_ascii=False, indent=2))


def leer_conocimiento(poi_dir: Path) -> dict | None:
    ruta = ruta_conocimiento(poi_dir)
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def ruta_experiencia(poi_dir: Path) -> Path:
    return ruta_research(poi_dir) / ARCHIVO_EXPERIENCIA


def escribir_experiencia(poi_dir: Path, experiencia: dict) -> None:
    asegurar_carpeta_research(poi_dir)
    escribir_archivo_atomico(ruta_experiencia(poi_dir), json.dumps(experiencia, ensure_ascii=False, indent=2))


def leer_experiencia(poi_dir: Path) -> dict | None:
    ruta = ruta_experiencia(poi_dir)
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def _leer_metricas_existentes(poi_dir: Path) -> dict:
    ruta = ruta_metricas(poi_dir)
    if not ruta.exists():
        return {"schema_version": ESQUEMA_METRICAS, "intentos": []}
    return json.loads(ruta.read_text(encoding="utf-8"))


def registrar_metricas(poi_dir: Path, metricas) -> None:
    """Agrega un intento más a metricas.json dentro de _research/, sin
    sobrescribir los intentos previos (conserva todos, exitosos o no).
    Escritura atómica (mismo escritor que el resto del Motor) y
    tolerante a que el archivo todavía no exista o a que _research/
    todavía no se haya creado."""
    asegurar_carpeta_research(poi_dir)
    datos = _leer_metricas_existentes(poi_dir)
    datos["intentos"].append(metricas.a_diccionario_json())
    escribir_archivo_atomico(ruta_metricas(poi_dir), json.dumps(datos, ensure_ascii=False, indent=2))


def _formatear_fuentes_md(resultado: ResultadoInvestigacion) -> str:
    if not resultado.fuentes:
        return "# Fuentes\n\n(Sin fuentes registradas.)\n"

    lineas = ["# Fuentes", ""]
    for fuente in resultado.fuentes:
        lineas.append(f"## {fuente.titulo}")
        lineas.append(f"- URL: {fuente.url}")
        lineas.append(f"- Sitio: {fuente.sitio}")
        lineas.append(f"- Consultado: {fuente.consultado_en}")
        lineas.append(f"- Confianza: {fuente.confianza}")
        if fuente.secciones_respaldadas:
            lineas.append(f"- Respalda: {', '.join(fuente.secciones_respaldadas)}")
        if fuente.notas:
            lineas.append(f"- Notas: {fuente.notas}")
        if fuente.contradicciones:
            lineas.append(f"- Contradicciones: {', '.join(fuente.contradicciones)}")
        lineas.append("")
    return "\n".join(lineas) + "\n"


def escribir_borrador(poi_dir: Path, resultado: ResultadoInvestigacion) -> None:
    """Escribe POI_MASTER_BORRADOR.md y fuentes.md de forma atómica.
    Nunca toca POI_MASTER.md."""
    asegurar_carpeta_research(poi_dir)
    escribir_archivo_atomico(ruta_borrador_master(poi_dir), resultado.borrador_master)
    escribir_archivo_atomico(ruta_fuentes(poi_dir), _formatear_fuentes_md(resultado))


def inicializar_observaciones(poi_dir: Path) -> None:
    """Crea observaciones.md vacío si todavía no existe, sin sobrescribir
    observaciones ya escritas por el editor."""
    ruta = ruta_observaciones(poi_dir)
    if not ruta.exists():
        escribir_archivo_atomico(ruta, "# Observaciones\n\n(Sin observaciones todavía.)\n")


def nombre_backup_master() -> str:
    marca_tiempo = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{POI_MASTER_FILE}.bak-{marca_tiempo}"


def promover_borrador_a_master(poi_dir: Path) -> str:
    """Respalda POI_MASTER.md (si existe) y lo reemplaza de forma
    atómica por el contenido de POI_MASTER_BORRADOR.md. Nunca dejar
    POI_MASTER.md vacío o a medio escribir: el respaldo se guarda antes
    de tocar el archivo original, y el reemplazo usa el mismo escritor
    atómico que el resto del Motor de Investigación.

    Devuelve el nombre del archivo de respaldo generado."""
    ruta_actual = ruta_master(poi_dir)
    contenido_borrador = ruta_borrador_master(poi_dir).read_text(encoding="utf-8")

    nombre_backup = nombre_backup_master()
    if ruta_actual.exists():
        ruta_backup = ruta_actual.parent / nombre_backup
        escribir_archivo_atomico(ruta_backup, ruta_actual.read_text(encoding="utf-8"))

    escribir_archivo_atomico(ruta_actual, contenido_borrador)
    return nombre_backup
