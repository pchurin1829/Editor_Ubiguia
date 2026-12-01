"""Etapa B (local): inspección del ZIP real sin modificarlo."""
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, r"C:\Proyectos\Editor_Ubiguia\src")
from motor_investigacion.poi_package import gestion_audios  # noqa: E402
from motor_investigacion.poi_package.validador import NIVEL_ERROR, validar_poi_package  # noqa: E402

ZIP = Path(r"C:\Proyectos\Editor_Ubiguia\export\entregas_poi_v1\20261201-193700\poi-paseo-del-bosque-la-plata.zip")
TRABAJO = Path(r"C:\UBIGUIA_aislado\integracion_final_20261201")
r = {"zip": str(ZIP), "zip_sha256": hashlib.sha256(ZIP.read_bytes()).hexdigest()}

with ZipFile(ZIP) as z:
    r["zip_testzip"] = z.testzip()
    nombres = set(z.namelist())
    contenido = {n: z.read(n) for n in nombres}

manifest = json.loads(contenido["MANIFEST.json"].decode("utf-8"))
r["manifest_estado"] = manifest.get("estado")
r["manifest_importable"] = manifest.get("importable")
r["manifest_campos"] = manifest.get("campos_poi_package")
r["manifest_advertencias"] = manifest.get("advertencias")
mal = [n for n, i in manifest["archivos"].items()
       if n not in contenido or len(contenido[n]) != i["size"] or hashlib.sha256(contenido[n]).hexdigest() != i["sha256"]]
r["manifest_hash_tamano_incorrectos"] = mal
r["huerfanos_en_zip"] = sorted(nombres - set(manifest["archivos"]) - {"MANIFEST.json"})
r["faltantes_en_zip"] = sorted(set(manifest["archivos"]) - nombres)

pkg_rel = next(n for n in nombres if n.startswith("poi_packages/"))
crudo = contenido[pkg_rel]
crudo.decode("utf-8")  # falla si no es UTF-8 válido
r["json_utf8_valido"] = True
p = json.loads(crudo)
r["campos_primer_nivel"] = len(p)
r["claves"] = list(p)
r["inventario"] = {k: len(v) for k, v in p.items() if isinstance(v, list)}
r["poi"] = {k: v for k, v in p["poi"].items()}
problemas = validar_poi_package(p)
r["validacion_local_errores"] = [str(x) for x in problemas if x.nivel == NIVEL_ERROR]
r["validacion_local_advertencias"] = [str(x) for x in problemas if x.nivel != NIVEL_ERROR]

r["contenidos"] = [{
    "codigo": c["codigo"], "tipo": c["tipo"], "entidad_ref": c["entidad_ref"], "orden": c.get("orden"),
    "titulo": c.get("titulo"), "texto_idiomas": sorted(c["texto"]),
    "texto_inicio": {k: v[:60] for k, v in c["texto"].items()},
} for c in p["contenidos"]]

extraido = TRABAJO / "zip_extraido"
r["audios"] = []
for a in p.get("audios", []):
    rel = f"audios/{a['codigo']}.mp3"
    dur = gestion_audios.medir_duracion(extraido / rel)
    r["audios"].append({**a, "mp3_en_zip": rel in nombres,
                        "nombre_coincide_ruta": a["archivo"] == f"/uploads/poi-audios/{a['codigo']}.mp3",
                        "duracion_real_ffprobe": round(dur, 2) if dur else None,
                        "mp3_sha256": hashlib.sha256(contenido[rel]).hexdigest() if rel in nombres else None})
r["imagenes"] = [{**i, "archivo_en_zip": [n for n in nombres if n.startswith(f"imagenes/{i['codigo']}")]}
                 for i in p.get("imagenes", [])]
r["atribuciones"] = contenido["ATRIBUCIONES.md"].decode("utf-8")
r["juegos"] = [{"codigo": j["codigo"], "entidad_ref": j.get("entidad_ref"), "tipo": j.get("tipo")}
               for j in p.get("juegos_observacion", [])]

(TRABAJO / "etapa_b_inspeccion_local.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in r.items() if k not in ("contenidos", "atribuciones", "claves")}, ensure_ascii=False, indent=1))
print("CONTENIDOS:")
for c in r["contenidos"]:
    print(" ", c["codigo"], c["tipo"], c["titulo"], c["texto_idiomas"])
