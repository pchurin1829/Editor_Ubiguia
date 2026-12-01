"""Exportador de entrega POI v1.0 (Bloque C del cierre de producción,
sección 1.6/1.7 del plan de cierre).

Genera, a partir de un POI ya investigado por el Editor (con
`_research/poi_package.json` ya ensamblado), una carpeta de entrega
portable y reproducible -- equivalente a la armada a mano para Octavio
en `UBIGUIA/delivery/recorrido_02/`:

    <destino>/<poi_codigo>/
        poi_packages/<poi_codigo>.json
        audios/<codigo>.mp3            (solo los que tienen archivo local resuelto)
        imagenes/<codigo>.<ext>        (solo las que tienen archivo local resuelto)
        MANIFEST.json                  (version, poi, archivos, tamaños, SHA-256)
        README.md                      (instrucciones mínimas de instalación)
        ATRIBUCIONES.md                (autor/derechos/fuente de cada imagen)
    <destino>/<poi_codigo>.zip         (si no se pasa --sin-zip)

No incluye `recorrido.json` (un recorrido es una entidad distinta de un
POI individual) ni credenciales/`.env`/bases de datos. No crea ningún
protocolo de importación nuevo en UBIGUIA -- el `poi_package.json`
exportado es exactamente el mismo contrato que ya acepta
`POST /api/v1/internal/poi-packages`.

Uso:
    python tools/exportar_entrega.py "<poi_dir>" --destino "<carpeta_salida>"
    python tools/exportar_entrega.py "<poi_dir>" --destino "<carpeta_salida>" --sin-zip
    python tools/exportar_entrega.py "<poi_dir>" --destino "<carpeta_salida>" --forzar
"""
import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import audios as audios_package  # noqa: E402
from motor_investigacion.poi_package import imagenes as imagenes_package  # noqa: E402
from motor_investigacion.poi_package.validador import (  # noqa: E402
    NIVEL_ADVERTENCIA,
    tiene_errores,
    validar_poi_package,
)


class ErrorExportacion(ValueError):
    """Impedimento estructural bloqueante -- nunca se escribe nada
    parcial en el destino cuando se lanza esta excepción."""

    def __init__(self, mensaje: str, motivos: list[str] | None = None):
        super().__init__(mensaje)
        self.motivos = list(motivos or [])


# Los 20 campos superiores de POI_PACKAGE v1.0, en el orden del contrato
# (mismo orden que `delivery/recorrido_02/poi_packages/*.json`). Una
# colección ausente se exporta como `[]` (default real de UBIGUIA).
CAMPOS_POI_PACKAGE = (
    "schema_version", "package", "poi", "obras", "elementos", "subelementos",
    "personas", "historias", "acontecimientos", "simbolos", "relaciones",
    "fuentes", "evidencias", "afirmaciones", "discrepancias", "contenidos",
    "imagenes", "zonas_imagen", "juegos_observacion", "audios",
)

# Ruta de instalación de audios en UBIGUIA (Recorrido 02): el MP3 se
# copia a `<UPLOAD_DIR>/poi-audios/<codigo>.mp3` y el package lo
# referencia como `/uploads/poi-audios/<codigo>.mp3`.
PREFIJO_AUDIOS_UBIGUIA = "/uploads/poi-audios/"


@dataclass
class ResumenExportacion:
    poi_codigo: str
    carpeta_salida: Path
    archivos: dict  # ruta relativa -> {"size": int, "sha256": str}
    advertencias: list = field(default_factory=list)
    zip_path: Path | None = None
    importable: bool = True
    motivos_no_importable: list = field(default_factory=list)


def normalizar_campos(paquete: dict) -> dict:
    """Copia del package con los 20 campos superiores en orden del
    contrato (colecciones ausentes como `[]`). Claves desconocidas se
    conservan al final -- nunca se descarta información."""
    resultado = {}
    for campo in CAMPOS_POI_PACKAGE:
        if campo in paquete:
            resultado[campo] = paquete[campo]
        elif campo not in ("schema_version", "package", "poi"):
            resultado[campo] = []
    for clave, valor in paquete.items():
        if clave not in resultado:
            resultado[clave] = valor
    return resultado


