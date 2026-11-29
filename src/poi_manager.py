from pathlib import Path
import json, uuid
from datetime import datetime
from config import resource_root
from constants import *
from filesystem import ensure_dir
def slug(v): return v.lower().strip().replace(" ","-")
def city_path(root,country,province,city): return Path(root)/country/province/city
def list_pois(root,country,province,city):
 p=city_path(root,country,province,city)
 return sorted([x.name for x in p.iterdir() if x.is_dir()]) if p.exists() else []
def next_poi_number(pois):
 nums=[int(n.split("-",1)[0]) for n in pois if n.split("-",1)[0].isdigit()]
 return f"{max(nums,default=0)+1:02d}"
def read_template(name):
 p=resource_root()/"templates"/name
 return p.read_text(encoding="utf-8") if p.exists() else ""
def fill(c,d):
 for k,v in d.items(): c=c.replace("{{"+k+"}}",str(v))
 return c
def ensure_poi_structure(poi: Path):
 ensure_dir(poi/SHARED_IMAGES_FOLDER)
 ensure_dir(poi/SHARED_VIDEOS_FOLDER)
 for lang in LANGUAGES:
  ensure_dir(poi/lang)
  ensure_dir(poi/lang/AUDIO_FOLDER)
def create_poi(root,country,province,city,number,name,category="",poi_padre_codigo=""):
 name=name.strip(); poi=city_path(root,country,province,city)/f"{number}-{name}"
 if poi.exists(): raise FileExistsError(f"Ya existe el POI: {poi}")
 ensure_poi_structure(poi)
 pid=str(uuid.uuid5(uuid.NAMESPACE_DNS,f"{country}-{province}-{city}-{name}")); now=datetime.now().isoformat(timespec="seconds")
 data={"POI_ID":pid,"POI_NAME":name,"COUNTRY":country,"PROVINCE":province,"CITY":city,"CATEGORY":category,"UPDATED_AT":now}
 (poi/POI_MASTER_FILE).write_text(fill(read_template(POI_MASTER_TEMPLATE),data),encoding="utf-8")
 # M7.4B: poi_padre_codigo (opcional, "" = sin padre conocido / POI
 # nuevo) es el codigo real ya existente en UBIGUIA del POI contenedor,
 # cuando esta carpeta en realidad representa una OBRA/ELEMENTO dentro
 # de un POI ya cargado -- ver motor_investigacion/entidad.py.
 (poi/POI_JSON).write_text(json.dumps({"poi_id":pid,"poi_order":number,"poi_name":name,"category":category,"country":country,"province":province,"city":city,"country_slug":slug(country),"province_slug":slug(province),"city_slug":slug(city),"lat":"","lng":"","poi_padre_codigo":poi_padre_codigo.strip()},ensure_ascii=False,indent=4),encoding="utf-8")
 for lang in LANGUAGES:
  ld=poi/lang; x=data.copy(); x["LANG"]=LANG_CODES[lang]
  (ld/TEXT_FILE).write_text(fill(read_template(TEXT_TEMPLATE),x),encoding="utf-8")
  try:m=json.loads(fill(read_template(META_TEMPLATE),x))
  except Exception:m={}
  (ld/META_FILE).write_text(json.dumps(m,ensure_ascii=False,indent=4),encoding="utf-8")
 return poi
def get_poi_padre_codigo(poi):
 ruta=poi/POI_JSON
 if not ruta.exists(): return ""
 try:data=json.loads(ruta.read_text(encoding="utf-8-sig"))
 except Exception:return ""
 return (data.get("poi_padre_codigo") or "").strip()
def set_poi_padre_codigo(poi,poi_padre_codigo):
 """Actualiza (o limpia, con cadena vacía) el campo opcional
 `poi_padre_codigo` de un poi.json ya existente, sin tocar ningún otro
 campo -- mismo mecanismo de persistencia que create_poi(), reutilizado
 para POIs creados antes de M7.4B que todavía no tienen el campo."""
 ruta=poi/POI_JSON
 data=json.loads(ruta.read_text(encoding="utf-8-sig")) if ruta.exists() else {}
 data["poi_padre_codigo"]=poi_padre_codigo.strip()
 ruta.write_text(json.dumps(data,ensure_ascii=False,indent=4),encoding="utf-8")
def find_master_file(poi):
 p=poi/POI_MASTER_FILE
 if p.exists(): return p
 old=sorted(poi.glob("POI_MASTER-*.md"))
 return old[0] if old else None
def _leer_poi_json(poi):
 ruta=poi/POI_JSON
 if not ruta.exists(): return {}
 try:return json.loads(ruta.read_text(encoding="utf-8-sig"))
 except Exception:return {}
def _escribir_poi_json(poi,data):
 (poi/POI_JSON).write_text(json.dumps(data,ensure_ascii=False,indent=4),encoding="utf-8")
def get_poi_geodata(poi):
 """Lee lat/lng de poi.json. Devuelve (latitud, longitud) como floats si
 AMBAS estan presentes y son numericas, o None si falta alguna o el
 campo esta vacio/ausente (nunca se completa con 0.0: un POI en 0,0 real
 se distingue guardando el numero 0, no la cadena vacia "")."""
 data=_leer_poi_json(poi)
 lat=data.get("lat",""); lng=data.get("lng","")
 if lat in ("",None) or lng in ("",None): return None
 try:return (float(lat),float(lng))
 except (TypeError,ValueError):return None
def set_poi_geodata(poi,latitud,longitud):
 """Persiste lat/lng (floats) en poi.json, o los limpia (vuelve a "")
 si se llama con latitud=None/longitud=None. No toca ningun otro campo."""
 data=_leer_poi_json(poi)
 if latitud is None or longitud is None:
  data["lat"]=""; data["lng"]=""
 else:
  data["lat"]=float(latitud); data["lng"]=float(longitud)
 _escribir_poi_json(poi,data)
def get_poi_destino_ref(poi):
 return (_leer_poi_json(poi).get("destino_ref") or "").strip()
def set_poi_destino_ref(poi,destino_ref):
 """Actualiza (o limpia, con cadena vacia) el codigo de destino
 (taxonomia `destinos` de UBIGUIA) asociado a este POI. Omitirlo en el
 poi_package exportado NO borra una asignacion previa en UBIGUIA (misma
 regla que la geodata, ver GeodataPoi/destino_ref reales en
 app/api/v1/schemas/poi_package.py) -- esto solo controla que se
 incluya o no en el paquete que arma este Editor."""
 data=_leer_poi_json(poi)
 data["destino_ref"]=destino_ref.strip()
 _escribir_poi_json(poi,data)
