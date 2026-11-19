"""Copia dev-only de los MP3 de un POI a <UPLOAD_DIR>/poi-audios.

Lee `_research/audios.json`, copia cada MP3 referenciado a la carpeta
de uploads del backend y reescribe `archivo` como
`/uploads/poi-audios/<codigo>.mp3`.

No publica ni ingesta nada. No sobrescribe un destino con contenido
distinto: aborta para que el operador decida.

Uso:
    python tools/copiar_audios_ubiguia.py "<poi_dir>" \
        --uploads-dir "C:\\proyectos\\UBIGUIA\\ubiguia_backend\\uploads" [--dry-run]
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from motor_investigacion.estados import escribir_archivo_atomico  # noqa: E402
from motor_investigacion.poi_package.audios import (  # noqa: E402
    ErrorManifiestoAudios,
    cargar_audios,
    ruta_manifiesto,
)

SUBDIR_UPLOADS = "poi-audios"
URL_PREFIX = f"/uploads/{SUBDIR_UPLOADS}"


class ErrorCopiaAudio(ValueError):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            h.update(bloque)
    return h.hexdigest()


def _nombre_destino(codigo: str) -> str:
    limpio = "".join(c for c in codigo if c.isalnum() or c in "._-")
    if not limpio:
        raise ErrorCopiaAudio(f"codigo de audio invalido para nombre de archivo: {codigo!r}")
    if not limpio.lower().endswith(".mp3"):
        limpio += ".mp3"
    return limpio


def _publicar_copia(origen: Path, destino: Path) -> None:
    # Publica el archivo completo en una operación y conserva destinos existentes.
    with tempfile.TemporaryDirectory(dir=destino.parent) as temporal:
        copia = Path(temporal) / destino.name
        shutil.copy2(origen, copia)
        try:
            os.link(copia, destino)
        except FileExistsError:
            if _sha256(destino) != _sha256(copia):
                raise ErrorCopiaAudio(f"{destino} ya existe con contenido distinto")


def copiar_audios(poi_dir: Path, uploads_dir: Path, dry_run: bool = False) -> int:
    manifiesto = ruta_manifiesto(poi_dir)
    if not manifiesto.is_file():
        raise ErrorCopiaAudio(f"no existe el manifiesto: {manifiesto}")
    datos = json.loads(manifiesto.read_text(encoding="utf-8-sig"))
    audios = cargar_audios(poi_dir)
    entradas = datos["audios"] if isinstance(datos, dict) else datos

    destino_dir = uploads_dir / SUBDIR_UPLOADS
    copias = {}
    cambios = 0
    for entrada, audio in zip(entradas, audios, strict=True):
        codigo = audio["codigo"]
        destino = destino_dir / _nombre_destino(codigo)
        url = f"{URL_PREFIX}/{destino.name}"
        if destino.name.casefold() in copias:
            raise ErrorCopiaAudio(f"varios audios apuntan a {url}")

        valor = entrada.get("archivo_local") or audio["archivo"]
        valor = str(valor).strip().replace("\\", "/")
        if valor == url:
            origen = destino
        elif not valor or valor.startswith(("/uploads/", "http://", "https://")):
            raise ErrorCopiaAudio(f"audio {codigo!r}: indica un MP3 en 'archivo_local'")
        else:
            origen = poi_dir / valor
        if origen.suffix.lower() != ".mp3" or not origen.is_file() or not origen.stat().st_size:
            raise ErrorCopiaAudio(f"audio {codigo!r}: falta un MP3 no vacío en {origen}")
        if destino.exists() and _sha256(destino) != _sha256(origen):
            raise ErrorCopiaAudio(f"{destino} ya existe con contenido distinto")

        copias[destino.name.casefold()] = (origen, destino)
        if entrada.get("archivo") != url:
            ruta_local = origen.relative_to(poi_dir) if origen.is_relative_to(poi_dir) else origen
            entrada["archivo_local"] = ruta_local.as_posix()
            entrada["archivo"] = url
            cambios += 1
        print(f"[audio] {codigo}: {origen} -> {url}")

    if not dry_run:
        for origen, destino in copias.values():
            if not destino.exists():
                destino_dir.mkdir(parents=True, exist_ok=True)
                _publicar_copia(origen, destino)
            elif _sha256(destino) != _sha256(origen):
                raise ErrorCopiaAudio(f"{destino} ya existe con contenido distinto")
        if cambios:
            escribir_archivo_atomico(
                manifiesto,
                json.dumps(datos, ensure_ascii=False, indent=2) + "\n",
            )

    print(f"[audio] {len(entradas)} entradas, {cambios} cambios en manifiesto"
          + (" (dry-run, no se escribio nada)" if dry_run else ""))
    return cambios


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Copia dev-only de MP3 de un POI a uploads/poi-audios."
    )
    parser.add_argument("poi_dir", type=Path)
    parser.add_argument("--uploads-dir", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    try:
        copiar_audios(args.poi_dir.resolve(), args.uploads_dir.resolve(), args.dry_run)
    except (ErrorCopiaAudio, ErrorManifiestoAudios, json.JSONDecodeError, OSError) as exc:
        print(f"[audio] ERROR: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
