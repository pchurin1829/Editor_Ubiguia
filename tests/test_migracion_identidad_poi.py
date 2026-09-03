"""Pruebas de migrar_identidad_poi_package() (M7.4B, utilidad para
artefactos LEGADOS -- ver migracion.py).

Cubre el mínimo pedido: migra poi.codigo, migra referencias exactas al
codigo anterior (en TODOS los campos que el contrato permite que
apunten a un POI, no solo obras[].poi_ref), conserva todo lo demás
bit a bit, rechaza codigo_anterior incorrecto, rechaza
codigo_anterior==codigo_canonico, exige que el resultado siga siendo
válido, y nunca modifica el package original (ni en éxito -- devuelve
una copia -- ni en falla).

Ejecutar con:  python -m unittest discover -s tests -v
"""
import copy
import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from motor_investigacion.poi_package.migracion import (  # noqa: E402
    MigracionIdentidadError,
    migrar_identidad_poi_package,
)
from motor_investigacion.poi_package.validador import tiene_errores, validar_poi_package  # noqa: E402


def _package_legado() -> dict:
    """Package legado sintético: `poi.codigo` inventado
    ("poi-viejo-recoleta", análogo a "poi-tumba-mitre-recoleta" en
    Mitre real), referenciado desde CADA campo que el contrato permite
    que apunte a un POI -- no solo obras[].poi_ref -- para probar la
    cobertura completa de _CAMPOS_REF_ENTIDAD. También incluye
    entidades/referencias que NO apuntan al POI (elementos->obra,
    subelementos->elemento, evidencias->fuente, etc.), que deben
    quedar exactamente iguales."""
    return {
        "schema_version": "1.0",
        "package": {"source_type": "RESEARCH_AGENT", "actor": "test", "generated_at": "2026-09-02T00:00:00"},
        "poi": {"codigo": "poi-viejo-recoleta", "tipo": "CEMENTERIO", "nombre": "POI Legado"},
        "obras": [{"codigo": "obra-x", "poi_ref": "poi-viejo-recoleta", "tipo": "TUMBA", "nombre": "Obra X"}],
        "elementos": [{
            "codigo": "elemento-x", "obra_ref": "obra-x", "tipo": "ESCULTURA", "nombre": "Elemento X", "observable": True,
        }],
        "subelementos": [],
        "personas": [{"codigo": "persona-x", "nombre": "Persona X", "nombre_alternativo": "", "resumen_identificacion": ""}],
        "historias": [], "acontecimientos": [],
        "simbolos": [{"codigo": "simbolo-x", "nombre": "Simbolo X", "descripcion_general": ""}],
        "relaciones": [
            {"codigo": "rel-persona-poi", "tipo": "ENTERRADO_EN", "origen_ref": "persona-x", "destino_ref": "poi-viejo-recoleta"},
            {"codigo": "rel-elemento-simbolo", "tipo": "REPRESENTA", "origen_ref": "elemento-x", "destino_ref": "simbolo-x"},
        ],
        "fuentes": [{
            "codigo": "fuente-x", "tipo_fuente": "WEB", "titulo": "Fuente X", "autor_institucion": "",
            "url": "", "referencia": "", "fecha": None, "fecha_consulta": "", "calidad": "C", "notas": "",
        }],
        "evidencias": [{
            "codigo": "evidencia-x", "fuente_ref": "fuente-x", "tipo": "DOCUMENTO",
            "detalle": "Detalle textual que no debe cambiar.", "ubicacion_en_fuente": "",
        }],
        "afirmaciones": [
            {
                "codigo": "afirm-sobre-elemento", "entidad_ref": "elemento-x", "tipo": "OBSERVACION",
                "texto": "Texto de una afirmación sobre el elemento, no debe tocarse.", "certeza": "ALTA",
                "evidencias": [{"evidencia_ref": "evidencia-x", "stance": "APOYA"}],
            },
            {
                "codigo": "afirm-sobre-poi", "entidad_ref": "poi-viejo-recoleta", "tipo": "HECHO_DOCUMENTADO",
                "texto": "Afirmación que referencia al POI directamente.", "certeza": "ALTA",
                "evidencias": [{"evidencia_ref": "evidencia-x", "stance": "APOYA"}],
            },
        ],
        "discrepancias": [],
        "contenidos": [{
            "codigo": "contenido-poi", "entidad_ref": "poi-viejo-recoleta", "tipo": "SABER_MAS",
            "titulo": None, "texto": {"es": "Texto turístico sobre el POI que no debe cambiar."},
            "orden": 1, "afirmaciones_ref": ["afirm-sobre-poi"],
        }],
        "imagenes": [],
        "zonas_imagen": [],
        "juegos_observacion": [{
            "codigo": "juego-poi", "entidad_ref": "poi-viejo-recoleta", "tipo": "ENCONTRAR",
            "consigna": {"es": "Buscá algo."}, "pista": None, "explicacion_post_respuesta": {"es": "Porque sí."},
            "orden": 1, "zonas_imagen_ref": [],
        }],
    }


