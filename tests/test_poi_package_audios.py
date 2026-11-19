"""Pruebas de la integración de audios MP3 en POI_PACKAGE.

Cubre el contrato local (`audios`), el módulo que lee
`_research/audios.json` + convención de nombres, el ensamblador y las
validaciones locales que replican los CHECK del backend (OCT-3A).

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
from motor_investigacion.poi_package import audios, contrato, ensamblador  # noqa: E402
from motor_investigacion.poi_package.validador import (  # noqa: E402
    NIVEL_ERROR,
    tiene_errores,
    validar_poi_package,
)


def _conocimiento() -> dict:
    return {
        "poi": {"codigo": "poi-test", "tipo": "CEMENTERIO", "nombre": "POI de prueba"},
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


def _audio(**cambios) -> dict:
    base = {
        "codigo": "audio-cont-test-es",
        "contenido_ref": "cont-test",
        "idioma": "es",
        "tipo_audio": "GENERAL",
        "orden": 0,
        "archivo": "/uploads/poi-audios/test.mp3",
        "duracion_seg": 42,
        "mime": "audio/mpeg",
        "origen": "HUMANO",
    }
    base.update(cambios)
    return base


class PruebasContratoAudio(unittest.TestCase):
    def test_el_contrato_incluye_audios_y_sus_enums(self):
        self.assertIn("audios", contrato.ESQUEMA_POI_PACKAGE["properties"])
        self.assertIn("audios", contrato.COLECCIONES_TABLA_PROPIA)
        self.assertEqual(contrato.TIPOS_AUDIO_VALIDOS, ("GENERAL", "COMPLEMENTARIO"))
        self.assertEqual(contrato.IDIOMAS_AUDIO_VALIDOS, ("es", "en", "pt"))
        self.assertEqual(contrato.ORIGENES_AUDIO_VALIDOS, ("EDITOR_TTS", "IA_TTS", "HUMANO"))
        self.assertEqual(contrato.MIMES_AUDIO_VALIDOS, ("audio/mpeg",))


class PruebasEnsambladorAudio(unittest.TestCase):
    def test_sin_audios_no_agrega_la_coleccion(self):
        paquete = ensamblador.ensamblar_poi_package(_conocimiento(), _experiencia())
        self.assertNotIn("audios", paquete)

    def test_con_audios_agrega_la_coleccion(self):
        paquete = ensamblador.ensamblar_poi_package(_conocimiento(), _experiencia(), [_audio()])
        self.assertEqual(paquete["audios"], [_audio()])

    def test_rechaza_audio_con_contenido_inexistente(self):
        with self.assertRaises(ensamblador.ReferenciaEtapaInvalidaError):
            ensamblador.ensamblar_poi_package(
                _conocimiento(), _experiencia(), [_audio(contenido_ref="cont-inexistente")]
            )


class PruebasValidadorAudio(unittest.TestCase):
    def _paquete(self, audio=None) -> dict:
        paquete = ensamblador.ensamblar_poi_package(
            _conocimiento(), _experiencia(), [_audio()] if audio is not None else None
        )
        if audio is not None:
            paquete["audios"] = [audio]
        return paquete

    def test_package_sin_audios_sigue_siendo_valido(self):
        problemas = validar_poi_package(self._paquete())
        self.assertFalse(tiene_errores(problemas))

    def test_audio_valido_no_produce_errores(self):
        problemas = validar_poi_package(self._paquete(_audio()))
        self.assertFalse(tiene_errores(problemas), [p for p in problemas if p.nivel == NIVEL_ERROR])

    def test_contenido_ref_inexistente_es_error(self):
        problemas = validar_poi_package(self._paquete(_audio(contenido_ref="cont-inexistente")))
        self.assertTrue(tiene_errores(problemas))

    def test_archivo_local_no_servible_es_error(self):
        problemas = validar_poi_package(self._paquete(_audio(archivo="C:\\audios\\test.mp3")))
        self.assertTrue(tiene_errores(problemas))

    def test_archivo_vacio_es_error(self):
        problemas = validar_poi_package(self._paquete(_audio(archivo="")))
        self.assertTrue(tiene_errores(problemas))

    def test_duracion_invalida_es_error(self):
        problemas = validar_poi_package(self._paquete(_audio(duracion_seg=0)))
        self.assertTrue(tiene_errores(problemas))

    def test_general_con_orden_distinto_de_cero_es_error(self):
        problemas = validar_poi_package(self._paquete(_audio(orden=1)))
        self.assertTrue(tiene_errores(problemas))

    def test_dos_generales_por_contenido_e_idioma_es_error(self):
        paquete = self._paquete(_audio())
        paquete["audios"].append(_audio(codigo="audio-cont-test-es-2"))
        problemas = validar_poi_package(paquete)
        self.assertTrue(tiene_errores(problemas))

    def test_orden_repetido_por_contenido_e_idioma_es_error(self):
        paquete = self._paquete(_audio())
        paquete["audios"].append(_audio(
            codigo="audio-cont-test-es-complementario", tipo_audio="COMPLEMENTARIO", orden=0
        ))
        problemas = validar_poi_package(paquete)
        self.assertTrue(tiene_errores(problemas))

    def test_idioma_invalido_es_error(self):
        problemas = validar_poi_package(self._paquete(_audio(idioma="fr")))
        self.assertTrue(tiene_errores(problemas))

    def test_mime_invalido_es_error(self):
        problemas = validar_poi_package(self._paquete(_audio(mime="audio/ogg")))
        self.assertTrue(tiene_errores(problemas))

    def test_codigo_duplicado_es_error(self):
        paquete = self._paquete(_audio())
        paquete["audios"].append(_audio(tipo_audio="COMPLEMENTARIO", orden=1))
        problemas = validar_poi_package(paquete)
        self.assertTrue(tiene_errores(problemas))


class PruebasModuloAudios(unittest.TestCase):
    def test_sin_manifiesto_devuelve_lista_vacia(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(audios.cargar_audios(Path(tmp)), [])

    def test_lee_manifiesto_y_completa_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            (poi_dir / "_research").mkdir()
            (poi_dir / "_research" / "audios.json").write_text(json.dumps({
                "audios": [{"contenido_ref": "cont-test", "duracion_seg": 42}]
            }), encoding="utf-8")

            cargados = audios.cargar_audios(poi_dir)

        self.assertEqual(cargados, [_audio(
            codigo="audio-cont-test-es", archivo="", origen="HUMANO", tipo_audio="GENERAL"
        )])

    def test_usa_convencion_de_nombres_y_url_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            (poi_dir / "_research").mkdir()
            (poi_dir / "ESPAÑOL").mkdir()
            (poi_dir / "ESPAÑOL" / "cont-test.mp3").write_bytes(b"mp3")
            (poi_dir / "_research" / "audios.json").write_text(json.dumps({
                "audios": [{"contenido_ref": "cont-test", "duracion_seg": 42}]
            }), encoding="utf-8")

            cargados = audios.cargar_audios(poi_dir, url_base="https://cdn.test/audios")

        self.assertEqual(cargados[0]["archivo"], "https://cdn.test/audios/ESPAÑOL/cont-test.mp3")

    def test_manifiesto_invalido_lanza_error_claro(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp)
            (poi_dir / "_research").mkdir()
            (poi_dir / "_research" / "audios.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(audios.ErrorManifiestoAudios):
                audios.cargar_audios(poi_dir)


class PruebasMotorAudio(unittest.TestCase):
    def test_etapa3_incluye_audios_del_manifiesto(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "POI"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({
                "poi_id": "poi-test", "poi_name": "POI de prueba",
                "city": "LA PLATA", "province": "BUENOS AIRES",
                "country": "ARGENTINA", "category": "Prueba",
            }), encoding="utf-8")

            carpeta = adaptador_poi.ruta_research(poi_dir)
            carpeta.mkdir()
            estados.crear_estado_inicial(carpeta, "POI", "poi-test", "simulado", "modelo")
            (carpeta / "research_knowledge.json").write_text(
                json.dumps(_conocimiento()), encoding="utf-8"
            )
            (carpeta / "research_experience.json").write_text(
                json.dumps(_experiencia()), encoding="utf-8"
            )
            (carpeta / "audios.json").write_text(
                json.dumps({"audios": [_audio()]}), encoding="utf-8"
            )

            motor.ejecutar_etapa3_ensamblado(poi_dir)
            paquete = adaptador_poi.leer_poi_package(poi_dir)
            estado = motor.ejecutar_etapa3_ensamblado(poi_dir)
            reprocesado = adaptador_poi.leer_poi_package(poi_dir)

        self.assertEqual(estado["state"], estados.EN_REVISION)
        self.assertEqual(paquete["audios"], [_audio()])
        self.assertEqual(reprocesado["audios"], paquete["audios"])


if __name__ == "__main__":
    unittest.main()
