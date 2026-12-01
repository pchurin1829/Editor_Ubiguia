"""Panel "Estado del POI" con información real del modelo POI v1.0
(VIS-02).

Distingue tres cosas que antes se mezclaban:
- lo que está en el POI_PACKAGE (contenidos, imágenes y audios
  ASOCIADOS, validación);
- archivos físicos presentes en la carpeta (no implican asociación);
- indicadores del flujo legado (texto.md por idioma, POI_MASTER), en
  una sección aparte y rotulada como tal.

El estado de la investigación lo agrega `ui_investigacion` al final.
"""
from pathlib import Path

from content_status import has_real_text
from motor_investigacion.entidades.poi import adaptador as adaptador_poi
from motor_investigacion.poi_package import ediciones_manuales, multimedia
from motor_investigacion.poi_package.validador import NIVEL_ERROR, validar_poi_package
from poi_manager import get_poi_destino_ref, get_poi_geodata

EXT_IMAGEN = {".jpg", ".jpeg", ".png", ".webp", ".jfif", ".jif", ".gif"}
IDIOMAS = ("es", "en", "pt")


def _marca(ok: bool) -> str:
    return "✓" if ok else "✗"


def _contar_archivos(carpeta: Path, extensiones: set[str], excluir: str = "_research") -> int:
    if not carpeta.is_dir():
        return 0
    return sum(
        1 for p in carpeta.rglob("*")
        if p.is_file() and p.suffix.lower() in extensiones and excluir not in p.parts
    )


def resumen_estado(poi_dir: Path) -> str:
    poi_dir = Path(poi_dir)
    lineas = [poi_dir.name, ""]

    geodata = get_poi_geodata(poi_dir)
    destino = get_poi_destino_ref(poi_dir)
    ubicacion = f"{geodata[0]:.6f}, {geodata[1]:.6f}" if geodata else "sin coordenadas"
    lineas += [
        "POI v1.0",
        f"{_marca(geodata is not None)} Ubicación: {ubicacion}",
        f"{_marca(bool(destino))} Destino: {destino or '(sin destino)'}",
    ]

    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        lineas += ["✗ POI_PACKAGE: todavía no generado", ""]
    else:
        if not multimedia.ubicacion_sincronizada(poi_dir, paquete):
            lineas.append("⚠ Ubicación/destino aún no reflejados en el POI_PACKAGE (se sincronizan al Validar o Exportar)")
        contenidos = paquete.get("contenidos") or []
        principales = sum(1 for c in contenidos if c.get("tipo") == "PRINCIPAL")
        por_idioma = {i: sum(1 for c in contenidos if ((c.get("texto") or {}).get(i) or "").strip()) for i in IDIOMAS}
        lineas.append(
            f"{_marca(bool(contenidos))} Contenidos: {len(contenidos)} "
            f"({principales} principal, {len(contenidos) - principales} saber más)"
        )
        lineas.append("   Textos: " + " · ".join(f"{i.upper()} {por_idioma[i]}/{len(contenidos)}" for i in IDIOMAS))

        imagenes = paquete.get("imagenes") or []
        sin_url = sum(1 for i in imagenes if not ((i.get("asset") or {}).get("url") or "").strip())
        lineas.append(
            f"{_marca(bool(imagenes) and not sin_url)} Imágenes asociadas: {len(imagenes)}"
            + (f" ({sin_url} sin URL remota)" if sin_url else "")
        )

        audios = paquete.get("audios") or []
        audios_idioma = " · ".join(f"{i.upper()} {sum(1 for a in audios if a.get('idioma') == i)}" for i in IDIOMAS)
        lineas.append(f"{_marca(bool(audios))} Audios asociados: {len(audios)} ({audios_idioma})")
        pendientes = [c for c in ediciones_manuales.audios_posiblemente_desactualizados(poi_dir)
                      if any(a.get("codigo") == c for a in audios)]
        if pendientes:
            lineas.append(f"⚠ Audios pendientes de revisión: {len(pendientes)}")

        problemas = validar_poi_package(paquete)
        errores = sum(1 for p in problemas if p.nivel == NIVEL_ERROR)
        advertencias = len(problemas) - errores
        lineas.append(
            f"{_marca(not errores)} Validación: {errores} error(es), {advertencias} advertencia(s)"
            + (" — no importable todavía" if errores else "")
        )
        lineas.append("")

    lineas += [
        "Archivos en la carpeta (no implica asociación)",
        f"   Imágenes: {_contar_archivos(poi_dir / 'imagenes', EXT_IMAGEN)} · "
        f"MP3: {_contar_archivos(poi_dir, {'.mp3'})}",
        "",
        "Flujo legado (archivos de texto)",
        f"   {_marca(has_real_text(poi_dir / 'POI_MASTER.md', 100))} POI_MASTER  "
        f"{_marca(has_real_text(poi_dir / 'ESPAÑOL' / 'texto.md', 100))} ES  "
        f"{_marca(has_real_text(poi_dir / 'INGLES' / 'texto.md', 100))} EN  "
        f"{_marca(has_real_text(poi_dir / 'PORTUGUES' / 'texto.md', 100))} PT",
    ]
    return "\n".join(lineas)
