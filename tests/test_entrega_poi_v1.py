"""Entrega POI v1.0 desde la interfaz (VIS-16): sincronización de
multimedia con el poi_package y exportación estricta (importable).

Sin red ni proveedores externos: todo sobre directorios temporales.
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

RAIZ = Path(__file__).resolve().parents[1]
for p in (RAIZ / "src", RAIZ / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from motor_investigacion import estados, motor  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import ediciones_manuales, multimedia  # noqa: E402

import exportar_entrega  # noqa: E402

URL_IMG = "https://upload.wikimedia.org/wikipedia/commons/1/1c/Lagodelbosque.jpg"


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.poi = self.tmp / "POI"
        self.poi.mkdir()
        (self.poi / "poi.json").write_text(json.dumps({"poi_id": "poi-t", "poi_name": "POI T"}), encoding="utf-8")
        carpeta = adaptador_poi.ruta_research(self.poi)
        carpeta.mkdir()
        estados.crear_estado_inicial(carpeta, "POI", "poi-t", "simulado", "modelo")
        (carpeta / "research_knowledge.json").write_text(json.dumps({
            "poi": {"codigo": "poi-t", "tipo": "PARQUE", "nombre": "POI T"},
            "obras": [], "elementos": [], "subelementos": [], "personas": [], "simbolos": [],
            "relaciones": [], "fuentes": [], "evidencias": [], "afirmaciones": [], "discrepancias": [],
        }), encoding="utf-8")
        (carpeta / "research_experience.json").write_text(json.dumps({"contenidos": [{
            "codigo": "cont-t", "entidad_ref": "poi-t", "tipo": "PRINCIPAL", "titulo": None,
            "texto": {"es": "Texto original."}, "orden": 0, "afirmaciones_ref": [],
        }], "juegos_observacion": []}), encoding="utf-8")
        motor.ejecutar_etapa3_ensamblado(self.poi)
        self.carpeta = carpeta

    def tearDown(self):
        self._tmp.cleanup()

    def _manifiestos(self, url_img=URL_IMG, archivo_audio="/uploads/poi-audios/audio-t-es.mp3", con_mp3=True):
        (self.poi / "imagenes").mkdir(exist_ok=True)
        (self.poi / "imagenes" / "foto.jpg").write_bytes(b"jpg-de-prueba")
        (self.carpeta / "imagenes.json").write_text(json.dumps({"imagenes": [{
            "codigo": "img-t", "entidad_ref": "poi-t", "archivo_local": "imagenes/foto.jpg", "url": url_img,
            "descripcion": "Foto", "alt": "Foto", "autor": "Autor", "derechos": "CC BY-SA 4.0", "fuente_ref": "",
            "orden": 1,
        }]}), encoding="utf-8")
        audio_dir = self.poi / "ESPAÑOL" / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
        if con_mp3:
            (audio_dir / "audio-t-es.mp3").write_bytes(b"mp3-de-prueba")
        (self.carpeta / "audios.json").write_text(json.dumps({"audios": [{
            "codigo": "audio-t-es", "contenido_ref": "cont-t", "idioma": "es", "tipo_audio": "GENERAL",
            "orden": 0, "duracion_seg": 42, "archivo_local": "ESPAÑOL/audio/audio-t-es.mp3",
            "archivo": archivo_audio, "mime": "audio/mpeg", "origen": "HUMANO",
        }]}), encoding="utf-8")


class PruebasSincronizacion(_Base):
    def test_refleja_manifiestos_sin_tocar_ediciones_manuales(self):
        ediciones_manuales.aplicar_edicion_contenido(self.poi, "cont-t", texto="Texto editado a mano.")
        self._manifiestos()
        resultado = multimedia.sincronizar_multimedia(self.poi)
        paquete = adaptador_poi.leer_poi_package(self.poi)
        self.assertEqual(resultado, {"imagenes": 1, "audios": 1})
        self.assertEqual(paquete["contenidos"][0]["texto"], {"es": "Texto editado a mano."})
        self.assertEqual(paquete["imagenes"][0]["asset"]["url"], URL_IMG)
        self.assertEqual(paquete["audios"][0]["archivo"], "/uploads/poi-audios/audio-t-es.mp3")

    def test_sin_manifiesto_la_coleccion_queda_intacta(self):
        resultado = multimedia.sincronizar_multimedia(self.poi)
        self.assertEqual(resultado, {"imagenes": None, "audios": None})
        self.assertEqual(adaptador_poi.leer_poi_package(self.poi)["imagenes"], [])

    def test_refleja_ubicacion_de_poi_json_y_la_quita_si_se_borra(self):
        from poi_manager import set_poi_destino_ref, set_poi_geodata
        set_poi_geodata(self.poi, -34.909722, -57.933611)
        set_poi_destino_ref(self.poi, "destino.argentina.buenos-aires.la-plata")
        self.assertFalse(multimedia.ubicacion_sincronizada(self.poi, adaptador_poi.leer_poi_package(self.poi)))
        multimedia.sincronizar_multimedia(self.poi)
        poi = adaptador_poi.leer_poi_package(self.poi)["poi"]
        self.assertEqual(poi["geodata"], {"latitud": -34.909722, "longitud": -57.933611})
        self.assertEqual(poi["destino_ref"], "destino.argentina.buenos-aires.la-plata")
        self.assertTrue(multimedia.ubicacion_sincronizada(self.poi, adaptador_poi.leer_poi_package(self.poi)))
        set_poi_geodata(self.poi, None, None)
        set_poi_destino_ref(self.poi, "")
        multimedia.sincronizar_multimedia(self.poi)
        poi = adaptador_poi.leer_poi_package(self.poi)["poi"]
        self.assertNotIn("geodata", poi)
        self.assertNotIn("destino_ref", poi)

    def test_imagen_sin_fuente_se_exporta_con_fuente_ref_null(self):
        """Contrato real de UBIGUIA: `fuente_ref: Optional[str] = None`;
        un "" se resuelve como código y la importación falla."""
        self._manifiestos()
        multimedia.sincronizar_multimedia(self.poi)
        self.assertIsNone(adaptador_poi.leer_poi_package(self.poi)["imagenes"][0]["fuente_ref"])

    def test_sin_package_lanza_error(self):
        vacio = self.tmp / "VACIO"
        vacio.mkdir()
        with self.assertRaises(multimedia.ErrorSincronizacionMultimedia):
            multimedia.sincronizar_multimedia(vacio)


class PruebasEntregaEstricta(_Base):
    def _exportar(self, **kw):
        multimedia.sincronizar_multimedia(self.poi)
        return exportar_entrega.exportar_poi(self.poi, self.tmp / "salida", estricto=True, **kw)

    def test_poi_valido_genera_entrega_importable_completa(self):
        self._manifiestos()
        r = self._exportar()
        self.assertTrue(r.importable)
        base = r.carpeta_salida
        paquete = json.loads((base / "poi_packages" / "poi-t.json").read_text(encoding="utf-8"))
        self.assertEqual(list(paquete)[:20], list(exportar_entrega.CAMPOS_POI_PACKAGE))
        manifest = json.loads((base / "MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["estado"], "LISTA_PARA_IMPORTAR")
        self.assertEqual(manifest["campos_poi_package"], 20)
        for doc in ("README.md", "ATRIBUCIONES.md", "INSTRUCCIONES_IMPORTACION.md", "INFORME_VALIDACION.md",
                    "audios/audio-t-es.mp3", "imagenes/img-t.jpg"):
            self.assertIn(doc, manifest["archivos"])
        # Correspondencia exacta MANIFEST <-> archivos (tamaño y SHA-256), sin huérfanos.
        en_disco = {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()} - {"MANIFEST.json"}
        self.assertEqual(en_disco, set(manifest["archivos"]))
        for rel, info in manifest["archivos"].items():
            datos = (base / rel).read_bytes()
            self.assertEqual(len(datos), info["size"])
            self.assertEqual(hashlib.sha256(datos).hexdigest(), info["sha256"])
        with ZipFile(r.zip_path) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()), en_disco | {"MANIFEST.json"})

    def test_imagen_sin_url_remota_bloquea_y_no_escribe_nada(self):
        self._manifiestos(url_img="")
        with self.assertRaises(exportar_entrega.ErrorExportacion) as ctx:
            self._exportar()
        self.assertTrue(any("asset.url" in m for m in ctx.exception.motivos))
        self.assertFalse((self.tmp / "salida").exists())

    def test_audio_con_ruta_local_bloquea(self):
        self._manifiestos(archivo_audio="")
        with self.assertRaises(exportar_entrega.ErrorExportacion) as ctx:
            self._exportar()
        self.assertTrue(any("audios" in m and "archivo" in m for m in ctx.exception.motivos))

    def test_audio_uploads_sin_mp3_local_bloquea(self):
        self._manifiestos(con_mp3=False)
        with self.assertRaises(exportar_entrega.ErrorExportacion) as ctx:
            self._exportar()
        self.assertTrue(any("MP3 local" in m for m in ctx.exception.motivos))

    def test_audio_uploads_con_nombre_distinto_al_de_instalacion_bloquea(self):
        self._manifiestos(archivo_audio="/uploads/poi-audios/otro-nombre.mp3")
        with self.assertRaises(exportar_entrega.ErrorExportacion) as ctx:
            self._exportar()
        self.assertTrue(any("ruta de instalación" in m for m in ctx.exception.motivos))

    def test_modo_no_estricto_marca_borrador_no_importable(self):
        self._manifiestos(url_img="")
        multimedia.sincronizar_multimedia(self.poi)
        r = exportar_entrega.exportar_poi(self.poi, self.tmp / "borrador")
        self.assertFalse(r.importable)
        manifest = json.loads((r.carpeta_salida / "MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["estado"], "BORRADOR_NO_IMPORTABLE")
        self.assertIn("BORRADOR NO IMPORTABLE", (r.carpeta_salida / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
