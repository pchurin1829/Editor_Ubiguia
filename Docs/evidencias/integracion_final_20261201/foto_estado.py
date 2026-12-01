"""Foto de SOLO LECTURA del árbol del POI del paquete en la base aislada
(127.0.0.1:55432 / ubiguia_editor_integracion_test). Uso:
    python foto_estado.py <etiqueta>   -> foto_<etiqueta>.json
"""
import json
import os
import subprocess
import sys
from pathlib import Path

TRABAJO = Path(r"C:\UBIGUIA_aislado\integracion_final_20261201")
PKG = json.loads((TRABAJO / "zip_extraido" / "poi_packages" / "poi-paseo-del-bosque-la-plata.json").read_text(encoding="utf-8"))
PSQL = r"C:\Program Files\PostgreSQL\18\bin\psql.exe"

ENTIDADES = [PKG["poi"]["codigo"]] + [o["codigo"] for c in ("obras", "elementos", "subelementos", "personas",
                                                             "historias", "acontecimientos", "simbolos", "relaciones")
                                       for o in PKG.get(c, [])]
POR_TABLA = {t: [o["codigo"] for o in PKG.get(t, [])] for t in
             ("fuentes", "evidencias", "afirmaciones", "discrepancias", "contenidos", "audios", "imagenes", "juegos_observacion")}


def lista(codigos):
    return ",".join("'" + c.replace("'", "''") + "'" for c in codigos) or "''"


def consulta(sql: str):
    env = dict(os.environ, PGPASSWORD=Path(r"C:\Users\Usuario\AppData\Local\Temp\opencode\ubiguia_recorrido02\pgpass.tmp").read_text().strip())
    salida = subprocess.run([PSQL, "-h", "127.0.0.1", "-p", "55432", "-U", "postgres", "-d", "ubiguia_editor_integracion_test",
                             "-A", "-t", "-c", f"SELECT coalesce(json_agg(t), '[]') FROM ({sql}) t"],
                            capture_output=True, text=True, encoding="utf-8", env=env, check=True)
    return json.loads(salida.stdout.strip())


