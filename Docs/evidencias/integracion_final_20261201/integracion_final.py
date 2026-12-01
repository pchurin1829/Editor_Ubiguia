"""Integración final del ZIP real (entorno AISLADO: backend 127.0.0.1:8001,
PostgreSQL 127.0.0.1:55432). Uso: python integracion_final.py <etapa>
etapas: validar | instalar | importar | reimportar | publicar
Cada etapa guarda etapa_<nombre>.json en la carpeta de trabajo."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

os.environ["ANTHROPIC_API_KEY"] = "clave-falsa-integracion"  # este script no usa IA; resguardo
sys.path.insert(0, r"C:\Proyectos\Editor_Ubiguia\src")
from motor_investigacion import ubiguia_client  # noqa: E402

TRABAJO = Path(r"C:\UBIGUIA_aislado\integracion_final_20261201")
EXTRAIDO = TRABAJO / "zip_extraido"
UPLOAD_AUDIOS = Path(r"C:\UBIGUIA_aislado\recorrido02\uploads\poi-audios")
BASE = "http://127.0.0.1:8001"
PKG = json.loads((EXTRAIDO / "poi_packages" / "poi-paseo-del-bosque-la-plata.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((EXTRAIDO / "MANIFEST.json").read_text(encoding="utf-8"))
etapa = sys.argv[1]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def foto(etiqueta: str) -> dict:
    subprocess.run([sys.executable, str(TRABAJO / "foto_estado.py"), etiqueta], check=True, capture_output=True)
    return json.loads((TRABAJO / f"foto_{etiqueta}.json").read_text(encoding="utf-8"))


def ingesta(r) -> dict:
    return {"success": r.success, "poi_codigo": r.poi_codigo, "created": r.created, "updated": r.updated,
            "reused": r.reused, "created_by_type": r.created_by_type, "updated_by_type": r.updated_by_type,
            "reused_by_type": r.reused_by_type, "warnings": r.warnings,
            "errors": [{"path": e.path, "code": e.code, "message": e.message} for e in r.errors]}


cliente = ubiguia_client.crear_cliente_desde_env()
assert cliente._base_url == BASE, f"destino no aislado: {cliente._base_url!r}"
resultado = {"destino_verificado": BASE}

if etapa == "validar":
    antes = foto("2a_antes_validar")
    r = cliente.validar_poi_package(PKG)
    despues = foto("2b_despues_validar")
    resultado["validacion"] = ingesta(r)
    resultado["sin_escrituras_persistentes"] = (antes == despues)

elif etapa == "instalar":
    resultado["audios"] = []
    for rel in sorted(n for n in MANIFEST["archivos"] if n.startswith("audios/")):
        origen, destino = EXTRAIDO / rel, UPLOAD_AUDIOS / Path(rel).name
        esperado = MANIFEST["archivos"][rel]["sha256"]
        assert sha(origen) == esperado, f"{rel}: el archivo extraído no coincide con el MANIFEST"
        if destino.exists():
            if sha(destino) == esperado:
                estado = "ya presente, SHA-256 idéntico (no se copió)"
            else:
                respaldo = destino.with_suffix(".mp3.respaldo_20261201")
                shutil.copy2(destino, respaldo)
                shutil.copy2(origen, destino)
                estado = f"distinto: respaldado en {respaldo.name} y reemplazado"
        else:
            shutil.copy2(origen, destino)
            estado = "copiado (no existía)"
        resultado["audios"].append({"archivo": destino.name, "estado": estado, "sha256_instalado": sha(destino),
                                    "coincide_manifest": sha(destino) == esperado})

elif etapa in ("importar", "reimportar"):
    r = cliente.guardar_poi_package(PKG)
    resultado["ingesta"] = ingesta(r)
    resultado["foto"] = f"foto_{'3_despues_importar' if etapa == 'importar' else '4_despues_reimportar'}.json"
    foto("3_despues_importar" if etapa == "importar" else "4_despues_reimportar")

elif etapa == "publicar":
    p = cliente.publicar_poi(PKG["poi"]["codigo"])
    resultado["publicacion"] = {"poi": p.poi_codigo, "ya_estaba_publicado": p.ya_estaba_publicado,
                                "entidades_publicadas_por_tipo": p.entidades_publicadas_por_tipo,
                                "contenidos_publicados": p.contenidos_publicados, "juegos_publicados": p.juegos_publicados}
    foto("5_despues_publicar")

(TRABAJO / f"etapa_{etapa}.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(json.dumps(resultado, ensure_ascii=False, indent=2, default=str))
