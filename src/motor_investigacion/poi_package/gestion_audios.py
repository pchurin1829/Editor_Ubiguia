"""Gestión de audios POI v1.0 desde el Editor (Tarea 4 del plan de
cierre de producción).

Escribe/actualiza `_research/audios.json` con el mismo shape que ya
consume `audios.cargar_audios()` (sin cambiar ese módulo) y, a través de
`multimedia.sincronizar_multimedia()`, lo refleja en `poi_package.json`.

Cada entrada cruda del manifiesto:

    codigo, contenido_ref, idioma, tipo_audio, orden, duracion_seg,
    archivo_local  -> MP3 incorporado al proyecto (relativo al POI)
    archivo        -> ruta destinada a UBIGUIA: vacía (todavía no
                      publicable), URL http(s) o `/uploads/...`
    mime, origen

Reglas que se hacen cumplir al guardar (las del contrato/CHECK reales de
UBIGUIA, ver `validador._validar_audios`): `contenido_ref` existente,
enums válidos, un solo GENERAL por contenido+idioma con `orden=0`,
`orden` único por contenido+idioma, `codigo` único. Un audio todavía no
publicable (sin ruta UBIGUIA o sin duración) se guarda igual: la
validación local lo informa como pendiente. Nunca se inventa una URL:
la ruta estándar `/uploads/poi-audios/<codigo>.mp3` solo se asigna por
acción explícita del operador (es la ruta de instalación de la entrega,
ver `tools/exportar_entrega.py`).

GENERAL es la narración principal de un contenido, también cuando el
contenido es SABER_MAS: nunca se convierte automáticamente en
COMPLEMENTARIO.
"""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from motor_investigacion.poi_package import audios as audios_package
from motor_investigacion.poi_package import contrato

CARPETA_IDIOMA = {"es": "ESPAÑOL", "en": "INGLES", "pt": "PORTUGUES"}
NOMBRE_IDIOMA = {"es": "Español", "en": "Inglés", "pt": "Portugués"}
CARPETA_AUDIO = "audio"
PREFIJO_UBIGUIA = "/uploads/poi-audios/"
RUTAS_FFPROBE = (r"C:\ffmpeg\bin\ffprobe.exe",)


class ErrorGestionAudio(ValueError):
    """La operación dejaría el manifiesto con un error estructural."""


def leer_entradas(poi_dir: Path) -> list[dict]:
    ruta = audios_package.ruta_manifiesto(Path(poi_dir))
    if not ruta.exists():
        return []
    datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    crudos = datos.get("audios") if isinstance(datos, dict) else datos
    return [dict(c) for c in crudos] if isinstance(crudos, list) else []