poi_codigo = PKG["poi"]["codigo"]
foto = {
    "aislamiento": consulta("SELECT current_database() base, inet_server_port() puerto, current_setting('data_directory') data_dir"),
    "entidades": consulta(f"SELECT id, codigo, tipo_entidad, estado, updated_at FROM entidades WHERE codigo IN ({lista(ENTIDADES)}) ORDER BY codigo"),
    "poi": consulta(f"SELECT p.id, e.codigo, e.estado, p.latitud, p.longitud, d.codigo destino FROM pois p "
                    f"JOIN entidades e ON e.id = p.id LEFT JOIN destinos d ON d.id = p.destino_id WHERE e.codigo = '{poi_codigo}'"),
    "contenidos": consulta(f"SELECT c.id, c.codigo, e.codigo entidad, c.tipo, c.titulo, c.texto, c.orden, c.estado_editorial, c.updated_at "
                           f"FROM contenidos c JOIN entidades e ON e.id = c.entidad_id WHERE c.codigo IN ({lista(POR_TABLA['contenidos'])}) ORDER BY c.codigo"),
    "audios": consulta(f"SELECT a.id, a.codigo, c.codigo contenido, a.idioma, a.tipo_audio, a.orden, a.archivo_url, a.duracion_seg, "
                       f"a.mime, a.origen, a.estado_editorial, a.version, a.updated_at FROM audios a JOIN contenidos c ON c.id = a.contenido_id "
                       f"WHERE a.codigo IN ({lista(POR_TABLA['audios'])}) ORDER BY c.codigo, a.idioma, a.orden"),
    "imagenes": consulta(f"SELECT i.id, i.codigo, e.codigo entidad, i.url, i.descripcion, i.alt, i.autor, i.derechos, i.fuente_id, i.orden "
                         f"FROM imagenes i JOIN entidades e ON e.id = i.entidad_id WHERE i.codigo IN ({lista(POR_TABLA['imagenes'])})"),
    "juegos": consulta(f"SELECT j.id, j.codigo, e.codigo entidad, j.tipo, j.estado_editorial FROM juegos_observacion j "
                       f"JOIN entidades e ON e.id = j.entidad_id WHERE j.codigo IN ({lista(POR_TABLA['juegos_observacion'])}) ORDER BY j.codigo"),
    "conteos_por_tabla": {t: len(consulta(f"SELECT id FROM {t} WHERE codigo IN ({lista(c)})")) for t, c in POR_TABLA.items()},
    # Residuales: registros colgados del árbol del POI que NO están en este paquete.
    "residual_obras": consulta(f"SELECT e.codigo, e.estado FROM obras o JOIN entidades e ON e.id = o.id "
                               f"JOIN entidades pe ON pe.id = o.poi_id WHERE pe.codigo = '{poi_codigo}' AND e.codigo NOT IN ({lista(ENTIDADES)})"),
    "residual_contenidos": consulta(f"SELECT c.codigo, e.codigo entidad, c.tipo, c.estado_editorial FROM contenidos c JOIN entidades e ON e.id = c.entidad_id "
                                    f"WHERE e.codigo IN ({lista(ENTIDADES)}) AND c.codigo NOT IN ({lista(POR_TABLA['contenidos'])})"),
    "residual_audios": consulta(f"SELECT a.codigo, c.codigo contenido, a.tipo_audio, a.orden FROM audios a JOIN contenidos c ON c.id = a.contenido_id "
                                f"WHERE c.codigo IN ({lista(POR_TABLA['contenidos'])}) AND a.codigo NOT IN ({lista(POR_TABLA['audios'])})"),
    "residual_juegos": consulta(f"SELECT j.codigo, e.codigo entidad FROM juegos_observacion j JOIN entidades e ON e.id = j.entidad_id "
                                f"WHERE e.codigo IN ({lista(ENTIDADES)}) AND j.codigo NOT IN ({lista(POR_TABLA['juegos_observacion'])})"),
    "residual_imagenes": consulta(f"SELECT i.codigo, e.codigo entidad FROM imagenes i JOIN entidades e ON e.id = i.entidad_id "
                                  f"WHERE e.codigo IN ({lista(ENTIDADES)}) AND i.codigo NOT IN ({lista(POR_TABLA['imagenes'])})"),
    "duplicados_audio": consulta("SELECT contenido_id, idioma, tipo_audio, orden, count(*) n FROM audios GROUP BY 1,2,3,4 HAVING count(*) > 1"),
    "totales_base": consulta("SELECT (SELECT count(*) FROM entidades) entidades, (SELECT count(*) FROM contenidos) contenidos, "
                             "(SELECT count(*) FROM audios) audios, (SELECT count(*) FROM imagenes) imagenes, "
                             "(SELECT count(*) FROM fuentes) fuentes, (SELECT count(*) FROM afirmaciones) afirmaciones"),
}
foto["entidades_presentes"] = len(foto["entidades"])
foto["entidades_esperadas"] = len(ENTIDADES)
destino = TRABAJO / f"foto_{sys.argv[1]}.json"
destino.write_text(json.dumps(foto, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(json.dumps({k: foto[k] for k in ("aislamiento", "poi", "entidades_presentes", "entidades_esperadas", "conteos_por_tabla",
                                         "residual_obras", "residual_contenidos", "residual_audios", "residual_juegos",
                                         "residual_imagenes", "duplicados_audio", "totales_base")}, ensure_ascii=False, indent=1, default=str))
print("audios:", [(a["codigo"], a["tipo_audio"], a["orden"], a["duracion_seg"], a["version"]) for a in foto["audios"]])
print("estados entidades:", sorted({e["estado"] for e in foto["entidades"]}))
