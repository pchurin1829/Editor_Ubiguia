"""Pruebas de la gestión de imágenes REMOTE_URL en POI_PACKAGE
(Bloque B del cierre de producción, sección 1.4 del plan de cierre).

Cubre el manifiesto (`_research/imagenes.json`), el ensamblador y las
validaciones locales ya existentes (`validador._validar_imagenes`).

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

from motor_investigacion import estados, motor  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import contrato, ensamblador, imagenes  # noqa: E402
from motor_investigacion.poi_package.ensamblador import ReferenciaEtapaInvalidaError  # noqa: E402
from motor_investigacion.poi_package.validador import (  # noqa: E402
    NIVEL_ADVERTENCIA,
    NIVEL_ERROR,
    tiene_errores,
    validar_poi_package,
)


def _conocimiento() -> dict:
    return {
        "poi": {"codigo": "poi-test", "tipo": "PARQUE", "nombre": "POI de prueba"},
        "obras": [{"codigo": "obra-test", "poi_ref": "poi-test", "tipo": "MONUMENTO", "nombre": "Obra de prueba"}],
        "elementos": [], "subelementos": [], "personas": [],
        "simbolos": [], "relaciones": [],
        "fuentes": [{
            "codigo": "fuente-test", "tipo_fuente": "WEB", "titulo": "Fuente de prueba",
            "autor_institucion": "", "url": "https://fuente.test", "referencia": "",
            "fecha": None, "fecha_consulta": "2026-11-28", "calidad": "C", "notas": "",
        }],
        "evidencias": [], "afirmaciones": [], "discrepancias": [],
    }


def _experiencia() -> dict:
    return {"contenidos": [], "juegos_observacion": []}


def _imagen_cruda(**cambios) -> dict:
    base = {
        "codigo": "img-test",
        "entidad_ref": "poi-test",
        "url": "https://upload.wikimedia.org/wikipedia/commons/x/img.jpg",
        "descripcion": "Descripción de prueba",
        "alt": "Alt de prueba",
        "autor": "Autor de prueba",
        "derechos": "CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).",
        "fuente_ref": "fuente-test",
        "orden": 1,
    }
    base.update(cambios)
    return base


def _imagen_normalizada(**cambios) -> dict:
    base = {
        "codigo": "img-test",
        "entidad_ref": "poi-test",
        "asset": {"kind": "REMOTE_URL", "url": "https://upload.wikimedia.org/wikipedia/commons/x/img.jpg"},
        "descripcion": {"es": "Descripción de prueba"},
        "alt": {"es": "Alt de prueba"},
        "autor": "Autor de prueba",
        "derechos": "CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).",
        "fuente_ref": "fuente-test",
        "orden": 1,
    }
    base.update(cambios)
    return base


class PruebasContratoImagenes(unittest.TestCase):
    def test_el_contrato_sigue_exigiendo_remote_url_u_local_upload(self):
        self.assertEqual(contrato._ASSET_REF["properties"]["kind"]["enum"], ["REMOTE_URL", "LOCAL_UPLOAD"])


class PruebasCargarImagenes(unittest.TestCase):
    def test_sin_manifiesto_devuelve_lista_vacia(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(imagenes.cargar_imagenes(Path(tmp)), [])

    def test_lee_manifiesto_y_normaliza(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            (poi_dir / "_research").mkdir()
            (poi_dir / "_research" / "imagenes.json").write_text(
                json.dumps({"imagenes": [_imagen_cruda()]}), encoding="utf-8"
            )
            cargadas = imagenes.cargar_imagenes(poi_dir)
        self.assertEqual(cargadas, [_imagen_normalizada()])

    def test_lista_sin_envoltorio_tambien_funciona(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            (poi_dir / "_research").mkdir()
            (poi_dir / "_research" / "imagenes.json").write_text(
                json.dumps([_imagen_cruda()]), encoding="utf-8"
            )
            cargadas = imagenes.cargar_imagenes(poi_dir)
        self.assertEqual(cargadas, [_imagen_normalizada()])

    def test_codigo_se_autogenera_si_falta(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            (poi_dir / "_research").mkdir()
            cruda = _imagen_cruda()
            del cruda["codigo"]
            (poi_dir / "_research" / "imagenes.json").write_text(
                json.dumps({"imagenes": [cruda]}), encoding="utf-8"
            )
            cargadas = imagenes.cargar_imagenes(poi_dir)
        self.assertTrue(cargadas[0]["codigo"])

    def test_sin_derechos_ni_autor_quedan_vacios_nunca_inventados(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            (poi_dir / "_research").mkdir()
            cruda = _imagen_cruda(derechos="", autor="")
            (poi_dir / "_research" / "imagenes.json").write_text(
                json.dumps({"imagenes": [cruda]}), encoding="utf-8"
            )
            cargadas = imagenes.cargar_imagenes(poi_dir)
        self.assertEqual(cargadas[0]["derechos"], "")
        self.assertEqual(cargadas[0]["autor"], "")

    def test_manifiesto_invalido_lanza_error_claro(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            (poi_dir / "_research").mkdir()
            (poi_dir / "_research" / "imagenes.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(imagenes.ErrorManifiestoImagenes):
                imagenes.cargar_imagenes(poi_dir)

    def test_escribir_y_leer_crudas_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            imagenes.escribir_entradas(poi_dir, [_imagen_cruda()])
            crudas = imagenes.leer_entradas_crudas(poi_dir)
        self.assertEqual(crudas, [_imagen_cruda()])


class PruebasEnsambladorImagenes(unittest.TestCase):
    def test_sin_imagenes_queda_lista_vacia(self):
        paquete = ensamblador.ensamblar_poi_package(_conocimiento(), _experiencia())
        self.assertEqual(paquete["imagenes"], [])

    def test_con_imagenes_las_incluye(self):
        normalizada = _imagen_normalizada()
        paquete = ensamblador.ensamblar_poi_package(
            _conocimiento(), _experiencia(), imagenes=[normalizada],
        )
        self.assertEqual(paquete["imagenes"], [normalizada])

    def test_entidad_ref_inexistente_es_error(self):
        rota = _imagen_normalizada(entidad_ref="no-existe")
        with self.assertRaises(ReferenciaEtapaInvalidaError):
            ensamblador.ensamblar_poi_package(_conocimiento(), _experiencia(), imagenes=[rota])

    def test_fuente_ref_inexistente_es_error(self):
        rota = _imagen_normalizada(fuente_ref="no-existe")
        with self.assertRaises(ReferenciaEtapaInvalidaError):
            ensamblador.ensamblar_poi_package(_conocimiento(), _experiencia(), imagenes=[rota])

    def test_imagen_sin_fuente_ref_es_valida(self):
        """`fuente_ref` es opcional (string vacío) -- una imagen puede
        no tener fuente documentada formalmente asociada."""
        sin_fuente = _imagen_normalizada(fuente_ref="")
        paquete = ensamblador.ensamblar_poi_package(
            _conocimiento(), _experiencia(), imagenes=[sin_fuente],
        )
        self.assertEqual(paquete["imagenes"], [sin_fuente])

    def test_imagen_puede_referenciar_una_obra(self):
        de_obra = _imagen_normalizada(codigo="img-obra", entidad_ref="obra-test")
        paquete = ensamblador.ensamblar_poi_package(
            _conocimiento(), _experiencia(), imagenes=[de_obra],
        )
        self.assertEqual(paquete["imagenes"], [de_obra])


class PruebasValidadorImagenes(unittest.TestCase):
    def _paquete(self, imagenes_lista: list[dict]) -> dict:
        return {
            "schema_version": "1.0",
            "package": {"source_type": "EDITOR", "actor": "test", "generated_at": None},
            "poi": {"codigo": "poi-test", "tipo": "PARQUE", "nombre": "POI de prueba"},
            "obras": [], "elementos": [], "subelementos": [], "personas": [],
            "historias": [], "acontecimientos": [], "simbolos": [], "relaciones": [],
            "fuentes": [], "evidencias": [], "afirmaciones": [], "discrepancias": [],
            "contenidos": [], "imagenes": imagenes_lista, "zonas_imagen": [], "juegos_observacion": [],
        }

    def test_imagen_remote_url_con_derechos_no_produce_errores(self):
        # fuente_ref sin resolver dentro del propio paquete de prueba es
        # ADVERTENCIA (puede ser reutilización real contra UBIGUIA, ver
        # validador._validar_referencias) -- lo que este test garantiza
        # es que una imagen REMOTE_URL con derechos nunca es un ERROR.
        problemas = validar_poi_package(self._paquete([_imagen_normalizada()]))
        self.assertFalse(tiene_errores(problemas))

    def test_local_upload_es_error(self):
        local = _imagen_normalizada()
        local["asset"] = {"kind": "LOCAL_UPLOAD", "url": "", "asset_ref": "x"}
        problemas = validar_poi_package(self._paquete([local]))
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.campo == "asset.kind" for p in problemas))

    def test_sin_url_remota_es_error(self):
        """Una imagen incorporada al proyecto (solo `archivo_local`,
        sin URL real todavía) no debe poder exportarse como publicable
        -- ver docstring de `_validar_imagenes`."""
        sin_url = _imagen_normalizada()
        sin_url["asset"] = {"kind": "REMOTE_URL", "url": ""}
        problemas = validar_poi_package(self._paquete([sin_url]))
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.campo == "asset.url" for p in problemas))

    def test_sin_derechos_es_advertencia_no_error(self):
        sin_derechos = _imagen_normalizada(derechos="")
        problemas = validar_poi_package(self._paquete([sin_derechos]))
        self.assertFalse(tiene_errores(problemas))
        self.assertTrue(any(p.nivel == NIVEL_ADVERTENCIA and p.campo == "derechos" for p in problemas))


class PruebasIntegracionEtapa3Imagenes(unittest.TestCase):
    def test_etapa3_incluye_imagenes_del_manifiesto(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "POI"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({
                "poi_id": "poi-test", "poi_name": "POI de prueba",
                "city": "LA PLATA", "province": "BUENOS AIRES", "country": "ARGENTINA",
            }), encoding="utf-8")

            carpeta = adaptador_poi.ruta_research(poi_dir)
            carpeta.mkdir()
            estados.crear_estado_inicial(carpeta, "POI", "poi-test", "simulado", "modelo")
            (carpeta / "research_knowledge.json").write_text(json.dumps(_conocimiento()), encoding="utf-8")
            (carpeta / "research_experience.json").write_text(json.dumps(_experiencia()), encoding="utf-8")
            (carpeta / "imagenes.json").write_text(
                json.dumps({"imagenes": [_imagen_cruda()]}), encoding="utf-8"
            )

            motor.ejecutar_etapa3_ensamblado(poi_dir)
            paquete = adaptador_poi.leer_poi_package(poi_dir)
            motor.ejecutar_etapa3_ensamblado(poi_dir)
            reprocesado = adaptador_poi.leer_poi_package(poi_dir)

        self.assertEqual(paquete["imagenes"], [_imagen_normalizada()])
        self.assertEqual(reprocesado["imagenes"], paquete["imagenes"])

    def test_etapa3_sin_manifiesto_de_imagenes_no_rompe(self):
        """Compatibilidad con proyectos anteriores a este bloque."""
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "POI"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({
                "poi_id": "poi-test", "poi_name": "POI de prueba",
                "city": "LA PLATA", "province": "BUENOS AIRES", "country": "ARGENTINA",
            }), encoding="utf-8")
            carpeta = adaptador_poi.ruta_research(poi_dir)
            carpeta.mkdir()
            estados.crear_estado_inicial(carpeta, "POI", "poi-test", "simulado", "modelo")
            (carpeta / "research_knowledge.json").write_text(json.dumps(_conocimiento()), encoding="utf-8")
            (carpeta / "research_experience.json").write_text(json.dumps(_experiencia()), encoding="utf-8")

            motor.ejecutar_etapa3_ensamblado(poi_dir)
            paquete = adaptador_poi.leer_poi_package(poi_dir)

        self.assertEqual(paquete["imagenes"], [])


if __name__ == "__main__":
    unittest.main()
