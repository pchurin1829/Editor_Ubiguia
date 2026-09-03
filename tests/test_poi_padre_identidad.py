"""Pruebas de identidad explícita del POI padre (M7.4B).

Cubre el mecanismo agregado tras M7.4 (Bartolomé Mitre): cuando el
editor ya sabe que la entidad investigada es una OBRA/ELEMENTO dentro
de un POI que YA EXISTE en UBIGUIA, puede informar `poi_padre_codigo`
en `poi.json` -- ese codigo se propaga a `ContextoEntidad`, se inyecta
como instrucción explícita en el prompt de ETAPA 1, y se verifica de
forma determinista (nunca confiando solo en que el LLM la respete)
contra el `poi_package` ya ensamblado.

Ejecutar con:  python -m unittest discover -s tests -v
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from motor_investigacion.entidad import ContextoEntidad  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package.validador import (  # noqa: E402
    NIVEL_ERROR,
    tiene_errores,
    validar_poi_package,
)
from motor_investigacion.proveedor_anthropic_etapas import (  # noqa: E402
    _INSTRUCCION_FORMATO_ETAPA1A,
    ProveedorAnthropicPorEtapas,
)
from poi_manager import create_poi, get_poi_padre_codigo, set_poi_padre_codigo  # noqa: E402


def _package_valido(poi_codigo: str = "poi-test") -> dict:
    """Mismo shape mínimo íntegramente válido que
    test_poi_package_validador.py, con `poi.codigo` parametrizable."""
    return {
        "schema_version": "1.0",
        "package": {"source_type": "RESEARCH_AGENT", "actor": "test", "generated_at": None},
        "poi": {"codigo": poi_codigo, "tipo": "CEMENTERIO", "nombre": "POI de prueba"},
        "obras": [{"codigo": "obra-test", "poi_ref": poi_codigo, "tipo": "TUMBA", "nombre": "Obra de prueba"}],
        "elementos": [], "subelementos": [], "personas": [], "historias": [], "acontecimientos": [],
        "simbolos": [], "relaciones": [], "fuentes": [], "evidencias": [], "afirmaciones": [],
        "discrepancias": [], "contenidos": [], "imagenes": [], "zonas_imagen": [], "juegos_observacion": [],
    }


class PruebasMetadataPoiJson(unittest.TestCase):
    """A/B: persistencia y lectura de poi_padre_codigo en poi.json."""

    def test_poi_json_viejo_sin_campo_sigue_funcionando(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "21-POI-Viejo"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({
                "poi_id": "poi-viejo-001", "poi_name": "POI Viejo", "city": "CABA",
                "province": "CABA", "country": "ARGENTINA", "category": "Atraccion",
            }), encoding="utf-8")

            contexto = adaptador_poi.construir_contexto(poi_dir)

            self.assertIsNone(contexto.poi_padre_codigo)
            self.assertEqual(contexto.nombre, "POI Viejo")

    def test_poi_padre_codigo_presente_llega_a_contexto(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "22-POI-Nuevo"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({
                "poi_id": "poi-nuevo-001", "poi_name": "POI Nuevo", "city": "CABA",
                "province": "CABA", "country": "ARGENTINA", "category": "Atraccion",
                "poi_padre_codigo": "poi-cementerio-recoleta",
            }), encoding="utf-8")

            contexto = adaptador_poi.construir_contexto(poi_dir)

            self.assertEqual(contexto.poi_padre_codigo, "poi-cementerio-recoleta")

    def test_poi_padre_codigo_vacio_es_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "23-POI-Vacio"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({
                "poi_id": "poi-x", "poi_name": "X", "city": "CABA",
                "province": "CABA", "country": "ARGENTINA", "category": "",
                "poi_padre_codigo": "   ",
            }), encoding="utf-8")

            contexto = adaptador_poi.construir_contexto(poi_dir)

            self.assertIsNone(contexto.poi_padre_codigo)

    def test_create_poi_persiste_poi_padre_codigo(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = create_poi(tmp, "ARGENTINA", "CABA", "CABA", "30", "Nueva Obra", "Atraccion", "poi-cementerio-recoleta")
            self.assertEqual(get_poi_padre_codigo(poi_dir), "poi-cementerio-recoleta")

    def test_create_poi_sin_poi_padre_codigo_no_rompe_nada(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = create_poi(tmp, "ARGENTINA", "CABA", "CABA", "31", "POI Nuevo")
            self.assertEqual(get_poi_padre_codigo(poi_dir), "")
            data = json.loads((poi_dir / "poi.json").read_text(encoding="utf-8"))
            self.assertEqual(data["poi_padre_codigo"], "")

    def test_set_poi_padre_codigo_edita_poi_existente_sin_tocar_otros_campos(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = create_poi(tmp, "ARGENTINA", "CABA", "CABA", "32", "Caso Mitre")
            set_poi_padre_codigo(poi_dir, "poi-cementerio-recoleta")

            data = json.loads((poi_dir / "poi.json").read_text(encoding="utf-8"))
            self.assertEqual(data["poi_padre_codigo"], "poi-cementerio-recoleta")
            self.assertEqual(data["poi_name"], "Caso Mitre")

    def test_set_poi_padre_codigo_sobre_poi_json_sin_el_campo(self):
        """Compatibilidad con carpetas creadas antes de M7.4B (Rufina,
        Mitre): poi.json sin `poi_padre_codigo` todavía."""
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "22-Tumba-De-Prueba"
            poi_dir.mkdir()
            (poi_dir / "poi.json").write_text(json.dumps({
                "poi_id": "c33864a6-828b-591f-b312-e3c1c3fc3df7", "poi_order": "22",
                "poi_name": "Tumba de Prueba, Cementerio de la Recoleta", "category": "Atraccion",
                "country": "ARGENTINA", "province": "CABA", "city": "CABA",
                "country_slug": "argentina", "province_slug": "caba", "city_slug": "caba",
                "lat": "", "lng": "",
            }), encoding="utf-8")

            self.assertEqual(get_poi_padre_codigo(poi_dir), "")
            set_poi_padre_codigo(poi_dir, "poi-cementerio-recoleta")

            self.assertEqual(get_poi_padre_codigo(poi_dir), "poi-cementerio-recoleta")
            data = json.loads((poi_dir / "poi.json").read_text(encoding="utf-8"))
            self.assertEqual(data["poi_name"], "Tumba de Prueba, Cementerio de la Recoleta")


class PruebasPromptEtapa1(unittest.TestCase):
    """C: el prompt de ETAPA 1 recibe la instrucción explícita cuando
    corresponde, y no la recibe cuando no hay poi_padre_codigo."""

    def _contexto(self, poi_padre_codigo=None):
        return ContextoEntidad(
            tipo_entidad="POI", id_entidad="poi-prueba-001", nombre="Tumba de Prueba, Cementerio de la Recoleta",
            contexto_geografico={"ciudad": "CABA", "provincia": "CABA", "pais": "ARGENTINA", "categoria": "Atraccion"},
            ficha_actual="", poi_padre_codigo=poi_padre_codigo,
        )

    def test_prompt_incluye_codigo_padre_cuando_esta_presente(self):
        proveedor = ProveedorAnthropicPorEtapas()
        prompt = proveedor._prompt_etapa1(self._contexto("poi-cementerio-recoleta"), _INSTRUCCION_FORMATO_ETAPA1A)

        self.assertIn("poi-cementerio-recoleta", prompt)
        self.assertIn("YA EXISTE", prompt)
        self.assertIn("NUNCA inventes", prompt)

    def test_prompt_no_menciona_padre_cuando_no_hay_poi_padre_codigo(self):
        proveedor = ProveedorAnthropicPorEtapas()
        prompt = proveedor._prompt_etapa1(self._contexto(None), _INSTRUCCION_FORMATO_ETAPA1A)

        self.assertNotIn("YA EXISTE en UBIGUIA", prompt)
        self.assertNotIn("poi-cementerio-recoleta", prompt)

    def test_prompt_etapa1b_tambien_incluye_codigo_padre(self):
        """La instrucción se repite también en la llamada 1B (misma
        función, `estructura_previa` no la reemplaza)."""
        proveedor = ProveedorAnthropicPorEtapas()
        prompt = proveedor._prompt_etapa1(
            self._contexto("poi-cementerio-recoleta"), "\n\nFormato...", estructura_previa={"poi": {"codigo": "poi-cementerio-recoleta"}},
        )
        self.assertIn("poi-cementerio-recoleta", prompt)
        self.assertIn("YA EXISTE", prompt)


class PruebasValidacionDeterminista(unittest.TestCase):
    """D/E/F: validador local nunca confía solo en que el LLM respetó
    la instrucción del prompt."""

    def test_package_con_mismo_codigo_es_valido(self):
        paquete = _package_valido("poi-cementerio-recoleta")
        problemas = validar_poi_package(paquete, "poi-cementerio-recoleta")

        self.assertFalse(tiene_errores(problemas))

    def test_package_con_codigo_distinto_es_bloqueante(self):
        paquete = _package_valido("poi-tumba-mitre-recoleta")
        problemas = validar_poi_package(paquete, "poi-cementerio-recoleta")

        self.assertTrue(tiene_errores(problemas))
        mensajes = [p.mensaje for p in problemas if p.nivel == NIVEL_ERROR]
        self.assertTrue(any("POI_PARENT_IDENTITY_MISMATCH" in m for m in mensajes))

    def test_sin_poi_padre_codigo_comportamiento_anterior_intacto(self):
        """F: flujo de POI nuevo (sin padre conocido) -- ningún problema
        nuevo se agrega respecto de antes de M7.4B."""
        paquete = _package_valido("poi-nuevo-cualquiera")

        problemas_sin_parametro = validar_poi_package(copy.deepcopy(paquete))
        problemas_con_none_explicito = validar_poi_package(copy.deepcopy(paquete), None)

        self.assertEqual(problemas_sin_parametro, [])
        self.assertEqual(problemas_con_none_explicito, [])


if __name__ == "__main__":
    unittest.main()
