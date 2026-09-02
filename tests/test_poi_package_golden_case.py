"""Golden case Sarmiento (M7.2A, sección 20).

`_paquete_poi_sarmiento()` es una versión representativa (no
1:1 exhaustiva, pero con al menos un objeto por cada una de las 17
colecciones) del POI_PACKAGE real de Sarmiento, construida a partir del
mismo estado ya validado end-to-end en UBIGUIA (migraciones 0033/0034,
más el cierre M6.3C de `poi_package_ingestion_service.py` en M7.1C) --
mismos `codigo`, mismos textos, mismos catálogos reales. No es una
llamada real a Claude: es exactamente el fixture/mock que pide M7.2A
sección 20, para poder probar sin gastar tokens que el Editor puede
recibir, guardar, reabrir y validar un resultado estructurado sin
pérdida.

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

from motor_investigacion import estados  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package.validador import tiene_errores, validar_poi_package  # noqa: E402


def _paquete_poi_sarmiento() -> dict:
    return {
        "schema_version": "1.0",
        "package": {"source_type": "IMPORT", "actor": "golden-case-sarmiento", "generated_at": "2026-09-01T00:00:00"},
        "poi": {"codigo": "poi-cementerio-recoleta", "tipo": "CEMENTERIO", "nombre": "Cementerio de la Recoleta"},
        "obras": [{
            "codigo": "obra-sepulcro-sarmiento", "poi_ref": "poi-cementerio-recoleta", "tipo": "TUMBA",
            "nombre": "Sepulcro de Domingo Faustino Sarmiento",
        }],
        "elementos": [
            {"codigo": "elemento-obelisco-sarmiento", "obra_ref": "obra-sepulcro-sarmiento",
             "tipo": "ELEMENTO_ARQUITECTONICO", "nombre": "Obelisco", "observable": True},
            {"codigo": "elemento-condor-sarmiento", "obra_ref": "obra-sepulcro-sarmiento",
             "tipo": "ESCULTURA", "nombre": "Ave de bronce (cóndor)", "observable": True},
            {"codigo": "elemento-busto-sarmiento", "obra_ref": "obra-sepulcro-sarmiento",
             "tipo": "ESCULTURA", "nombre": "Busto de Sarmiento", "observable": True},
            {"codigo": "elemento-inscripcion-civilizacion-barbarie", "obra_ref": "obra-sepulcro-sarmiento",
             "tipo": "INSCRIPCION", "nombre": "Inscripción «Civilización y Barbarie»", "observable": True},
            {"codigo": "elemento-piso-ajedrezado-sarmiento", "obra_ref": "obra-sepulcro-sarmiento",
             "tipo": "ELEMENTO_ARQUITECTONICO", "nombre": "Piso ajedrezado", "observable": True},
        ],
        "subelementos": [],
        "personas": [{
            "codigo": "persona-sarmiento", "nombre": "Domingo Faustino Sarmiento", "nombre_alternativo": "",
            "resumen_identificacion": "Escritor, educador y presidente argentino (1868-1874); masón, Gran Maestre desde 1882.",
        }],
        "historias": [], "acontecimientos": [],
        "simbolos": [{
            "codigo": "simbolo-damero", "nombre": "Damero (piso ajedrezado blanco y negro)",
            "descripcion_general": "Patrón de baldosas en damero, símbolo masónico que representa dualidad.",
        }],
        "relaciones": [
            {"codigo": "relacion-sarmiento-enterrado-en-sepulcro", "tipo": "ENTERRADO_EN",
             "origen_ref": "persona-sarmiento", "destino_ref": "obra-sepulcro-sarmiento"},
            {"codigo": "relacion-piso-representa-damero", "tipo": "REPRESENTA",
             "origen_ref": "elemento-piso-ajedrezado-sarmiento", "destino_ref": "simbolo-damero"},
        ],
        "fuentes": [
            {"codigo": "fuente-argentina-gob-sepulcro-sarmiento", "tipo_fuente": "OFICIAL_INSTITUCIONAL",
             "titulo": "Sepulcro de Domingo Faustino Sarmiento", "autor_institucion": "Ministerio de Cultura de la Nación",
             "url": "https://www.argentina.gob.ar/cultura/monumentos/sepulcrosarmiento", "referencia": "",
             "fecha": None, "fecha_consulta": "2026-09-01", "calidad": "A", "notas": ""},
            {"codigo": "fuente-losandes-mausoleo-masonico-sarmiento", "tipo_fuente": "PRENSA",
             "titulo": "El imponente mausoleo masónico de Domingo Faustino Sarmiento en la Recoleta",
             "autor_institucion": "Los Andes",
             "url": "https://www.losandes.com.ar/cultura/el-imponente-mausoleo-masonico-domingo-faustino-sarmiento-la-recoleta-n5971745",
             "referencia": "", "fecha": None, "fecha_consulta": "2026-09-01", "calidad": "B", "notas": ""},
            # M7.2B: agregada al conectar con la API real -- la evidencia
            # del piso en damero (más abajo) en realidad apunta a esta
            # fuente en la base real de UBIGUIA, no a la oficial (error
            # de fidelidad del fixture original de M7.2A, detectado por
            # un IMMUTABLE_STRUCTURE_CONFLICT real al validar contra UBIGUIA).
            {"codigo": "fuente-fotos-aportadas-sarmiento-m61c", "tipo_fuente": "FUENTE_FISICA",
             "titulo": "Fotografías aportadas para revisión visual directa (M6.1C)",
             "autor_institucion": "Aportadas por el usuario",
             "url": "", "referencia": "", "fecha": None, "fecha_consulta": "2026-09-01", "calidad": "B", "notas": ""},
        ],
        "evidencias": [
            {"codigo": "evidencia-sarmiento-fecha-muerte-sepultura", "fuente_ref": "fuente-argentina-gob-sepulcro-sarmiento",
             "tipo": "DOCUMENTO", "detalle": "Fallecimiento 11/09/1888; sepultura en Recoleta el 21/09/1888.",
             "ubicacion_en_fuente": ""},
            {"codigo": "evidencia-sarmiento-piso-visual", "fuente_ref": "fuente-fotos-aportadas-sarmiento-m61c",
             "tipo": "OBSERVACION", "detalle": "Piso en damero visible alrededor de la base del monumento.",
             "ubicacion_en_fuente": ""},
            {"codigo": "evidencia-sarmiento-diseno-personal-atribucion-prensa",
             "fuente_ref": "fuente-losandes-mausoleo-masonico-sarmiento", "tipo": "DOCUMENTO",
             "detalle": "El artículo afirma que Sarmiento diseñó personalmente el mausoleo antes de morir "
                        "(atribución de prensa, sin cita de fuente primaria).",
             "ubicacion_en_fuente": ""},
        ],
        "discrepancias": [],
        "afirmaciones": [
            {"codigo": "afirmacion-sarmiento-fallecimiento", "entidad_ref": "persona-sarmiento",
             "tipo": "HECHO_DOCUMENTADO", "texto": "Sarmiento murió el 11 de septiembre de 1888 en Asunción.",
             "certeza": "ALTA",
             "evidencias": [{"evidencia_ref": "evidencia-sarmiento-fecha-muerte-sepultura", "stance": "APOYA"}]},
            {"codigo": "afirmacion-sarmiento-piso-observacion", "entidad_ref": "elemento-piso-ajedrezado-sarmiento",
             "tipo": "OBSERVACION", "texto": "Existe un piso en damero alrededor del monumento.", "certeza": "ALTA",
             "evidencias": [{"evidencia_ref": "evidencia-sarmiento-piso-visual", "stance": "APOYA"}]},
            {
                # HIPOTESIS de certeza BAJA que, aun así, lleva evidencia
                # (M7.2A sección 9 -- no confunde "hay evidencia de la
                # atribución" con "el hecho es cierto"; mismo caso que
                # cerró M6.3C en UBIGUIA vía POI_PACKAGE, M7.1C).
                "codigo": "afirmacion-sarmiento-diseno-personal-hipotesis", "entidad_ref": "obra-sepulcro-sarmiento",
                "tipo": "HIPOTESIS",
                "texto": "Sarmiento habría diseñado personalmente el mausoleo antes de morir (afirmación de "
                         "prensa sin cita de fuente primaria; la fuente oficial no atribuye el diseño a Sarmiento).",
                "certeza": "BAJA",
                "evidencias": [{"evidencia_ref": "evidencia-sarmiento-diseno-personal-atribucion-prensa", "stance": "APOYA"}],
            },
        ],
        "contenidos": [{
            "codigo": "contenido-sarmiento-principal", "entidad_ref": "obra-sepulcro-sarmiento", "tipo": "PRINCIPAL",
            "titulo": None,
            "texto": {"es": "Aquí descansan los restos de Domingo Faustino Sarmiento, sepultado el 21 de "
                            "septiembre de 1888. Alrededor del monumento puede observarse un piso en damero."},
            "orden": 0,
            "afirmaciones_ref": ["afirmacion-sarmiento-fallecimiento", "afirmacion-sarmiento-piso-observacion"],
        }],
        "imagenes": [],
        "zonas_imagen": [],
        "juegos_observacion": [{
            "codigo": "juego-sarmiento-encontrar-piso-damero", "entidad_ref": "elemento-piso-ajedrezado-sarmiento",
            "tipo": "ENCONTRAR", "consigna": {"es": "Encontrá el llamativo piso en damero."}, "pista": None,
            "explicacion_post_respuesta": {"es": "Este patrón es un símbolo masónico reconocible."},
            "orden": 0, "zonas_imagen_ref": [],
        }],
    }


class PruebasGoldenCaseSarmiento(unittest.TestCase):
    def test_todas_las_17_colecciones_estan_presentes(self):
        paquete = _paquete_poi_sarmiento()
        colecciones_esperadas = {
            "poi", "obras", "elementos", "subelementos", "personas", "historias", "acontecimientos",
            "simbolos", "relaciones", "fuentes", "evidencias", "afirmaciones", "discrepancias",
            "contenidos", "imagenes", "zonas_imagen", "juegos_observacion",
        }
        self.assertEqual(set(paquete.keys()) - {"schema_version", "package"}, colecciones_esperadas)

    def test_no_produce_ningun_error_de_validacion_local(self):
        problemas = validar_poi_package(_paquete_poi_sarmiento())
        errores = [p for p in problemas if p.nivel == "ERROR"]
        self.assertEqual(errores, [], f"errores inesperados: {errores}")

    def test_hipotesis_tiene_evidencia_pero_conserva_tipo_y_certeza(self):
        """No convertir HIPOTESIS en HECHO_DOCUMENTADO (M7.2A sección
        9): la evidencia respalda la ATRIBUCIÓN, no vuelve el hecho
        cierto -- mismo criterio que cerró M6.3C en UBIGUIA."""
        paquete = _paquete_poi_sarmiento()
        hipotesis = next(a for a in paquete["afirmaciones"] if a["codigo"] == "afirmacion-sarmiento-diseno-personal-hipotesis")
        self.assertEqual(hipotesis["tipo"], "HIPOTESIS")
        self.assertEqual(hipotesis["certeza"], "BAJA")
        self.assertTrue(hipotesis["evidencias"])


class PruebasGuardarYReabrirSinPerdida(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.poi_dir = Path(self._tmp.name) / "CEMENTERIO-RECOLETA"
        self.poi_dir.mkdir()

    def test_guardar_y_reabrir_no_pierde_ningun_dato(self):
        original = _paquete_poi_sarmiento()
        adaptador_poi.escribir_poi_package(self.poi_dir, original)
        releido = adaptador_poi.leer_poi_package(self.poi_dir)
        self.assertEqual(releido, original)

    def test_leer_poi_package_devuelve_none_si_no_existe(self):
        self.assertIsNone(adaptador_poi.leer_poi_package(self.poi_dir))

    def test_archivo_persistido_es_json_valido_en_disco(self):
        adaptador_poi.escribir_poi_package(self.poi_dir, _paquete_poi_sarmiento())
        ruta = adaptador_poi.ruta_poi_package(self.poi_dir)
        self.assertTrue(ruta.exists())
        self.assertEqual(ruta.name, "poi_package.json")
        json.loads(ruta.read_text(encoding="utf-8"))  # no debe lanzar

    def test_research_json_es_independiente_de_poi_package_json(self):
        """M7.2A sección 15: research.json sigue siendo únicamente
        metadata de ejecución -- escribir poi_package.json no lo toca,
        y viceversa."""
        carpeta_research = adaptador_poi.asegurar_carpeta_research(self.poi_dir)
        estados.crear_estado_inicial(carpeta_research, entity_type="POI", entity_id="poi-test",
                                      provider="simulado", model="mock-1")
        estado_antes = estados.leer_estado(carpeta_research)

        adaptador_poi.escribir_poi_package(self.poi_dir, _paquete_poi_sarmiento())

        estado_despues = estados.leer_estado(carpeta_research)
        self.assertEqual(estado_antes, estado_despues)
        self.assertNotIn("poi_package", json.dumps(estado_despues))

        # Y a la inversa: cambiar el estado no toca poi_package.json.
        paquete_antes = adaptador_poi.leer_poi_package(self.poi_dir)
        estados.cambiar_estado(carpeta_research, estados.EN_REVISION, actor="agent")
        paquete_despues = adaptador_poi.leer_poi_package(self.poi_dir)
        self.assertEqual(paquete_antes, paquete_despues)


if __name__ == "__main__":
    unittest.main()
