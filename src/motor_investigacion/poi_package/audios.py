"""Asociación local de audios MP3 a CONTENIDOS de un POI_PACKAGE.

Los audios NO los produce el LLM ni el pipeline de 3 etapas: son
archivos pregrabados que el editor agrega después de ETAPA 2. Este
módulo los descubre y los normaliza al shape de
`contrato.PoiPackageAudio` para que `ensamblador.py` los incluya en
`poi_package.json`.

Fuente de verdad: `_research/audios.json`, con esta forma (la lista
también puede ser el archivo entero, sin el objeto envoltorio):

    {
      "schema_version": "1.0",
      "audios": [
        {
          "codigo": "audio-cont-principal-bosque-es",
          "contenido_ref": "cont-principal-bosque",
          "idioma": "es",
          "tipo_audio": "GENERAL",
          "orden": 0,
          "archivo": "ESPAÑOL/cont-principal-bosque.mp3",
          "duracion_seg": 95,
          "mime": "audio/mpeg",
          "origen": "HUMANO"
        }
      ]
    }

`archivo` debe terminar siendo una URL `http(s)://...` o una ruta
servida por UBIGUIA (`/uploads/...`). Si el manifiesto trae una ruta
relativa, se puede completar con `url_base` (por ejemplo
`UBIGUIA_AUDIO_URL_BASE`); si no, el validador local la rechaza.

Convención de nombres: si una entrada no trae `archivo` (ni
`archivo_local`), se busca un `.mp3` cuyo nombre de archivo coincida
con `contenido_ref` dentro de la carpeta del idioma (`ESPAÑOL/`,
`INGLES/`, `PORTUGUES/`). La duración siempre debe venir del
manifiesto: no se inspecciona el binario MP3.
"""
import json
import unicodedata
from pathlib import Path

ARCHIVO_AUDIOS = "audios.json"
NOMBRE_CARPETA_RESEARCH = "_research"

CARPETAS_POR_IDIOMA = {
    "es": ("ESPAÑOL", "ESPANOL", "ES"),
    "en": ("INGLES", "INGLÉS", "EN"),
    "pt": ("PORTUGUES", "PORTUGUÉS", "PT"),
}

class ErrorManifiestoAudios(ValueError):
    """El manifiesto `_research/audios.json` existe pero no tiene la
    forma mínima esperada (error de configuración local, no de
    contenido de la investigación)."""


def ruta_manifiesto(poi_dir: Path) -> Path:
    return poi_dir / NOMBRE_CARPETA_RESEARCH / ARCHIVO_AUDIOS


def _normalizar(texto: str) -> str:
    sin_acentos = "".join(
        caracter for caracter in unicodedata.normalize("NFKD", texto)
        if not unicodedata.combining(caracter)
    )
    return sin_acentos.strip().upper()


def _carpetas_de_idioma(poi_dir: Path, idioma: str) -> list[Path]:
    nombres = CARPETAS_POR_IDIOMA.get(idioma, ())
    carpetas = []
    if not poi_dir.is_dir():
        return carpetas
    for hija in poi_dir.iterdir():
        if hija.is_dir() and _normalizar(hija.name) in nombres:
            carpetas.append(hija)
    return carpetas


def _buscar_mp3_por_convencion(poi_dir: Path, contenido_ref: str, idioma: str) -> str:
    if not contenido_ref:
        return ""
    buscado = contenido_ref.lower()
    for carpeta in _carpetas_de_idioma(poi_dir, idioma):
        for ruta in sorted(carpeta.rglob("*.mp3")):
            if ruta.stem.lower() == buscado:
                return ruta.relative_to(poi_dir).as_posix()
    return ""


def _resolver_archivo(valor: str | None, url_base: str | None) -> str:
    if not valor:
        return ""
    archivo = str(valor).strip().replace("\\", "/")
    if not archivo:
        return ""
    if archivo.startswith(("http://", "https://", "/")):
        return archivo
    if url_base:
        return f"{url_base.rstrip('/')}/{archivo.lstrip('/')}"
    return archivo


def _normalizar_entrada(crudo: dict, indice: int, poi_dir: Path, url_base: str | None) -> dict:
    contenido_ref = str(crudo.get("contenido_ref") or "").strip()
    idioma = str(crudo.get("idioma") or "es").strip()
    codigo = str(crudo.get("codigo") or "").strip()
    if not codigo:
        sufijo = contenido_ref or f"{indice + 1:02d}"
        codigo = f"audio-{sufijo}-{idioma}"

    archivo = crudo.get("archivo")
    if not archivo:
        archivo = crudo.get("archivo_local")
    if not archivo:
        archivo = _buscar_mp3_por_convencion(poi_dir, contenido_ref, idioma)

    duracion = crudo.get("duracion_seg")
    if isinstance(duracion, float) and duracion.is_integer():
        duracion = int(duracion)

    return {
        "codigo": codigo,
        "contenido_ref": contenido_ref,
        "idioma": idioma,
        "tipo_audio": str(crudo.get("tipo_audio") or "GENERAL").strip(),
        "orden": crudo.get("orden", 0),
        "archivo": _resolver_archivo(archivo, url_base),
        "duracion_seg": duracion,
        "mime": str(crudo.get("mime") or "audio/mpeg").strip(),
        "origen": str(crudo.get("origen") or "HUMANO").strip(),
    }


def cargar_audios(poi_dir: Path, url_base: str | None = None) -> list[dict]:
    """Devuelve los audios del POI normalizados al contrato, o `[]` si
    todavía no existe `_research/audios.json` (un package sin audios es
    válido). No verifica que los `contenido_ref` existan -- eso lo hace
    el ensamblador contra la experiencia de ETAPA 2."""
    ruta = ruta_manifiesto(poi_dir)
    if not ruta.exists():
        return []

    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ErrorManifiestoAudios(f"'{ruta}' no es JSON válido: {exc}") from exc

    crudos = datos.get("audios") if isinstance(datos, dict) else datos
    if not isinstance(crudos, list):
        raise ErrorManifiestoAudios(
            f"'{ruta}' debe ser una lista de audios o un objeto con la clave 'audios'."
        )

    resultado = []
    for indice, crudo in enumerate(crudos):
        if not isinstance(crudo, dict):
            raise ErrorManifiestoAudios(f"'{ruta}': el audio #{indice + 1} no es un objeto.")
        resultado.append(_normalizar_entrada(crudo, indice, poi_dir, url_base))
    return resultado
