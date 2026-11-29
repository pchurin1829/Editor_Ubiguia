"""Pruebas del exportador de entrega POI v1.0 (Bloque C del cierre de
producción, `tools/exportar_entrega.py`).

Ejecutar con:  python -m unittest discover -s tests -v
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
TOOLS = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from motor_investigacion import estados, motor  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402

import exportar_entrega  # noqa: E402


def _conocimiento(codigo="poi-test", tipo="PARQUE") -> dict:
    return {
        "poi": {"codigo": codigo, "tipo": tipo, "nombre": "POI de prueba"},
        "obras": [], "elementos": [], "subelementos": [], "personas": [],
        "simbolos": [], "relaciones": [], "fuentes": [], "evidencias": [],
        "afirmaciones": [], "discrepancias": [],
    }


def _experiencia() -> dict:
    return {
        "contenidos": [{
            "codigo": "cont-test", "entidad_ref": "poi-test", "tipo": "PRINCIPAL",
            "titulo": None, "texto": {"es": "Texto de prueba."}, "orden": 0,
            "afirmaciones_ref": [],
        }],
        "juegos_observacion": [],
    }


class _BaseExportacion(unittest.TestCase):
    """Todos los tests de esta suite trabajan sobre un directorio
    temporal propio (`setUp`/`tearDown`, no `with TemporaryDirectory`)
    para que el `poi_dir`/`destino` sigan existiendo durante todo el
    cuerpo del test, sin depender del orden de las aserciones."""

    def setUp(self):
        self._tmp_ctx = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp_ctx.name)

    def tearDown(self):
        self._tmp_ctx.cleanup()

    def _preparar_poi(self, con_audio=False, con_imagen=False, codigo="poi-test") -> Path:
        poi_dir = self.tmp / "POI"
        poi_dir.mkdir()
        (poi_dir / "poi.json").write_text(json.dumps({
            "poi_id": codigo, "poi_name": "POI de prueba",
            "city": "LA PLATA", "province": "BUENOS AIRES", "country": "ARGENTINA",
        }), encoding="utf-8")
        carpeta = adaptador_poi.ruta_research(poi_dir)
        carpeta.mkdir()
        estados.crear_estado_inicial(carpeta, "POI", codigo, "simulado", "modelo")
        (carpeta / "research_knowledge.json").write_text(json.dumps(_conocimiento(codigo)), encoding="utf-8")
        (carpeta / "research_experience.json").write_text(json.dumps(_experiencia()), encoding="utf-8")

        if con_audio:
            (poi_dir / "ESPAÑOL").mkdir()
            (poi_dir / "ESPAÑOL" / "cont-test.mp3").write_bytes(b"contenido-mp3-de-prueba")
            (carpeta / "audios.json").write_text(json.dumps({"audios": [{
                "codigo": "audio-test-es", "contenido_ref": "cont-test", "idioma": "es",
                "tipo_audio": "GENERAL", "orden": 0, "duracion_seg": 42,
                "archivo_local": "ESPAÑOL/cont-test.mp3", "archivo": "/uploads/poi-audios/audio-test-es.mp3",
                "mime": "audio/mpeg", "origen": "HUMANO",
            }]}), encoding="utf-8")

        if con_imagen:
            (poi_dir / "imagenes").mkdir()
            (poi_dir / "imagenes" / "foto.jpg").write_bytes(b"contenido-jpg-de-prueba")
            (carpeta / "imagenes.json").write_text(json.dumps({"imagenes": [{
                "codigo": "img-test", "entidad_ref": codigo, "archivo_local": "imagenes/foto.jpg",
                "url": "", "descripcion": "Foto de prueba", "alt": "Foto de prueba",
                "autor": "Autor de prueba", "derechos": "CC BY-SA 4.0.", "fuente_ref": "", "orden": 1,
            }]}), encoding="utf-8")

        motor.ejecutar_etapa3_ensamblado(poi_dir)
        return poi_dir


class PruebasExportacionCompleta(_BaseExportacion):
    def test_exporta_poi_con_audio_e_imagen_locales(self):
        poi_dir = self._preparar_poi(con_audio=True, con_imagen=True)
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")

        self.assertEqual(resumen.poi_codigo, "poi-test")
        self.assertTrue((resumen.carpeta_salida / "poi_packages" / "poi-test.json").is_file())
        self.assertTrue((resumen.carpeta_salida / "audios" / "audio-test-es.mp3").is_file())
        self.assertTrue((resumen.carpeta_salida / "imagenes" / "img-test.jpg").is_file())
        self.assertTrue((resumen.carpeta_salida / "MANIFEST.json").is_file())
        self.assertTrue((resumen.carpeta_salida / "README.md").is_file())
        self.assertTrue((resumen.carpeta_salida / "ATRIBUCIONES.md").is_file())
        # La imagen de este fixture tiene archivo local pero todavía sin
        # URL remota real -- se bundlea igual (advertencia, no bloqueo).
        self.assertTrue(any("asset.url" in a for a in resumen.advertencias))
        self.assertTrue(resumen.zip_path.is_file())

    def test_manifest_tiene_hashes_correctos(self):
        poi_dir = self._preparar_poi(con_audio=True)
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida", generar_zip=False)
        manifest = json.loads((resumen.carpeta_salida / "MANIFEST.json").read_text(encoding="utf-8"))

        for rel, info in manifest["archivos"].items():
            ruta = resumen.carpeta_salida / rel
            self.assertTrue(ruta.is_file())
            self.assertEqual(ruta.stat().st_size, info["size"])
            self.assertEqual(hashlib.sha256(ruta.read_bytes()).hexdigest(), info["sha256"])

    def test_zip_contiene_todos_los_archivos_del_manifiesto(self):
        poi_dir = self._preparar_poi(con_audio=True, con_imagen=True)
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")

        with ZipFile(resumen.zip_path) as z:
            self.assertIsNone(z.testzip())
            nombres = set(z.namelist())
        for rel in resumen.archivos:
            self.assertIn(rel, nombres)
        self.assertIn("README.md", nombres)
        self.assertIn("MANIFEST.json", nombres)
        self.assertIn("ATRIBUCIONES.md", nombres)

    def test_poi_sencillo_sin_audio_ni_imagen_exporta_igual(self):
        """No se bloquea la exportación de un POI válido por no tener
        recursos opcionales -- criterio explícito del Bloque C."""
        poi_dir = self._preparar_poi()
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")

        self.assertEqual(resumen.advertencias, [])
        self.assertFalse((resumen.carpeta_salida / "audios").exists())
        self.assertFalse((resumen.carpeta_salida / "imagenes").exists())

    def test_no_incluye_recorrido_json(self):
        """El exportador es por-POI, nunca por-recorrido."""
        poi_dir = self._preparar_poi()
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")
        self.assertFalse((resumen.carpeta_salida / "recorrido.json").exists())

    def test_no_incluye_credenciales_ni_env(self):
        poi_dir = self._preparar_poi()
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")
        nombres = {p.name.lower() for p in resumen.carpeta_salida.rglob("*") if p.is_file()}
        self.assertFalse(any(".env" in n or n.endswith(".db") for n in nombres))

    def test_conserva_los_20_campos_del_contrato(self):
        poi_dir = self._preparar_poi()
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida", generar_zip=False)
        paquete = json.loads((resumen.carpeta_salida / "poi_packages" / "poi-test.json").read_text(encoding="utf-8"))

        esperados = {
            "schema_version", "package", "poi", "obras", "elementos", "subelementos",
            "personas", "historias", "acontecimientos", "simbolos", "relaciones",
            "fuentes", "evidencias", "afirmaciones", "discrepancias", "contenidos",
            "imagenes", "zonas_imagen", "juegos_observacion",
        }
        self.assertTrue(esperados.issubset(set(paquete.keys())))


class PruebasAdvertenciasNoBloqueantes(_BaseExportacion):
    def test_audio_sin_archivo_local_es_advertencia_no_error(self):
        poi_dir = self._preparar_poi(con_audio=True)
        # Borrar el MP3 físico después de ensamblar -- simula un
        # manifiesto que referencia un archivo que ya no está.
        (poi_dir / "ESPAÑOL" / "cont-test.mp3").unlink()
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")

        self.assertFalse((resumen.carpeta_salida / "audios" / "audio-test-es.mp3").exists())
        self.assertTrue(any("audio-test-es" in a for a in resumen.advertencias))
        self.assertTrue((resumen.carpeta_salida / "MANIFEST.json").is_file())  # exportó igual

    def test_imagen_solo_url_remota_es_advertencia_no_error(self):
        poi_dir = self._preparar_poi()
        carpeta = adaptador_poi.ruta_research(poi_dir)
        (carpeta / "imagenes.json").write_text(json.dumps({"imagenes": [{
            "codigo": "img-remota", "entidad_ref": "poi-test",
            "url": "https://upload.wikimedia.org/wikipedia/commons/x/foto.jpg",
            "descripcion": "", "alt": "", "autor": "Autor X", "derechos": "CC BY-SA 4.0.",
            "fuente_ref": "", "orden": 1,
        }]}), encoding="utf-8")
        motor.ejecutar_etapa3_ensamblado(poi_dir)
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")

        self.assertFalse((resumen.carpeta_salida / "imagenes").exists())
        self.assertTrue(any("img-remota" in a for a in resumen.advertencias))

    def test_archivo_local_con_path_traversal_se_ignora(self):
        poi_dir = self._preparar_poi()
        carpeta = adaptador_poi.ruta_research(poi_dir)
        (carpeta / "imagenes.json").write_text(json.dumps({"imagenes": [{
            "codigo": "img-malicioso", "entidad_ref": "poi-test",
            "archivo_local": "../../fuera_del_poi.jpg", "url": "",
            "descripcion": "", "alt": "", "autor": "", "derechos": "", "fuente_ref": "", "orden": 1,
        }]}), encoding="utf-8")
        motor.ejecutar_etapa3_ensamblado(poi_dir)
        resumen = exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")

        self.assertFalse((resumen.carpeta_salida / "imagenes").exists())
        self.assertTrue(any("img-malicioso" in a for a in resumen.advertencias))


class PruebasBloqueos(_BaseExportacion):
    def test_sin_poi_package_lanza_error_claro(self):
        poi_dir = self.tmp / "POI"
        poi_dir.mkdir()
        with self.assertRaises(exportar_entrega.ErrorExportacion):
            exportar_entrega.exportar_poi(poi_dir, self.tmp / "salida")

    def test_no_sobrescribe_destino_existente_sin_forzar(self):
        poi_dir = self._preparar_poi()
        destino = self.tmp / "salida"
        exportar_entrega.exportar_poi(poi_dir, destino)
        with self.assertRaises(exportar_entrega.ErrorExportacion):
            exportar_entrega.exportar_poi(poi_dir, destino)

    def test_forzar_permite_sobrescribir(self):
        poi_dir = self._preparar_poi()
        destino = self.tmp / "salida"
        exportar_entrega.exportar_poi(poi_dir, destino)
        resumen = exportar_entrega.exportar_poi(poi_dir, destino, forzar=True)
        self.assertTrue(resumen.carpeta_salida.is_dir())

    def test_error_estructural_bloqueante_no_escribe_nada(self):
        poi_dir = self._preparar_poi()
        # Corromper el package ya ensamblado con un error real
        # (LOCAL_UPLOAD, que el backend rechaza -- a diferencia de
        # 'asset.url' vacío, esto SÍ debe bloquear la exportación).
        ruta_pkg = adaptador_poi.ruta_poi_package(poi_dir)
        paquete = json.loads(ruta_pkg.read_text(encoding="utf-8"))
        paquete["imagenes"] = [{
            "codigo": "img-rota", "entidad_ref": "poi-test",
            "asset": {"kind": "LOCAL_UPLOAD", "url": "", "asset_ref": "x"},
            "descripcion": {"es": ""}, "alt": {"es": ""}, "autor": "", "derechos": "",
            "fuente_ref": "", "orden": 1,
        }]
        ruta_pkg.write_text(json.dumps(paquete), encoding="utf-8")

        destino = self.tmp / "salida"
        with self.assertRaises(exportar_entrega.ErrorExportacion):
            exportar_entrega.exportar_poi(poi_dir, destino)
        self.assertFalse(destino.exists())


if __name__ == "__main__":
    unittest.main()