def motivos_no_importable(poi_dir: Path, paquete: dict, problemas=None) -> list[str]:
    """Motivos por los que el package NO está listo para importar en
    UBIGUIA (lista vacía = importable). Más estricto que la validación
    local: además de todo ERROR del validador (incluida una imagen sin
    URL remota o un audio con ruta local), exige que cada audio servido
    por UBIGUIA (`/uploads/...`) use la ruta estándar de instalación y
    tenga su MP3 local disponible para incluirlo en la entrega."""
    poi_dir = Path(poi_dir)
    if problemas is None:
        problemas = validar_poi_package(paquete)
    motivos = [str(p) for p in problemas if p.nivel != NIVEL_ADVERTENCIA]

    crudos_audio = {a.get("codigo"): a for a in _leer_crudos(audios_package.ruta_manifiesto(poi_dir))}
    for audio in paquete.get("audios") or []:
        codigo = audio.get("codigo") or "(sin código)"
        archivo = (audio.get("archivo") or "").strip()
        if not archivo.startswith("/uploads/"):
            continue  # URL http(s) externa (o ruta inválida, ya informada por el validador)
        esperado = f"{PREFIJO_AUDIOS_UBIGUIA}{codigo}.mp3"
        if archivo != esperado:
            motivos.append(
                f"audio '{codigo}': ruta UBIGUIA {archivo!r} no coincide con la ruta de instalación "
                f"de la entrega ({esperado!r})."
            )
        crudo = crudos_audio.get(audio.get("codigo"), {})
        origen = _resolver_archivo_local(poi_dir, crudo.get("archivo_local"))
        if origen is None or origen.suffix.lower() != ".mp3":
            motivos.append(
                f"audio '{codigo}': no hay MP3 local disponible para incluir en la entrega "
                "(UBIGUIA lo serviría desde /uploads y el archivo debe viajar en el paquete)."
            )
    return motivos


def _sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            h.update(bloque)
    return h.hexdigest()


def _leer_crudos(ruta_manifiesto: Path) -> list[dict]:
    if not ruta_manifiesto.exists():
        return []
    datos = json.loads(ruta_manifiesto.read_text(encoding="utf-8-sig"))
    crudos = datos.get(ruta_manifiesto.stem) if isinstance(datos, dict) else datos
    return list(crudos) if isinstance(crudos, list) else []


def _resolver_archivo_local(poi_dir: Path, archivo_local: str | None) -> Path | None:
    """Un `archivo_local` del manifiesto (relativo a `poi_dir`) que
    efectivamente exista en disco, o `None`. Nunca sigue rutas que
    escapen de `poi_dir` (protección contra path traversal: un
    manifiesto hand-editado con `../../...` no puede hacer que el
    exportador lea fuera de la carpeta del POI)."""
    if not archivo_local:
        return None
    candidato = (poi_dir / archivo_local).resolve()
    try:
        candidato.relative_to(poi_dir.resolve())
    except ValueError:
        return None
    return candidato if candidato.is_file() else None


def _copiar_con_hash(origen: Path, destino: Path, inventario: dict, rel_destino: str) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origen, destino)
    inventario[rel_destino] = {"size": destino.stat().st_size, "sha256": _sha256(destino)}


