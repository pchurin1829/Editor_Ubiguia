"""Asociación local de imágenes REMOTE_URL a entidades de un POI_PACKAGE
(Bloque B del cierre de producción, sección 1.4 del plan de cierre).

Las imágenes NO las produce el LLM ni ninguna etapa del pipeline: son
metadata que el editor agrega después de ETAPA 2, igual que los audios
(`audios.py`) -- pero más simples, porque UBIGUIA solo soporta
`asset.kind == "REMOTE_URL"` hoy (no existe endpoint de subida, ver
`validador._validar_imagenes`): no hay ningún archivo que copiar ni
convención de carpetas por idioma.

Fuente de verdad: `_research/imagenes.json`, con esta forma (la lista
también puede ser el archivo entero, sin el objeto envoltorio):

    {
      "schema_version": "1.0",
      "imagenes": [
        {
          "codigo": "img-bosque-lago",
          "entidad_ref": "poi-paseo-del-bosque-la-plata",
          "url": "https://upload.wikimedia.org/wikipedia/commons/1/1c/Lagodelbosque.jpg",
          "descripcion": "Orilla del lago del Paseo del Bosque",
          "alt": "Orilla del lago del Paseo del Bosque",
          "autor": "Lmalena",
          "derechos": "CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Original sin modificaciones.",
          "fuente_ref": "fuente-foto-recorrido-bosque",
          "orden": 1
        }
      ]
    }

No se inventan autores, fuentes ni licencias: si `derechos` queda
vacío, el validador local ya emite una advertencia editorial
(`validador._validar_imagenes`) -- este módulo nunca completa ese
campo por su cuenta. `url` debe ser `http(s)://...` (un `REMOTE_URL`
real, nunca una ruta local del Editor): a diferencia de los audios, no
hay `archivo_local` que resolver.
"""
import json
from pathlib import Path

ARCHIVO_IMAGENES = "imagenes.json"
NOMBRE_CARPETA_RESEARCH = "_research"


class ErrorManifiestoImagenes(ValueError):
    """El manifiesto `_research/imagenes.json` existe pero no tiene la
    forma mínima esperada (error de configuración local, no de
    contenido de la investigación)."""


def ruta_manifiesto(poi_dir: Path) -> Path:
    return poi_dir / NOMBRE_CARPETA_RESEARCH / ARCHIVO_IMAGENES


def _normalizar_entrada(crudo: dict, indice: int) -> dict:
    entidad_ref = str(crudo.get("entidad_ref") or "").strip()
    codigo = str(crudo.get("codigo") or "").strip()
    if not codigo:
        sufijo = entidad_ref or f"{indice + 1:02d}"
        codigo = f"img-{sufijo}-{indice + 1:02d}"

    url = str(crudo.get("url") or "").strip()

    entrada = {
        "codigo": codigo,
        "entidad_ref": entidad_ref,
        "asset": {"kind": "REMOTE_URL", "url": url},
        "descripcion": {"es": str(crudo.get("descripcion") or "")},
        "alt": {"es": str(crudo.get("alt") or "")},
        "autor": str(crudo.get("autor") or "").strip(),
        "derechos": str(crudo.get("derechos") or "").strip(),
        # Sin fuente = null: en el contrato real de UBIGUIA es
        # `Optional[str] = None` y solo se ignora si es None (un "" se
        # busca como código y la importación falla: UNKNOWN_REFERENCE).
        "fuente_ref": str(crudo.get("fuente_ref") or "").strip() or None,
        "orden": crudo.get("orden", indice + 1),
    }
    return entrada


def cargar_imagenes(poi_dir: Path) -> list[dict]:
    """Devuelve las imágenes del POI normalizadas al contrato, o `[]`
    si todavía no existe `_research/imagenes.json` (un package sin
    imágenes es válido). No verifica que `entidad_ref` exista -- eso lo
    hace el ensamblador contra el conocimiento/experiencia del POI."""
    ruta = ruta_manifiesto(poi_dir)
    if not ruta.exists():
        return []

    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ErrorManifiestoImagenes(f"'{ruta}' no es JSON válido: {exc}") from exc

    crudos = datos.get("imagenes") if isinstance(datos, dict) else datos
    if not isinstance(crudos, list):
        raise ErrorManifiestoImagenes(
            f"'{ruta}' debe ser una lista de imágenes o un objeto con la clave 'imagenes'."
        )

    resultado = []
    for indice, crudo in enumerate(crudos):
        if not isinstance(crudo, dict):
            raise ErrorManifiestoImagenes(f"'{ruta}': la imagen #{indice + 1} no es un objeto.")
        resultado.append(_normalizar_entrada(crudo, indice))
    return resultado


def leer_entradas_crudas(poi_dir: Path) -> list[dict]:
    """Devuelve las entradas tal cual están en el manifiesto (sin
    normalizar), para que la UI pueda editarlas conservando lo que el
    operador escribió. `[]` si no existe el manifiesto."""
    ruta = ruta_manifiesto(poi_dir)
    if not ruta.exists():
        return []
    datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    crudos = datos.get("imagenes") if isinstance(datos, dict) else datos
    return list(crudos) if isinstance(crudos, list) else []


def escribir_entradas(poi_dir: Path, entradas: list[dict]) -> None:
    """Persiste el manifiesto completo (mismo shape de envoltorio que
    `audios.json`: `{"schema_version": "1.0", "imagenes": [...]}`).
    No valida contenido -- eso es responsabilidad de `validador.py`
    sobre el `poi_package` ya ensamblado."""
    ruta = ruta_manifiesto(poi_dir)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        json.dumps({"schema_version": "1.0", "imagenes": entradas}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
