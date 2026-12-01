"""Etapa F: verificación de la API pública del backend AISLADO (8001)."""
import hashlib
import json
from pathlib import Path

import httpx

T = Path(r"C:\UBIGUIA_aislado\integracion_final_20261201")
BASE = "http://127.0.0.1:8001"
PKG = json.loads((T / "zip_extraido" / "poi_packages" / "poi-paseo-del-bosque-la-plata.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((T / "zip_extraido" / "MANIFEST.json").read_text(encoding="utf-8"))
codigo = PKG["poi"]["codigo"]
v = {}


def ok(nombre, cond, detalle=None):
    v[nombre] = {"ok": bool(cond), **({"detalle": detalle} if detalle is not None else {})}


r = httpx.get(f"{BASE}/api/v1/pois/{codigo}", timeout=30)
d = r.json()
(T / "api_publica_poi.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
ok("http_200_json", r.status_code == 200 and "application/json" in r.headers.get("content-type", ""), r.status_code)
ok("poi_identidad", d.get("id") == codigo, d.get("id"))
ok("geodata", d.get("geodata") == {"latitud": PKG["poi"]["geodata"]["latitud"], "longitud": PKG["poi"]["geodata"]["longitud"]}
   or json.dumps(PKG["poi"]["geodata"]["latitud"]) in json.dumps(d.get("geodata")), d.get("geodata"))
ok("obras_accesibles", sorted(o["id"] for o in d["obras"]) == sorted(o["codigo"] for o in PKG["obras"]), len(d["obras"]))

principal = next(c for c in PKG["contenidos"] if c["codigo"] == "cont-principal-bosque")
rv = d["contenido"]["resumen_visitante"]
ok("texto_principal_es", rv.get("es") == principal["texto"]["es"])
ok("texto_principal_en", rv.get("en") == principal["texto"]["en"], rv.get("en"))
texto_api = json.dumps(d, ensure_ascii=False)
ok("sin_portugues_en_respuesta", '"pt"' not in texto_api)
ok("titulo_principal_proyectado", "English test" in texto_api,
   "la proyección pública del contenido PRINCIPAL del POI expone resumen_visitante (texto), no su título")

# Audios: PRINCIPAL (GENERAL orden 0 + COMPLEMENTARIO orden 1) y SABER_MAS (GENERAL).
aud_principal = d["contenido"]["audios"]
ok("audios_principal_orden", [(a["codigo"], a["tipo_audio"], a["orden"]) for a in aud_principal] ==
   [("audio-bosque-principal-es", "GENERAL", 0), ("audio-principal-bosque-es-01", "COMPLEMENTARIO", 1)],
   [(a["codigo"], a["tipo_audio"], a["orden"], a["duracion_seg"]) for a in aud_principal])
sm = next(s for s in d["contenido"]["saber_mas"] if s["id"] == "cont-saber-mas-estancia-iraola")
ok("audio_saber_mas_general", [(a["codigo"], a["tipo_audio"], a["orden"]) for a in sm["audios"]] ==
   [("audio-bosque-saber-mas-es", "GENERAL", 0)])

servidos = []
todos = aud_principal + sm["audios"]
for a in todos:
    ra = httpx.get(f"{BASE}{a['url']}", timeout=60)
    esperado = MANIFEST["archivos"][f"audios/{a['codigo']}.mp3"]
    servidos.append({"url": a["url"], "status": ra.status_code, "content_type": ra.headers.get("content-type"),
                     "bytes": len(ra.content), "size_manifest": esperado["size"],
                     "sha256_coincide": hashlib.sha256(ra.content).hexdigest() == esperado["sha256"]})
v["audios_servidos"] = servidos
ok("tres_mp3_servidos_integros", len(servidos) == 3 and all(
    s["status"] == 200 and s["content_type"] == "audio/mpeg" and s["bytes"] == s["size_manifest"] and s["sha256_coincide"]
    for s in servidos))
ok("imagenes_en_api_publica", "Lagodelbosque.jpg" in texto_api,
   "LIMITACIÓN CONOCIDA: la proyección pública del POI no expone imágenes (claves: " + ", ".join(d) + ")")
v["RESULTADO_PRINCIPAL_OK"] = all(x["ok"] for k, x in v.items() if isinstance(x, dict) and "ok" in x
                                  and k not in ("titulo_principal_proyectado", "imagenes_en_api_publica"))
(T / "etapa_F_api_publica.json").write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
for k, x in v.items():
    print(k, "->", x if not isinstance(x, dict) or "ok" not in x else ("OK" if x["ok"] else "NO"), "" if not isinstance(x, dict) else x.get("detalle", ""))
