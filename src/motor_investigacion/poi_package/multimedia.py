"""Sincronización de multimedia (imágenes y audios) con el
`poi_package.json` ya ensamblado.

Los gestores de imágenes y audios del Editor escriben sus manifiestos
(`_research/imagenes.json`, `_research/audios.json`). Hasta ahora esos
cambios llegaban a `poi_package.json` solo al re-ejecutar la ETAPA 3,
que además reconstruye los contenidos desde `research_experience.json`
y descartaría las ediciones manuales (Bloque D).

`sincronizar_multimedia()` actualiza exclusivamente `imagenes[]` y
`audios[]` del package existente a partir de los manifiestos, sin tocar
ninguna otra colección. Un manifiesto inexistente deja intacta su
colección (no se borra nada que no provenga del manifiesto).

No valida ni bloquea: un audio o una imagen todavía no publicables se
guardan igual y la validación local los informa como pendientes.
"""
import os
from pathlib import Path

from motor_investigacion.entidades.poi import adaptador as adaptador_poi
from motor_investigacion.poi_package import audios as audios_package
from motor_investigacion.poi_package import imagenes as imagenes_package


class ErrorSincronizacionMultimedia(ValueError):
    """No hay `poi_package.json` que sincronizar."""


def sincronizar_multimedia(poi_dir: Path) -> dict:
    """Devuelve `{"imagenes": n, "audios": m}` con la cantidad resultante
    en el package (o `None` para la colección cuyo manifiesto no
    existe y quedó intacta)."""
    poi_dir = Path(poi_dir)
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        raise ErrorSincronizacionMultimedia(
            f"'{poi_dir.name}' no tiene poi_package.json todavía: no hay contenidos a los que asociar multimedia."
        )
    resultado = {"imagenes": None, "audios": None}

    if imagenes_package.ruta_manifiesto(poi_dir).exists():
        paquete["imagenes"] = imagenes_package.cargar_imagenes(poi_dir)
        resultado["imagenes"] = len(paquete["imagenes"])

    if audios_package.ruta_manifiesto(poi_dir).exists():
        paquete["audios"] = audios_package.cargar_audios(poi_dir, os.environ.get("UBIGUIA_AUDIO_URL_BASE") or None)
        resultado["audios"] = len(paquete["audios"])

    adaptador_poi.escribir_poi_package(poi_dir, paquete)
    return resultado
