"""Pruebas de `poi.geodata`/`poi.destino_ref` (Bloque A del cierre de
producción POI v1.0, sección 1 del plan de cierre).

Cubre: persistencia en `poi.json` (`poi_manager`), lectura para el
ensamblador (`adaptador.leer_geodata_destino`), fusión determinista en
`ensamblador.ensamblar_poi_package()` (nunca el LLM), validación local
(`validador._validar_geodata_poi`) y la integración completa vía
`motor.ejecutar_etapa3_ensamblado()`.

Ejecutar con:  python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from poi_manager import (  # noqa: E402
    create_poi,
    get_poi_destino_ref,
    get_poi_geodata,
    set_poi_destino_ref,
    set_poi_geodata,
)
from motor_investigacion import estados, motor  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import ensamblador  # noqa: E402
from motor_investigacion.poi_package.validador import (  # noqa: E402
    NIVEL_ERROR,
    tiene_errores,
    validar_poi_package,
)


def _conocimiento(**cambios_poi) -> dict:
    poi = {"codigo": "poi-test", "tipo": "PARQUE", "nombre": "POI de prueba"}
    poi.update(cambios_poi)
    return {
        "poi": poi,
        "obras": [], "elementos": [], "subelementos": [], "personas": [],
        "simbolos": [], "relaciones": [], "fuentes": [], "evidencias": [],
        "afirmaciones": [], "discrepancias": [],
    }


def _experiencia() -> dict:
    return {"contenidos": [], "juegos_observacion": []}


class PruebasPoiManagerGeodata(unittest.TestCase):
    """`get_poi_geodata()`/`set_poi_geodata()`/`get_poi_destino_ref()`/
    `set_poi_destino_ref()` -- persistencia en `poi.json` (UI)."""

    def _poi_nuevo(self, tmp):
        return create_poi(tmp, "ARGENTINA", "BUENOS AIRES", "LA PLATA", "01", "POI de prueba")

    def test_poi_recien_creado_no_tiene_geodata(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = self._poi_nuevo(tmp)
            self.assertIsNone(get_poi_geodata(poi))
            self.assertEqual(get_poi_destino_ref(poi), "")

    def test_set_y_get_geodata_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = self._poi_nuevo(tmp)
            set_poi_geodata(poi, -34.909722, -57.933611)
            self.assertEqual(get_poi_geodata(poi), (-34.909722, -57.933611))

    def test_geodata_cero_cero_no_se_confunde_con_ausencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = self._poi_nuevo(tmp)
            set_poi_geodata(poi, 0.0, 0.0)
            self.assertEqual(get_poi_geodata(poi), (0.0, 0.0))

    def test_limpiar_geodata_con_none_la_deja_ausente(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = self._poi_nuevo(tmp)
            set_poi_geodata(poi, -34.9, -57.9)
            set_poi_geodata(poi, None, None)
            self.assertIsNone(get_poi_geodata(poi))

    def test_set_geodata_no_toca_poi_padre_codigo_ni_otros_campos(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = self._poi_nuevo(tmp)
            datos_antes = json.loads((poi / "poi.json").read_text(encoding="utf-8"))
            set_poi_geodata(poi, -34.9, -57.9)
            datos_despues = json.loads((poi / "poi.json").read_text(encoding="utf-8"))
            for clave in ("poi_id", "poi_name", "country", "province", "city", "poi_padre_codigo"):
                self.assertEqual(datos_antes[clave], datos_despues[clave])

    def test_set_y_get_destino_ref_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = self._poi_nuevo(tmp)
            set_poi_destino_ref(poi, "la-plata")
            self.assertEqual(get_poi_destino_ref(poi), "la-plata")

    def test_limpiar_destino_ref_con_cadena_vacia(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = self._poi_nuevo(tmp)
            set_poi_destino_ref(poi, "la-plata")
            set_poi_destino_ref(poi, "")
            self.assertEqual(get_poi_destino_ref(poi), "")

    def test_poi_json_legado_sin_lat_lng_no_rompe(self):
        """Compatibilidad con proyectos anteriores: un poi.json que ni
        siquiera tiene las claves `lat`/`lng` (creado antes de que
        existieran) debe leerse como "sin geodata", no lanzar excepción."""
        with tempfile.TemporaryDirectory() as tmp:
            poi = Path(tmp) / "01-Legado"
            poi.mkdir()
            (poi / "poi.json").write_text(json.dumps({"poi_id": "x", "poi_name": "Legado"}), encoding="utf-8")
            self.assertIsNone(get_poi_geodata(poi))
            self.assertEqual(get_poi_destino_ref(poi), "")


class PruebasAdaptadorLeerGeodataDestino(unittest.TestCase):
    """`adaptador.leer_geodata_destino()` -- lo que consume `motor.py`
    antes de llamar al ensamblador."""

    def test_sin_poi_json_devuelve_ausente(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "POI"
            poi_dir.mkdir()
            resultado = adaptador_poi.leer_geodata_destino(poi_dir)
            self.assertIsNone(resultado["geodata"])
            self.assertEqual(resultado["destino_ref"], "")

    def test_lee_lo_que_escribio_poi_manager(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = create_poi(tmp, "ARGENTINA", "BUENOS AIRES", "LA PLATA", "01", "POI de prueba")
            set_poi_geodata(poi, -34.909722, -57.933611)
            set_poi_destino_ref(poi, "la-plata")
            resultado = adaptador_poi.leer_geodata_destino(poi)
            self.assertEqual(resultado["geodata"], (-34.909722, -57.933611))
            self.assertEqual(resultado["destino_ref"], "la-plata")

    def test_lat_sin_lng_no_es_geodata_valida(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "POI"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({"lat": -34.9, "lng": ""}), encoding="utf-8")
            resultado = adaptador_poi.leer_geodata_destino(poi_dir)
            self.assertIsNone(resultado["geodata"])

    def test_lat_lng_no_numericos_no_es_geodata_valida(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "POI"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({"lat": "no-numero", "lng": -57.9}), encoding="utf-8")
            resultado = adaptador_poi.leer_geodata_destino(poi_dir)
            self.assertIsNone(resultado["geodata"])


class PruebasEnsambladorFusionGeodata(unittest.TestCase):
    """`ensamblador.ensamblar_poi_package()` -- fusión determinista,
    nunca producida por el LLM."""

    def test_sin_geodata_destino_no_agrega_claves(self):
        paquete = ensamblador.ensamblar_poi_package(_conocimiento(), _experiencia())
        self.assertNotIn("geodata", paquete["poi"])
        self.assertNotIn("destino_ref", paquete["poi"])

    def test_geodata_destino_none_no_agrega_claves(self):
        paquete = ensamblador.ensamblar_poi_package(_conocimiento(), _experiencia(), geodata_destino=None)
        self.assertNotIn("geodata", paquete["poi"])

    def test_con_geodata_y_destino_los_agrega(self):
        paquete = ensamblador.ensamblar_poi_package(
            _conocimiento(), _experiencia(),
            geodata_destino={"geodata": (-34.909722, -57.933611), "destino_ref": "la-plata"},
        )
        self.assertEqual(paquete["poi"]["geodata"], {"latitud": -34.909722, "longitud": -57.933611})
        self.assertEqual(paquete["poi"]["destino_ref"], "la-plata")

    def test_solo_destino_sin_geodata(self):
        paquete = ensamblador.ensamblar_poi_package(
            _conocimiento(), _experiencia(), geodata_destino={"geodata": None, "destino_ref": "la-plata"},
        )
        self.assertNotIn("geodata", paquete["poi"])
        self.assertEqual(paquete["poi"]["destino_ref"], "la-plata")

    def test_no_pisa_codigo_tipo_nombre_del_llm(self):
        paquete = ensamblador.ensamblar_poi_package(
            _conocimiento(codigo="poi-bosque", tipo="PARQUE", nombre="Paseo del Bosque"),
            _experiencia(),
            geodata_destino={"geodata": (-34.9, -57.9), "destino_ref": "la-plata"},
        )
        self.assertEqual(paquete["poi"]["codigo"], "poi-bosque")
        self.assertEqual(paquete["poi"]["tipo"], "PARQUE")
        self.assertEqual(paquete["poi"]["nombre"], "Paseo del Bosque")


class PruebasValidadorGeodata(unittest.TestCase):
    """`validador._validar_geodata_poi()` vía `validar_poi_package()`."""

    def _paquete(self, geodata=None) -> dict:
        datos = {
            "schema_version": "1.0",
            "package": {"source_type": "EDITOR", "actor": "test", "generated_at": None},
            "poi": {"codigo": "poi-test", "tipo": "PARQUE", "nombre": "POI de prueba"},
            "obras": [], "elementos": [], "subelementos": [], "personas": [],
            "historias": [], "acontecimientos": [], "simbolos": [], "relaciones": [],
            "fuentes": [], "evidencias": [], "afirmaciones": [], "discrepancias": [],
            "contenidos": [], "imagenes": [], "zonas_imagen": [], "juegos_observacion": [],
        }
        if geodata is not None:
            datos["poi"]["geodata"] = geodata
        return datos

    def test_sin_geodata_no_produce_errores(self):
        problemas = validar_poi_package(self._paquete())
        self.assertFalse(tiene_errores(problemas))

    def test_geodata_valida_no_produce_errores(self):
        problemas = validar_poi_package(self._paquete({"latitud": -34.9, "longitud": -57.9}))
        self.assertFalse(tiene_errores(problemas))

    def test_geodata_cero_cero_es_valida(self):
        problemas = validar_poi_package(self._paquete({"latitud": 0, "longitud": 0}))
        self.assertFalse(tiene_errores(problemas))

    def test_geodata_parcial_es_error(self):
        problemas = validar_poi_package(self._paquete({"latitud": -34.9, "longitud": None}))
        self.assertTrue(tiene_errores(problemas))
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.campo == "geodata" for p in problemas))

    def test_latitud_fuera_de_rango_es_error(self):
        problemas = validar_poi_package(self._paquete({"latitud": 120, "longitud": -57.9}))
        self.assertTrue(any(p.campo == "geodata.latitud" for p in problemas))

    def test_longitud_fuera_de_rango_es_error(self):
        problemas = validar_poi_package(self._paquete({"latitud": -34.9, "longitud": 200}))
        self.assertTrue(any(p.campo == "geodata.longitud" for p in problemas))

    def test_geodata_no_numerica_es_error(self):
        problemas = validar_poi_package(self._paquete({"latitud": "no-numero", "longitud": -57.9}))
        self.assertTrue(any(p.campo == "geodata.latitud" for p in problemas))


class PruebasIntegracionEtapa3(unittest.TestCase):
    """`motor.ejecutar_etapa3_ensamblado()` de punta a punta, con
    `poi.json` real (mismo criterio que
    `test_poi_package_audios.PruebasIntegracionEtapa3`)."""

    def _preparar(self, tmp, datos_poi_json: dict) -> Path:
        poi_dir = Path(tmp) / "POI"
        poi_dir.mkdir()
        (poi_dir / "poi.json").write_text(json.dumps(datos_poi_json), encoding="utf-8")
        carpeta = adaptador_poi.ruta_research(poi_dir)
        carpeta.mkdir()
        estados.crear_estado_inicial(carpeta, "POI", "poi-test", "simulado", "modelo")
        (carpeta / "research_knowledge.json").write_text(json.dumps(_conocimiento()), encoding="utf-8")
        (carpeta / "research_experience.json").write_text(json.dumps(_experiencia()), encoding="utf-8")
        return poi_dir

    def test_etapa3_incluye_geodata_y_destino_del_poi_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._preparar(tmp, {
                "poi_id": "poi-test", "poi_name": "POI de prueba",
                "city": "LA PLATA", "province": "BUENOS AIRES", "country": "ARGENTINA",
                "lat": -34.909722, "lng": -57.933611, "destino_ref": "la-plata",
            })
            motor.ejecutar_etapa3_ensamblado(poi_dir)
            paquete = adaptador_poi.leer_poi_package(poi_dir)

        self.assertEqual(paquete["poi"]["geodata"], {"latitud": -34.909722, "longitud": -57.933611})
        self.assertEqual(paquete["poi"]["destino_ref"], "la-plata")

    def test_etapa3_sin_lat_lng_en_poi_json_no_agrega_geodata(self):
        """Compatibilidad con proyectos anteriores a este bloque: un
        poi.json sin `lat`/`lng`/`destino_ref` produce un package sin
        esas claves, sin romper el ensamblado."""
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._preparar(tmp, {
                "poi_id": "poi-test", "poi_name": "POI de prueba",
                "city": "LA PLATA", "province": "BUENOS AIRES", "country": "ARGENTINA",
            })
            motor.ejecutar_etapa3_ensamblado(poi_dir)
            paquete = adaptador_poi.leer_poi_package(poi_dir)

        self.assertNotIn("geodata", paquete["poi"])
        self.assertNotIn("destino_ref", paquete["poi"])

    def test_etapa3_reprocesar_es_idempotente(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._preparar(tmp, {
                "poi_id": "poi-test", "poi_name": "POI de prueba",
                "city": "LA PLATA", "province": "BUENOS AIRES", "country": "ARGENTINA",
                "lat": -34.9, "lng": -57.9,
            })
            motor.ejecutar_etapa3_ensamblado(poi_dir)
            primero = adaptador_poi.leer_poi_package(poi_dir)
            motor.ejecutar_etapa3_ensamblado(poi_dir)
            segundo = adaptador_poi.leer_poi_package(poi_dir)

        self.assertEqual(primero["poi"]["geodata"], segundo["poi"]["geodata"])


if __name__ == "__main__":
    unittest.main()