def exportar_poi(
    poi_dir: Path, destino_raiz: Path, *, generar_zip: bool = True, forzar: bool = False, estricto: bool = False,
) -> ResumenExportacion:
    """Punto de entrada reutilizable (sin CLI) -- usado también por
    los tests. Lanza `ErrorExportacion` ante cualquier impedimento
    bloqueante (sin `poi_package.json`, errores estructurales reales,
    destino ya existente sin `forzar=True`) -- nunca escribe nada
    parcial en esos casos.

    `estricto=True` (entrega importable, la que usa la interfaz): además
    bloquea si el package no está listo para importar en UBIGUIA (ver
    `motivos_no_importable`). Sin `estricto`, una entrega no importable
    se genera igual pero queda marcada como BORRADOR en MANIFEST/README
    -- nunca se presenta como lista para importar."""
    poi_dir = Path(poi_dir)
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        raise ErrorExportacion(
            f"'{poi_dir}' no tiene _research/poi_package.json todavía -- "
            "ejecutar las 3 etapas de investigación antes de exportar."
        )
    paquete = normalizar_campos(paquete)

    problemas = validar_poi_package(paquete)
    motivos = motivos_no_importable(poi_dir, paquete, problemas)
    if estricto and motivos:
        raise ErrorExportacion(
            "El POI no está listo para una entrega importable en UBIGUIA:\n- " + "\n- ".join(motivos),
            motivos,
        )
    # `imagenes[].asset.url` vacío es ERROR real de cara a UBIGUIA (ver
    # validador._validar_imagenes) -- pero NO bloquea la exportación:
    # exportar un POI con una imagen incorporada localmente, todavía
    # sin URL remota, es exactamente el caso de uso de este bloque
    # ("imagen incorporada" vs "imagen autorizada para publicación",
    # sección 1.4/4 del plan de cierre). Se degrada a advertencia solo
    # para la decisión de exportar; sigue siendo ERROR en
    # "Validar en UBIGUIA" (ese camino no pasa por acá).
    bloqueantes = [p for p in problemas if p.nivel != NIVEL_ADVERTENCIA and p.campo != "asset.url"]
    if bloqueantes:
        detalle = "; ".join(str(p) for p in bloqueantes)
        raise ErrorExportacion(
            f"El paquete tiene errores estructurales bloqueantes, no se exporta: {detalle}"
        )
    advertencias = [str(p) for p in problemas if p.nivel == NIVEL_ADVERTENCIA or p.campo == "asset.url"]

    poi_codigo = paquete["poi"]["codigo"]
    carpeta_salida = Path(destino_raiz) / poi_codigo
    if carpeta_salida.exists():
        if not forzar:
            raise ErrorExportacion(
                f"'{carpeta_salida}' ya existe -- usar --forzar para sobrescribir, "
                "o elegir otro --destino (nunca se sobrescribe en silencio)."
            )
        shutil.rmtree(carpeta_salida)
    carpeta_salida.mkdir(parents=True)

    archivos: dict = {}

    # 1. poi_package.json tal cual -- mismo contrato que acepta UBIGUIA.
    ruta_package = carpeta_salida / "poi_packages" / f"{poi_codigo}.json"
    ruta_package.parent.mkdir(parents=True, exist_ok=True)
    ruta_package.write_text(json.dumps(paquete, ensure_ascii=False, indent=2), encoding="utf-8")
    archivos[f"poi_packages/{poi_codigo}.json"] = {"size": ruta_package.stat().st_size, "sha256": _sha256(ruta_package)}

    # 2. Audios con archivo local resuelto (ver audios.json crudo --
    # el poi_package.audios[].archivo ya es una URL /uploads/..., no
    # una ruta local; el archivo físico real vive en archivo_local).
    crudos_audio = _leer_crudos(audios_package.ruta_manifiesto(poi_dir))
    audios_por_codigo = {a.get("codigo"): a for a in crudos_audio}
    for audio in paquete.get("audios", []):
        crudo = audios_por_codigo.get(audio.get("codigo"), {})
        origen = _resolver_archivo_local(poi_dir, crudo.get("archivo_local") or crudo.get("archivo"))
        if origen is None or origen.suffix.lower() != ".mp3":
            advertencias.append(
                f"audio '{audio.get('codigo')}': no se encontró un MP3 local para incluir en el ZIP "
                f"(archivo declarado: {audio.get('archivo')!r}); falta copiarlo manualmente en destino."
            )
            continue
        rel = f"audios/{audio['codigo']}.mp3"
        _copiar_con_hash(origen, carpeta_salida / rel, archivos, rel)

    # 3. Imágenes con archivo local resuelto (las que solo tienen
    # REMOTE_URL ya hosteada no se bundlean -- se referencian por URL).
    crudos_imagen = _leer_crudos(imagenes_package.ruta_manifiesto(poi_dir))
    imagenes_por_codigo = {i.get("codigo"): i for i in crudos_imagen}
    for imagen in paquete.get("imagenes", []):
        crudo = imagenes_por_codigo.get(imagen.get("codigo"), {})
        origen = _resolver_archivo_local(poi_dir, crudo.get("archivo_local"))
        if origen is None:
            url = imagen.get("asset", {}).get("url", "")
            advertencias.append(
                f"imagen '{imagen.get('codigo')}': sin archivo local -- se referencia por URL "
                f"externa ({url!r}), no se incluye como archivo en este ZIP."
            )
            continue
        rel = f"imagenes/{imagen['codigo']}{origen.suffix.lower()}"
        _copiar_con_hash(origen, carpeta_salida / rel, archivos, rel)

    # 4. Documentación (incluida en el inventario con tamaño y SHA-256,
    # igual que la entrega Recorrido 02).
    importable = not motivos
    _escribir_readme(carpeta_salida, paquete, advertencias, motivos)
    _escribir_atribuciones(carpeta_salida, paquete)
    _escribir_instrucciones(carpeta_salida, paquete, importable)
    _escribir_informe_validacion(carpeta_salida, paquete, problemas, motivos)
    for doc in ("README.md", "ATRIBUCIONES.md", "INSTRUCCIONES_IMPORTACION.md", "INFORME_VALIDACION.md"):
        ruta_doc = carpeta_salida / doc
        archivos[doc] = {"size": ruta_doc.stat().st_size, "sha256": _sha256(ruta_doc)}

    # 5. MANIFEST.json (se escribe al final, con el inventario ya completo
    # de los archivos anteriores -- se calcula su propio hash aparte, no
    # se incluye a sí mismo).
    manifest = {
        "version_entrega": "1.0.0",
        "fecha_generacion": datetime.now().isoformat(timespec="seconds"),
        "schema_version": paquete.get("schema_version"),
        "estado": "LISTA_PARA_IMPORTAR" if importable else "BORRADOR_NO_IMPORTABLE",
        "importable": importable,
        "motivos_no_importable": motivos,
        "poi_codigo": poi_codigo,
        "poi_tipo": paquete["poi"].get("tipo"),
        "poi_nombre": paquete["poi"].get("nombre"),
        "campos_poi_package": len([c for c in CAMPOS_POI_PACKAGE if c in paquete]),
        "advertencias": advertencias,
        "archivos": archivos,
    }
    ruta_manifest = carpeta_salida / "MANIFEST.json"
    ruta_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    zip_path = None
    if generar_zip:
        zip_path = Path(destino_raiz) / f"{poi_codigo}.zip"
        if zip_path.exists():
            if not forzar:
                raise ErrorExportacion(f"'{zip_path}' ya existe -- usar --forzar para sobrescribir.")
            zip_path.unlink()
        _empaquetar_zip(carpeta_salida, zip_path)
        _verificar_zip(zip_path, archivos, manifest_relativo=True)

    return ResumenExportacion(
        poi_codigo=poi_codigo, carpeta_salida=carpeta_salida,
        archivos=archivos, advertencias=advertencias, zip_path=zip_path,
        importable=importable, motivos_no_importable=motivos,
    )


