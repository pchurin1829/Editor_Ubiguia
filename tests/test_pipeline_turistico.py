"""Pruebas del pipeline turístico de 3 etapas (M7.2A2).

Cubre: ensamblado correcto, referencias entre etapas (aceptadas y
rechazadas), códigos estables, claim sin evidencia rechazado (a nivel
`validador.py`, ya cubierto en detalle por `test_poi_package_validador.py`
-- acá se confirma que también aplica al resultado ensamblado),
contenido/juego con referencia inexistente rechazado por el
ensamblador, juego sin zonas permitido, POI sin juegos permitido, POI
sin Saber Más permitido, reintentar ETAPA 2 sin repetir ETAPA 1,
guardar/reabrir resultados, package final válido, y el golden case
Sarmiento adaptado a este pipeline (investigación + experiencia ->
ensamblador, sin aumentar su contenido).

Usa el proveedor simulado (`ProveedorEtapasSimulado`) -- ninguna
prueba de este archivo llama a la API real de Anthropic.

Ejecutar con:  python -m unittest discover -s tests -v
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from motor_investigacion import estados  # noqa: E402
from motor_investigacion import motor  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import ensamblador  # noqa: E402
from motor_investigacion.poi_package.validador import tiene_errores, validar_poi_package  # noqa: E402
from motor_investigacion.proveedor_etapas_simulado import ProveedorEtapasSimulado  # noqa: E402

from test_poi_package_golden_case import _paquete_poi_sarmiento  # noqa: E402


def _crear_poi_de_prueba(base_dir: Path, nombre: str = "TEST-POI") -> Path:
    poi_dir = base_dir / nombre
    poi_dir.mkdir(parents=True, exist_ok=True)
    (poi_dir / "poi.json").write_text(json.dumps({
        "poi_id": "poi-test-001", "poi_name": "POI de Prueba", "city": "LA PLATA",
        "province": "BUENOS AIRES", "country": "ARGENTINA", "category": "Prueba",
    }), encoding="utf-8")
    return poi_dir


# ===========================================================================
# Golden case Sarmiento adaptado al pipeline (M7.2A2 sección 15): el
# mismo contenido real de `_paquete_poi_sarmiento()` (M7.2A), partido
# en lo que produciría ETAPA 1 (conocimiento) y lo que produciría
# ETAPA 2 (experiencia). No se agrega ni un dato nuevo.
# ===========================================================================

def _conocimiento_sarmiento() -> dict:
    paquete = _paquete_poi_sarmiento()
    return {
        "poi": paquete["poi"],
        "obras": paquete["obras"],
        "elementos": paquete["elementos"],
        "subelementos": paquete["subelementos"],
        "personas": paquete["personas"],
        "simbolos": paquete["simbolos"],
        "relaciones": paquete["relaciones"],
        "fuentes": paquete["fuentes"],
        "evidencias": paquete["evidencias"],
        "afirmaciones": paquete["afirmaciones"],
        "discrepancias": paquete["discrepancias"],
    }


def _experiencia_sarmiento() -> dict:
    paquete = _paquete_poi_sarmiento()
    return {
        "contenidos": paquete["contenidos"],
        "juegos_observacion": paquete["juegos_observacion"],
    }


class PruebasGoldenCaseSarmientoPipeline(unittest.TestCase):
    def test_ensamblado_reproduce_exactamente_el_package_original(self):
        """No aumentar artificialmente el contenido de Sarmiento
        (M7.2A2 sección 15): ensamblar conocimiento+experiencia debe
        dar EXACTAMENTE el mismo poi_package que M7.2A construía a
        mano de una sola vez -- salvo `package.generated_at`, que el
        ensamblador siempre estampa con la hora real (M7.2B)."""
        ensamblado = ensamblador.ensamblar_poi_package(_conocimiento_sarmiento(), _experiencia_sarmiento())
        original = _paquete_poi_sarmiento()
        # `package` (metadata del envío) lo genera siempre el
        # ensamblador con la hora/actor reales -- no es parte del
        # "contenido" de Sarmiento que este test protege.
        ensamblado["package"] = original["package"]
        self.assertEqual(ensamblado, original)

    def test_package_ensamblado_no_produce_errores(self):
        ensamblado = ensamblador.ensamblar_poi_package(_conocimiento_sarmiento(), _experiencia_sarmiento())
        problemas = validar_poi_package(ensamblado)
        self.assertFalse(tiene_errores(problemas), [p for p in problemas if p.nivel == "ERROR"])


# ===========================================================================
# Ensamblado: correcto, referencias entre etapas, códigos estables.
# ===========================================================================

class PruebasEnsamblador(unittest.TestCase):
    def _conocimiento_minimo(self) -> dict:
        return {
            "poi": {"codigo": "poi-x", "tipo": "CEMENTERIO", "nombre": "POI X"},
            "obras": [{"codigo": "obra-x", "poi_ref": "poi-x", "tipo": "TUMBA", "nombre": "Obra X"}],
            "elementos": [], "subelementos": [], "personas": [], "simbolos": [], "relaciones": [],
            "fuentes": [{"codigo": "fuente-x", "tipo_fuente": "WEB", "titulo": "F", "autor_institucion": "",
                         "url": "", "referencia": "", "fecha": None, "fecha_consulta": "", "calidad": "D", "notas": ""}],
            "evidencias": [{"codigo": "evidencia-x", "fuente_ref": "fuente-x", "tipo": "OTRO",
                             "detalle": "d", "ubicacion_en_fuente": ""}],
            "afirmaciones": [{"codigo": "afirmacion-x", "entidad_ref": "obra-x", "tipo": "OBSERVACION",
                               "texto": "t", "certeza": "ALTA",
                               "evidencias": [{"evidencia_ref": "evidencia-x", "stance": "APOYA"}]}],
            "discrepancias": [],
        }

    def test_ensamblado_correcto_produce_17_colecciones(self):
        experiencia = {"contenidos": [], "juegos_observacion": []}
        paquete = ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)
        colecciones_esperadas = {
            "poi", "obras", "elementos", "subelementos", "personas", "historias", "acontecimientos",
            "simbolos", "relaciones", "fuentes", "evidencias", "afirmaciones", "discrepancias",
            "contenidos", "imagenes", "zonas_imagen", "juegos_observacion",
        }
        self.assertEqual(set(paquete.keys()) - {"schema_version", "package"}, colecciones_esperadas)
        self.assertEqual(paquete["historias"], [])
        self.assertEqual(paquete["acontecimientos"], [])
        self.assertEqual(paquete["imagenes"], [])
        self.assertEqual(paquete["zonas_imagen"], [])

    def test_referencia_valida_entre_etapas_se_acepta(self):
        experiencia = {
            "contenidos": [{
                "codigo": "contenido-x", "entidad_ref": "obra-x", "tipo": "PRINCIPAL",
                "titulo": None, "texto": {"es": "Texto."}, "orden": 0, "afirmaciones_ref": ["afirmacion-x"],
            }],
            "juegos_observacion": [],
        }
        paquete = ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)
        self.assertEqual(len(paquete["contenidos"]), 1)

    def test_contenido_con_entidad_ref_inexistente_es_rechazado(self):
        experiencia = {
            "contenidos": [{
                "codigo": "contenido-x", "entidad_ref": "obra-que-no-existe", "tipo": "PRINCIPAL",
                "titulo": None, "texto": {"es": "Texto."}, "orden": 0, "afirmaciones_ref": [],
            }],
            "juegos_observacion": [],
        }
        with self.assertRaises(ensamblador.ReferenciaEtapaInvalidaError):
            ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)

    def test_contenido_con_claim_inexistente_es_rechazado(self):
        experiencia = {
            "contenidos": [{
                "codigo": "contenido-x", "entidad_ref": "obra-x", "tipo": "PRINCIPAL",
                "titulo": None, "texto": {"es": "Texto."}, "orden": 0,
                "afirmaciones_ref": ["afirmacion-que-no-existe"],
            }],
            "juegos_observacion": [],
        }
        with self.assertRaises(ensamblador.ReferenciaEtapaInvalidaError):
            ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)

    def test_juego_con_entidad_ref_inexistente_es_rechazado(self):
        experiencia = {
            "contenidos": [],
            "juegos_observacion": [{
                "codigo": "juego-x", "entidad_ref": "elemento-que-no-existe", "tipo": "ENCONTRAR",
                "consigna": {"es": "c"}, "pista": None, "explicacion_post_respuesta": {"es": "e"},
                "orden": 0, "zonas_imagen_ref": [],
            }],
        }
        with self.assertRaises(ensamblador.ReferenciaEtapaInvalidaError):
            ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)

    def test_juego_con_zona_referenciada_es_rechazado(self):
        """zonas_imagen siempre es [] en este pipeline -- cualquier
        zona referenciada es, por definición, inexistente."""
        experiencia = {
            "contenidos": [],
            "juegos_observacion": [{
                "codigo": "juego-x", "entidad_ref": "obra-x", "tipo": "ENCONTRAR",
                "consigna": {"es": "c"}, "pista": None, "explicacion_post_respuesta": {"es": "e"},
                "orden": 0, "zonas_imagen_ref": ["zona-que-no-existe"],
            }],
        }
        with self.assertRaises(ensamblador.ReferenciaEtapaInvalidaError):
            ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)

    def test_juego_sin_zonas_es_permitido(self):
        experiencia = {
            "contenidos": [],
            "juegos_observacion": [{
                "codigo": "juego-x", "entidad_ref": "obra-x", "tipo": "ENCONTRAR",
                "consigna": {"es": "c"}, "pista": None, "explicacion_post_respuesta": {"es": "e"},
                "orden": 0, "zonas_imagen_ref": [],
            }],
        }
        paquete = ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)
        self.assertEqual(len(paquete["juegos_observacion"]), 1)

    def test_poi_sin_juegos_es_permitido(self):
        experiencia = {"contenidos": [], "juegos_observacion": []}
        paquete = ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)
        self.assertEqual(paquete["juegos_observacion"], [])
        problemas = validar_poi_package(paquete)
        self.assertFalse(tiene_errores(problemas))

    def test_poi_sin_saber_mas_es_permitido(self):
        experiencia = {
            "contenidos": [{
                "codigo": "contenido-x", "entidad_ref": "obra-x", "tipo": "PRINCIPAL",
                "titulo": None, "texto": {"es": "Texto."}, "orden": 0, "afirmaciones_ref": [],
            }],
            "juegos_observacion": [],
        }
        paquete = ensamblador.ensamblar_poi_package(self._conocimiento_minimo(), experiencia)
        saber_mas = [c for c in paquete["contenidos"] if c["tipo"] == "SABER_MAS"]
        self.assertEqual(saber_mas, [])
        problemas = validar_poi_package(paquete)
        self.assertFalse(tiene_errores(problemas))

    def test_codigos_de_etapa1_se_mantienen_estables_tras_ensamblar(self):
        conocimiento = self._conocimiento_minimo()
        experiencia = {"contenidos": [], "juegos_observacion": []}
        paquete = ensamblador.ensamblar_poi_package(conocimiento, experiencia)
        self.assertEqual(paquete["poi"]["codigo"], conocimiento["poi"]["codigo"])
        self.assertEqual(paquete["obras"][0]["codigo"], conocimiento["obras"][0]["codigo"])
        self.assertEqual(paquete["afirmaciones"][0]["codigo"], conocimiento["afirmaciones"][0]["codigo"])


# ===========================================================================
# Pipeline end-to-end (proveedor simulado), reintentos, guardar/reabrir.
# ===========================================================================

class PruebasPipelineEndToEnd(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.poi_dir = _crear_poi_de_prueba(Path(self._tmp.name))

    def test_pipeline_completo_produce_package_valido(self):
        datos = motor.ejecutar_pipeline_turistico(self.poi_dir, ProveedorEtapasSimulado())
        self.assertEqual(datos["state"], estados.EN_REVISION)

        paquete = adaptador_poi.leer_poi_package(self.poi_dir)
        self.assertIsNotNone(paquete)
        problemas = validar_poi_package(paquete)
        self.assertFalse(tiene_errores(problemas))

        carpeta = adaptador_poi.ruta_research(self.poi_dir)
        for archivo in ("research.json", "research_knowledge.json", "research_experience.json",
                         "poi_package.json", "POI_MASTER_BORRADOR.md", "fuentes.md"):
            self.assertTrue((carpeta / archivo).exists(), archivo)

    def test_reintentar_etapa2_no_repite_etapa1(self):
        proveedor = ProveedorEtapasSimulado()
        motor.iniciar_pipeline_turistico(self.poi_dir, proveedor)
        motor.ejecutar_etapa1_investigacion(self.poi_dir, proveedor)

        conocimiento_original = adaptador_poi.leer_conocimiento(self.poi_dir)

        proveedor_espia = ProveedorEtapasSimulado()
        with mock.patch.object(
            proveedor_espia, "investigar_conocimiento", wraps=proveedor_espia.investigar_conocimiento
        ) as espia:
            motor.ejecutar_etapa2_experiencia(self.poi_dir, proveedor_espia)
            espia.assert_not_called()

        # research_knowledge.json no cambió: ETAPA 2 lo leyó tal cual quedó.
        self.assertEqual(adaptador_poi.leer_conocimiento(self.poi_dir), conocimiento_original)

    def test_etapa2_sin_etapa1_previa_lanza_error_claro(self):
        motor.iniciar_pipeline_turistico(self.poi_dir, ProveedorEtapasSimulado())
        with self.assertRaises(ValueError) as ctx:
            motor.ejecutar_etapa2_experiencia(self.poi_dir, ProveedorEtapasSimulado())
        self.assertIn("research_knowledge.json", str(ctx.exception))

    def test_etapa3_sin_etapas_previas_lanza_error_claro(self):
        motor.iniciar_pipeline_turistico(self.poi_dir, ProveedorEtapasSimulado())
        with self.assertRaises(ValueError):
            motor.ejecutar_etapa3_ensamblado(self.poi_dir)

    def test_guardar_y_reabrir_conocimiento_y_experiencia_sin_perdida(self):
        proveedor = ProveedorEtapasSimulado()
        motor.iniciar_pipeline_turistico(self.poi_dir, proveedor)
        conocimiento = motor.ejecutar_etapa1_investigacion(self.poi_dir, proveedor)
        experiencia = motor.ejecutar_etapa2_experiencia(self.poi_dir, proveedor)

        self.assertEqual(adaptador_poi.leer_conocimiento(self.poi_dir), conocimiento)
        self.assertEqual(adaptador_poi.leer_experiencia(self.poi_dir), experiencia)

    def test_iniciar_pipeline_dos_veces_lanza_error_claro(self):
        proveedor = ProveedorEtapasSimulado()
        motor.iniciar_pipeline_turistico(self.poi_dir, proveedor)
        with self.assertRaises(ValueError):
            motor.iniciar_pipeline_turistico(self.poi_dir, proveedor)

    def test_metricas_de_ambas_llamadas_de_etapa1_quedan_registradas(self):
        # El proveedor simulado reporta 1 sola MetricasInvestigacion en
        # la lista (no hace 2 llamadas HTTP como el real) -- igual
        # confirma que motor.py persiste todo lo que el proveedor
        # devuelva en `resultado.metricas`.
        proveedor = ProveedorEtapasSimulado()
        motor.iniciar_pipeline_turistico(self.poi_dir, proveedor)
        motor.ejecutar_etapa1_investigacion(self.poi_dir, proveedor)
        datos_metricas = json.loads(adaptador_poi.ruta_metricas(self.poi_dir).read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(datos_metricas["intentos"]), 1)


if __name__ == "__main__":
    unittest.main()