def escribir_entradas(poi_dir: Path, entradas: list[dict]) -> None:
    ruta = audios_package.ruta_manifiesto(Path(poi_dir))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        json.dumps({"schema_version": "1.0", "audios": entradas}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def codigo_sugerido(contenido_ref: str, idioma: str, tipo_audio: str, orden: int, existentes: set[str]) -> str:
    base = f"audio-{contenido_ref.removeprefix('cont-')}-{idioma}"
    if tipo_audio != "GENERAL":
        base += f"-{int(orden):02d}"
    codigo, n = base, 2
    while codigo in existentes:
        codigo, n = f"{base}-{n}", n + 1
    return codigo


def ruta_ubiguia_estandar(codigo: str) -> str:
    return f"{PREFIJO_UBIGUIA}{codigo}.mp3"


def ruta_ubiguia_valida(valor: str) -> bool:
    valor = (valor or "").strip()
    return valor == "" or valor.startswith(("http://", "https://", "/uploads/"))


def _sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            h.update(bloque)
    return h.hexdigest()


def incorporar_mp3(poi_dir: Path, origen: Path, idioma: str, nombre: str) -> str:
    """Copia `origen` a `<POI>/<IDIOMA>/audio/<nombre>.mp3` (estructura
    oficial del POI). Nunca sobrescribe un archivo distinto (agrega
    sufijo) y reutiliza uno idéntico. Devuelve la ruta relativa al POI."""
    poi_dir, origen = Path(poi_dir), Path(origen)
    if origen.suffix.lower() != ".mp3":
        raise ErrorGestionAudio("Solo se admiten archivos MP3 (audio/mpeg, único MIME del contrato).")
    if not origen.is_file():
        raise ErrorGestionAudio(f"No existe el archivo '{origen}'.")
    carpeta = poi_dir / CARPETA_IDIOMA[idioma] / CARPETA_AUDIO
    try:
        origen.resolve().relative_to(carpeta.resolve())
        return origen.resolve().relative_to(poi_dir.resolve()).as_posix()  # ya está incorporado
    except ValueError:
        pass
    carpeta.mkdir(parents=True, exist_ok=True)
    limpio = "".join(c for c in nombre if c.isalnum() or c in "._-") or "audio"
    destino, n = carpeta / f"{limpio}.mp3", 2
    while destino.exists() and _sha256(destino) != _sha256(origen):
        destino, n = carpeta / f"{limpio}_{n}.mp3", n + 1
    if not destino.exists():
        shutil.copy2(origen, destino)
    return destino.relative_to(poi_dir).as_posix()


def _ffprobe() -> str | None:
    encontrado = shutil.which("ffprobe")
    if encontrado:
        return encontrado
    return next((r for r in RUTAS_FFPROBE if Path(r).is_file()), None)


def medir_duracion(ruta: Path) -> float | None:
    """Duración real en segundos con `ffprobe` (herramienta local), o
    `None` si no está disponible o el archivo no es un audio legible."""
    ffprobe = _ffprobe()
    if not ffprobe or not Path(ruta).is_file():
        return None
    try:
        salida = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(ruta)],
            capture_output=True, text=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        valor = float(salida.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return valor if valor > 0 else None


def duracion_entera(segundos: float | None) -> int | None:
    if segundos is None:
        return None
    return max(1, int(round(segundos)))


def verificar_entradas(entradas: list[dict], codigos_contenido: set[str]) -> list[str]:
    """Errores estructurales del manifiesto (lo que bloquea guardar).
    No incluye lo que solo impide publicar (ruta UBIGUIA vacía o
    duración faltante): eso se guarda y lo informa la validación."""
    errores = []
    codigos, generales, ordenes = set(), {}, {}
    for e in entradas:
        codigo = (e.get("codigo") or "").strip()
        ident = codigo or "(sin código)"
        if not codigo:
            errores.append("Hay un audio sin código.")
        elif codigo in codigos:
            errores.append(f"Código de audio repetido: '{codigo}'.")
        codigos.add(codigo)
        contenido = e.get("contenido_ref") or ""
        if contenido not in codigos_contenido:
            errores.append(f"{ident}: el contenido '{contenido}' no existe en este POI.")
        idioma, tipo = e.get("idioma"), e.get("tipo_audio")
        if idioma not in contrato.IDIOMAS_AUDIO_VALIDOS:
            errores.append(f"{ident}: idioma inválido {idioma!r}.")
        if tipo not in contrato.TIPOS_AUDIO_VALIDOS:
            errores.append(f"{ident}: tipo de audio inválido {tipo!r}.")
        if e.get("origen") not in contrato.ORIGENES_AUDIO_VALIDOS:
            errores.append(f"{ident}: origen inválido {e.get('origen')!r}.")
        orden = e.get("orden")
        if isinstance(orden, bool) or not isinstance(orden, int) or orden < 0:
            errores.append(f"{ident}: el orden debe ser un entero mayor o igual a 0.")
            continue
        if tipo == "GENERAL" and orden != 0:
            errores.append(f"{ident}: un audio GENERAL debe tener orden 0.")
        clave = (contenido, idioma)
        if tipo == "GENERAL":
            if clave in generales:
                errores.append(
                    f"{ident}: ya existe el audio GENERAL '{generales[clave]}' para ese contenido e idioma."
                )
            generales.setdefault(clave, ident)
        if (clave, orden) in ordenes:
            errores.append(f"{ident}: el orden {orden} ya lo usa '{ordenes[(clave, orden)]}' (mismo contenido e idioma).")
        ordenes.setdefault((clave, orden), ident)
        if not ruta_ubiguia_valida(e.get("archivo", "")):
            errores.append(
                f"{ident}: la ruta UBIGUIA debe quedar vacía, ser una URL http(s):// o una ruta /uploads/... "
                "(nunca una ruta local del Editor)."
            )
        duracion = e.get("duracion_seg")
        if duracion is not None and (isinstance(duracion, bool) or not isinstance(duracion, int) or duracion < 1):
            errores.append(f"{ident}: la duración debe ser un entero de segundos mayor que 0 (o quedar vacía).")
    return errores


def guardar_entradas(poi_dir: Path, entradas: list[dict], codigos_contenido: set[str]) -> None:
    """Valida y persiste el manifiesto completo. Lanza
    `ErrorGestionAudio` sin escribir nada si hay errores estructurales."""
    errores = verificar_entradas(entradas, codigos_contenido)
    if errores:
        raise ErrorGestionAudio("\n".join(errores))
    escribir_entradas(poi_dir, entradas)


def estado_publicacion(entrada: dict, poi_dir: Path) -> list[str]:
    """Lo que le falta a un audio para ser publicable (vacío = listo)."""
    faltan = []
    archivo = (entrada.get("archivo") or "").strip()
    if not archivo:
        faltan.append("ruta UBIGUIA")
    elif not ruta_ubiguia_valida(archivo):
        faltan.append("ruta UBIGUIA válida (hoy es una ruta local)")
    if not entrada.get("duracion_seg"):
        faltan.append("duración")
    local = entrada.get("archivo_local")
    if not local or not (Path(poi_dir) / local).is_file():
        faltan.append("MP3 local")
    return faltan