def _escribir_instrucciones(carpeta_salida: Path, paquete: dict, importable: bool) -> None:
    codigo = paquete["poi"]["codigo"]
    lineas = [f"# Instrucciones de importación — {paquete['poi'].get('nombre', codigo)}", ""]
    if not importable:
        lineas += [
            "> **ATENCIÓN: esta entrega es un BORRADOR NO IMPORTABLE.** Ver los motivos en",
            "> `INFORME_VALIDACION.md` y resolverlos en el Editor antes de importar.",
            "",
        ]
    lineas += [
        "1. Verificar la integridad de los archivos contra `MANIFEST.json` (tamaño y SHA-256).",
        "2. Copiar cada MP3 de `audios/` a `<UPLOAD_DIR>/poi-audios/` con el mismo nombre "
        f"(el package los referencia como `{PREFIJO_AUDIOS_UBIGUIA}<codigo>.mp3`).",
        "3. Las imágenes se publican por `REMOTE_URL` (`imagenes[].asset.url`). Los archivos de "
        "`imagenes/` son copias de referencia, no se suben al backend.",
        f"4. Validar: `POST /api/v1/internal/poi-packages/validate` con `poi_packages/{codigo}.json`.",
        "5. Importar: `POST /api/v1/internal/poi-packages` (mismo contenido). Es idempotente: "
        "un segundo envío reutiliza lo existente.",
        f"6. Publicar: `POST /api/v1/internal/pois/{codigo}/publicar`.",
        f"7. Verificar: `GET /api/v1/pois/{codigo}` y cada audio en `GET /uploads/poi-audios/<archivo>.mp3`.",
        "",
        "No incluye `recorrido.json`, credenciales, `.env` ni bases de datos.",
    ]
    (carpeta_salida / "INSTRUCCIONES_IMPORTACION.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _escribir_informe_validacion(carpeta_salida: Path, paquete: dict, problemas, motivos: list[str]) -> None:
    errores = [p for p in problemas if p.nivel != NIVEL_ADVERTENCIA]
    advertencias = [p for p in problemas if p.nivel == NIVEL_ADVERTENCIA]
    lineas = [
        f"# Informe de validación — {paquete['poi'].get('nombre', paquete['poi']['codigo'])}",
        "",
        f"**Fecha:** {datetime.now().isoformat(timespec='seconds')}  ·  "
        f"**Estado:** {'LISTA PARA IMPORTAR' if not motivos else 'BORRADOR NO IMPORTABLE'}",
        "",
        "Validación local del Editor (sin red). La validación definitiva la hace UBIGUIA en "
        "`/poi-packages/validate`.",
        "",
        "## Resumen",
        "",
        f"- Campos POI_PACKAGE: {len([c for c in CAMPOS_POI_PACKAGE if c in paquete])}/20",
        f"- Contenidos: {len(paquete.get('contenidos') or [])} · Imágenes: {len(paquete.get('imagenes') or [])} "
        f"· Audios: {len(paquete.get('audios') or [])}",
        f"- Errores: {len(errores)} · Advertencias: {len(advertencias)}",
        "",
    ]
    if motivos:
        lineas += ["## Motivos por los que no es importable", ""] + [f"- {m}" for m in motivos] + [""]
    if advertencias:
        lineas += ["## Advertencias", ""] + [f"- {p}" for p in advertencias] + [""]
    (carpeta_salida / "INFORME_VALIDACION.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _escribir_readme(carpeta_salida: Path, paquete: dict, advertencias: list[str], motivos: list[str] | None = None) -> None:
    poi = paquete["poi"]
    lineas = [f"# Entrega — {poi.get('nombre', poi['codigo'])}", ""]
    if motivos:
        lineas += [
            "> **BORRADOR NO IMPORTABLE** — esta carpeta no es una entrega lista para UBIGUIA.",
            "> Motivos en `INFORME_VALIDACION.md`.",
            "",
        ]
    lineas += [
        f"Código POI: `{poi['codigo']}`  ·  Tipo: `{poi.get('tipo', '')}`",
        "",
        "## Contenido",
        "",
        f"- `poi_packages/{poi['codigo']}.json`: paquete POI v1.0 completo (20 campos del contrato).",
        "- `audios/`: MP3 con archivo local disponible al momento de exportar.",
        "- `imagenes/`: imágenes con archivo local disponible al momento de exportar.",
        "- `MANIFEST.json`: versión, estado, tamaños y SHA-256 de cada archivo.",
        "- `ATRIBUCIONES.md`: autor/derechos/fuente de cada imagen.",
        "- `INFORME_VALIDACION.md`: resultado de la validación local.",
        "- `INSTRUCCIONES_IMPORTACION.md`: pasos de instalación e importación.",
        "",
        "## Instalación en otro entorno",
        "",
        "1. Copiar los archivos de `audios/` al directorio de uploads del "
        "backend (`<UPLOAD_DIR>/poi-audios/`) con el mismo nombre.",
        "2. Si alguna imagen tiene archivo local en `imagenes/` (no URL "
        "remota todavía), subirla a un hosting externo y actualizar "
        f"`poi_packages/{poi['codigo']}.json` → `imagenes[].asset.url` con "
        "la URL real antes de validar/importar (una imagen sin URL remota "
        "no es publicable, ver advertencias abajo).",
        "3. Validar: `POST /api/v1/internal/poi-packages/validate` con el "
        "contenido del JSON de `poi_packages/`.",
        "4. Importar: `POST /api/v1/internal/poi-packages` (mismo contenido).",
        "5. Publicar: `POST /api/v1/internal/pois/{codigo}/publicar`.",
        "",
        "No incluye `recorrido.json`: un recorrido es una entidad distinta "
        "de un POI individual (ver `docs/architecture/recorrido-la-plata/` "
        "en el repositorio UBIGUIA para un ejemplo de cómo vincular varios "
        "POI a un recorrido).",
    ]
    if advertencias:
        lineas += ["", "## Advertencias (no bloquean la entrega, revisar antes de publicar)", ""]
        lineas += [f"- {a}" for a in advertencias]
    (carpeta_salida / "README.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _escribir_atribuciones(carpeta_salida: Path, paquete: dict) -> None:
    imagenes = paquete.get("imagenes", [])
    lineas = [f"# Atribuciones — {paquete['poi'].get('nombre', paquete['poi']['codigo'])}", ""]
    if not imagenes:
        lineas.append("Este POI no tiene imágenes en su `poi_package.json`.")
    else:
        lineas.append("| Imagen | Autor | Derechos | Fuente |")
        lineas.append("|---|---|---|---|")
        for img in imagenes:
            lineas.append(
                f"| `{img.get('codigo', '')}` | {img.get('autor', '') or '(sin autor registrado)'} "
                f"| {img.get('derechos', '') or '(sin derechos confirmados -- NO publicar)'} "
                f"| {img.get('fuente_ref', '') or '-'} |"
            )
    (carpeta_salida / "ATRIBUCIONES.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _empaquetar_zip(carpeta_salida: Path, zip_path: Path) -> None:
    with ZipFile(zip_path, "w", ZIP_DEFLATED) as z:
        for f in sorted(carpeta_salida.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(carpeta_salida))


def _verificar_zip(zip_path: Path, archivos_esperados: dict, manifest_relativo: bool = True) -> None:
    """No declara éxito si el ZIP está incompleto: verifica integridad
    interna (`testzip`) y que cada archivo de contenido (audios/
    imágenes/poi_packages) esté efectivamente presente -- README.md/
    ATRIBUCIONES.md/MANIFEST.json se generan siempre, no hace falta
    verificarlos acá."""
    with ZipFile(zip_path) as z:
        if z.testzip() is not None:
            raise ErrorExportacion(f"'{zip_path}' quedó corrupto (testzip falló).")
        nombres = set(z.namelist())
        faltantes = [rel for rel in archivos_esperados if rel not in nombres]
        if faltantes:
            raise ErrorExportacion(f"'{zip_path}' quedó incompleto -- faltan: {faltantes}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Exportador de entrega POI v1.0.")
    parser.add_argument("poi_dir", type=Path)
    parser.add_argument("--destino", type=Path, required=True)
    parser.add_argument("--sin-zip", action="store_true")
    parser.add_argument("--forzar", action="store_true")
    parser.add_argument("--estricto", action="store_true", help="solo exporta si el POI es importable en UBIGUIA")
    args = parser.parse_args()

    try:
        resumen = exportar_poi(
            args.poi_dir.resolve(), args.destino.resolve(),
            generar_zip=not args.sin_zip, forzar=args.forzar, estricto=args.estricto,
        )
    except ErrorExportacion as exc:
        print(f"[exportar] ERROR: {exc}")
        return 1

    print(f"[exportar] Estado: {'LISTA PARA IMPORTAR' if resumen.importable else 'BORRADOR NO IMPORTABLE'}")
    print(f"[exportar] POI: {resumen.poi_codigo}")
    print(f"[exportar] Carpeta: {resumen.carpeta_salida}")
    print(f"[exportar] Archivos incluidos: {len(resumen.archivos)}")
    for advertencia in resumen.advertencias:
        print(f"[exportar] ADVERTENCIA: {advertencia}")
    if resumen.zip_path:
        print(f"[exportar] ZIP: {resumen.zip_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