class PruebasMigracionExitosa(unittest.TestCase):
    def setUp(self):
        self.original = _package_legado()
        self.original_copia_de_referencia = copy.deepcopy(self.original)  # para comparar que no mutó
        self.migrado, self.reporte = migrar_identidad_poi_package(self.original, "poi-viejo-recoleta", "poi-cementerio-recoleta")

    def test_A_migra_poi_codigo(self):
        self.assertEqual(self.migrado["poi"]["codigo"], "poi-cementerio-recoleta")
        self.assertTrue(self.reporte.poi_codigo_migrado)

    def test_B_migra_obras_poi_ref(self):
        self.assertEqual(self.migrado["obras"][0]["poi_ref"], "poi-cementerio-recoleta")

    def test_B_migra_todas_las_referencias_exactas_al_poi(self):
        """No solo obras[].poi_ref -- también relaciones/afirmaciones/
        contenidos/juegos que referencian al POI directamente."""
        rel_poi = next(r for r in self.migrado["relaciones"] if r["codigo"] == "rel-persona-poi")
        self.assertEqual(rel_poi["destino_ref"], "poi-cementerio-recoleta")

        afirm_poi = next(a for a in self.migrado["afirmaciones"] if a["codigo"] == "afirm-sobre-poi")
        self.assertEqual(afirm_poi["entidad_ref"], "poi-cementerio-recoleta")

        self.assertEqual(self.migrado["contenidos"][0]["entidad_ref"], "poi-cementerio-recoleta")
        self.assertEqual(self.migrado["juegos_observacion"][0]["entidad_ref"], "poi-cementerio-recoleta")

        # 5 referencias migradas: obras[0].poi_ref, rel-persona-poi.destino_ref,
        # afirm-sobre-poi.entidad_ref, contenido-poi.entidad_ref,
        # juego-poi.entidad_ref.
        self.assertEqual(len(self.reporte.referencias_migradas), 5)

    def test_C_conserva_todos_los_demas_codigos(self):
        self.assertEqual(self.migrado["obras"][0]["codigo"], "obra-x")
        self.assertEqual(self.migrado["elementos"][0]["codigo"], "elemento-x")
        self.assertEqual(self.migrado["personas"][0]["codigo"], "persona-x")
        self.assertEqual(self.migrado["simbolos"][0]["codigo"], "simbolo-x")
        self.assertEqual(self.migrado["fuentes"][0]["codigo"], "fuente-x")
        self.assertEqual(self.migrado["evidencias"][0]["codigo"], "evidencia-x")
        self.assertEqual(self.migrado["afirmaciones"][0]["codigo"], "afirm-sobre-elemento")

        # referencias NO relacionadas con el poi deben quedar intactas
        self.assertEqual(self.migrado["elementos"][0]["obra_ref"], "obra-x")
        rel_no_poi = next(r for r in self.migrado["relaciones"] if r["codigo"] == "rel-elemento-simbolo")
        self.assertEqual(rel_no_poi["origen_ref"], "elemento-x")
        self.assertEqual(rel_no_poi["destino_ref"], "simbolo-x")
        self.assertEqual(self.migrado["afirmaciones"][0]["entidad_ref"], "elemento-x")

    def test_D_conserva_textos_y_contenidos(self):
        self.assertEqual(
            self.migrado["evidencias"][0]["detalle"], "Detalle textual que no debe cambiar.",
        )
        self.assertEqual(
            self.migrado["afirmaciones"][0]["texto"], "Texto de una afirmación sobre el elemento, no debe tocarse.",
        )
        self.assertEqual(
            self.migrado["contenidos"][0]["texto"], {"es": "Texto turístico sobre el POI que no debe cambiar."},
        )

    def test_G_package_resultante_mantiene_referencias_validas(self):
        problemas = validar_poi_package(self.migrado, "poi-cementerio-recoleta")
        self.assertFalse(tiene_errores(problemas))

    def test_H_no_modifica_el_objeto_original(self):
        self.assertEqual(self.original, self.original_copia_de_referencia)
        self.assertEqual(self.original["poi"]["codigo"], "poi-viejo-recoleta")
        # el resultado es un dict distinto, no el mismo objeto
        self.assertIsNot(self.migrado, self.original)


