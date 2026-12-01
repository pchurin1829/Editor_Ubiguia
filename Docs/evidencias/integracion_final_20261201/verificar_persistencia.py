"""Etapa D/E: compara el paquete del ZIP con una foto de la base aislada.
Uso: python verificar_persistencia.py <foto_ref_ids> <foto_a_verificar> <salida>"""
import json
import sys
from collections import Counter
from pathlib import Path

T = Path(r"C:\UBIGUIA_aislado\integracion_final_20261201")
PKG = json.loads((T / "zip_extraido" / "poi_packages" / "poi-paseo-del-bosque-la-plata.json").read_text(encoding="utf-8"))
ref = json.loads((T / sys.argv[1]).read_text(encoding="utf-8"))
f = json.loads((T / sys.argv[2]).read_text(encoding="utf-8"))
v = {}


def ok(nombre, cond, detalle=None):
    v[nombre] = {"ok": bool(cond), **({"detalle": detalle} if detalle is not None else {})}


poi = f["poi"][0]
ok("poi_codigo", poi["codigo"] == PKG["poi"]["codigo"], poi["codigo"])
ok("poi_coordenadas", (poi["latitud"], poi["longitud"]) == (PKG["poi"]["geodata"]["latitud"], PKG["poi"]["geodata"]["longitud"]),
   [poi["latitud"], poi["longitud"]])
ok("poi_destino", poi["destino"] == PKG["poi"]["destino_ref"], poi["destino"])

tipos = Counter(e["tipo_entidad"] for e in f["entidades"])
ok("entidades_todas_presentes", f["entidades_presentes"] == f["entidades_esperadas"], dict(tipos))
esperado = {"obras": 9, "elementos": 11, "personas": 14, "simbolos": 1, "relaciones": 12}
ok("conteos_por_tabla", all(f["conteos_por_tabla"][k] == len(PKG[k]) for k in f["conteos_por_tabla"]), f["conteos_por_tabla"])
ok("inventario_entidades_paquete", all(len(PKG[k]) == n for k, n in esperado.items()), esperado)

bd = {c["codigo"]: c for c in f["contenidos"]}
dif = []
for c in PKG["contenidos"]:
    d = bd.get(c["codigo"])
    if d is None or d["titulo"] != c["titulo"] or d["texto"] != c["texto"] or d["tipo"] != c["tipo"] or d["entidad"] != c["entidad_ref"]:
        dif.append(c["codigo"])
ok("contenidos_identicos_al_paquete_por_idioma", not dif, dif or f"{len(PKG['contenidos'])} contenidos")
principal = bd["cont-principal-bosque"]
ok("titulo_ingles_English_test", (principal["titulo"] or {}).get("en") == "English test", principal["titulo"])
ok("sin_portugues_en_ningun_contenido",
   not any("pt" in (c["texto"] or {}) or "pt" in (c["titulo"] or {}) for c in f["contenidos"]))
ok("espanol_conservado", all(bd[c["codigo"]]["texto"]["es"] == c["texto"]["es"] for c in PKG["contenidos"]))
ok("tipos_contenido", Counter(c["tipo"] for c in f["contenidos"]) == Counter(c["tipo"] for c in PKG["contenidos"]),
   dict(Counter(c["tipo"] for c in f["contenidos"])))

img_p, img_b = PKG["imagenes"][0], f["imagenes"][0]
ok("imagen_y_metadatos", img_b["url"] == img_p["asset"]["url"] and img_b["autor"] == img_p["autor"]
   and img_b["derechos"] == img_p["derechos"] and img_b["descripcion"] == img_p["descripcion"]
   and img_b["alt"] == img_p["alt"] and img_b["entidad"] == img_p["entidad_ref"] and img_b["fuente_id"] is None,
   {k: img_b[k] for k in ("codigo", "url", "autor", "entidad")})
ok("juegos_observacion", sorted(j["codigo"] for j in f["juegos"]) == sorted(j["codigo"] for j in PKG["juegos_observacion"]),
   [(j["codigo"], j["entidad"]) for j in f["juegos"]])

ab = {a["codigo"]: a for a in f["audios"]}
dif_a = []
for a in PKG["audios"]:
    b = ab.get(a["codigo"])
    if not b or (b["contenido"], b["idioma"], b["tipo_audio"], b["orden"], b["archivo_url"], b["duracion_seg"], b["mime"], b["origen"]) != \
            (a["contenido_ref"], a["idioma"], a["tipo_audio"], a["orden"], a["archivo"], a["duracion_seg"], a["mime"], a["origen"]):
        dif_a.append(a["codigo"])
ok("tres_audios_identicos_al_paquete", not dif_a and len(f["audios"]) == 3,
   [(a["codigo"], a["contenido"], a["tipo_audio"], a["orden"], a["duracion_seg"], a["archivo_url"]) for a in f["audios"]])
ok("sin_duplicados_de_audio", not f["duplicados_audio"], f["duplicados_audio"])

# Identificadores: los registros que ya existían conservan su id.
ids_ref = {("e", e["codigo"]): e["id"] for e in ref["entidades"]}
ids_ref |= {("c", c["codigo"]): c["id"] for c in ref["contenidos"]} | {("a", a["codigo"]): a["id"] for a in ref["audios"]}
ids_ref |= {("i", i["codigo"]): i["id"] for i in ref["imagenes"]} | {("j", j["codigo"]): j["id"] for j in ref["juegos"]}
ids_act = {("e", e["codigo"]): e["id"] for e in f["entidades"]}
ids_act |= {("c", c["codigo"]): c["id"] for c in f["contenidos"]} | {("a", a["codigo"]): a["id"] for a in f["audios"]}
ids_act |= {("i", i["codigo"]): i["id"] for i in f["imagenes"]} | {("j", j["codigo"]): j["id"] for j in f["juegos"]}
cambiados = [k for k, i in ids_ref.items() if ids_act.get(k) != i]
ok("identificadores_conservados", not cambiados, f"{len(ids_ref)} comparados; cambiados: {cambiados}")
nuevos = sorted(f"{k[0]}:{k[1]}" for k in set(ids_act) - set(ids_ref))
v["registros_nuevos_respecto_de_referencia"] = nuevos
ok("sin_residuales", not any(f[k] for k in ("residual_obras", "residual_contenidos", "residual_audios",
                                            "residual_juegos", "residual_imagenes")))
v["totales_base"] = f["totales_base"][0]
v["estados_entidades"] = dict(Counter(e["estado"] for e in f["entidades"]))
v["estado_poi"] = poi["estado"]
v["TODO_OK"] = all(x["ok"] for x in v.values() if isinstance(x, dict) and "ok" in x)
(T / sys.argv[3]).write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
for k, x in v.items():
    print(k, "->", x if not isinstance(x, dict) or "ok" not in x else ("OK" if x["ok"] else "FALLA"), "" if not isinstance(x, dict) else x.get("detalle", ""))