class PruebasMigracionRechazada(unittest.TestCase):
    def test_E_codigo_anterior_incorrecto_lanza_error(self):
        original = _package_legado()
        copia = copy.deepcopy(original)

        with self.assertRaises(MigracionIdentidadError):
            migrar_identidad_poi_package(original, "poi-que-no-es", "poi-cementerio-recoleta")

        self.assertEqual(original, copia)  # H: no se modificó por la falla

    def test_F_codigo_anterior_igual_a_canonico_lanza_error(self):
        original = _package_legado()
        original["poi"]["codigo"] = "poi-cementerio-recoleta"
        copia = copy.deepcopy(original)

        with self.assertRaises(MigracionIdentidadError):
            migrar_identidad_poi_package(original, "poi-cementerio-recoleta", "poi-cementerio-recoleta")

        self.assertEqual(original, copia)

    def test_colision_con_codigo_ya_usado_es_ambigua(self):
        original = _package_legado()
        copia = copy.deepcopy(original)

        with self.assertRaises(MigracionIdentidadError):
            # "obra-x" ya existe en el package -- migrar hacia ese codigo sería una colisión.
            migrar_identidad_poi_package(original, "poi-viejo-recoleta", "obra-x")

        self.assertEqual(original, copia)

    def test_package_no_dict_lanza_error(self):
        with self.assertRaises(MigracionIdentidadError):
            migrar_identidad_poi_package(["no", "es", "un", "dict"], "a", "b")


class PruebasCamposPoiCanonicos(unittest.TestCase):
    """Corrección genérica de otros campos del POI (no solo `codigo`) --
    necesaria para que UBIGUIA resuelva REUSE puro y no UPDATE cuando
    algún otro campo editable (`nombre`, `tipo`) del POI padre no
    coincide con el valor real ya persistido."""

    def test_corrige_nombre_y_lo_reporta(self):
        original = _package_legado()
        self.assertEqual(original["poi"]["nombre"], "POI Legado")

        migrado, reporte = migrar_identidad_poi_package(
            original, "poi-viejo-recoleta", "poi-cementerio-recoleta",
            campos_poi_canonicos={"nombre": "Cementerio de la Recoleta"},
        )

        self.assertEqual(migrado["poi"]["nombre"], "Cementerio de la Recoleta")
        self.assertEqual(len(reporte.campos_poi_migrados), 1)
        self.assertEqual(reporte.campos_poi_migrados[0].campo, "nombre")
        self.assertEqual(reporte.campos_poi_migrados[0].valor_anterior, "POI Legado")
        self.assertEqual(reporte.campos_poi_migrados[0].valor_nuevo, "Cementerio de la Recoleta")
        # el original no se modificó
        self.assertEqual(original["poi"]["nombre"], "POI Legado")

    def test_no_reporta_cambio_si_el_valor_ya_coincidia(self):
        original = _package_legado()
        migrado, reporte = migrar_identidad_poi_package(
            original, "poi-viejo-recoleta", "poi-cementerio-recoleta",
            campos_poi_canonicos={"nombre": "POI Legado"},  # ya es ese valor
        )
        self.assertEqual(migrado["poi"]["nombre"], "POI Legado")
        self.assertEqual(reporte.campos_poi_migrados, [])

    def test_campo_no_corregible_lanza_error(self):
        original = _package_legado()
        copia = copy.deepcopy(original)
        with self.assertRaises(MigracionIdentidadError):
            migrar_identidad_poi_package(
                original, "poi-viejo-recoleta", "poi-cementerio-recoleta",
                campos_poi_canonicos={"codigo": "otra-cosa"},  # codigo tiene su propio parámetro
            )
        self.assertEqual(original, copia)

        with self.assertRaises(MigracionIdentidadError):
            migrar_identidad_poi_package(
                original, "poi-viejo-recoleta", "poi-cementerio-recoleta",
                campos_poi_canonicos={"campo_inventado": "x"},
            )
        self.assertEqual(original, copia)

    def test_valor_no_string_lanza_error(self):
        original = _package_legado()
        copia = copy.deepcopy(original)
        with self.assertRaises(MigracionIdentidadError):
            migrar_identidad_poi_package(
                original, "poi-viejo-recoleta", "poi-cementerio-recoleta",
                campos_poi_canonicos={"nombre": 123},
            )
        self.assertEqual(original, copia)

    def test_resultado_con_nombre_corregido_sigue_siendo_valido(self):
        original = _package_legado()
        migrado, _ = migrar_identidad_poi_package(
            original, "poi-viejo-recoleta", "poi-cementerio-recoleta",
            campos_poi_canonicos={"nombre": "Cementerio de la Recoleta"},
        )
        problemas = validar_poi_package(migrado, "poi-cementerio-recoleta")
        self.assertFalse(tiene_errores(problemas))
        # el resto del package (fuera de poi.nombre) sigue intacto
        self.assertEqual(migrado["elementos"][0]["codigo"], "elemento-x")


if __name__ == "__main__":
    unittest.main()
