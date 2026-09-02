"""Pruebas del validador local de POI_PACKAGE (M7.2A, sección 17).

Cubre explícitamente el mínimo pedido: codigo faltante, codigo
duplicado, referencia inexistente, enum inválido, claim sin evidencia,
más de un PRINCIPAL por entidad -- más lo que M7.2A agrega sin costo
adicional: autoreferencia en RELACION, LOCAL_UPLOAD, imagen sin
derechos, arrays vacíos válidos, juego con cero zonas válido.

Ejecutar con:  python -m unittest discover -s tests -v
"""
import copy
import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from motor_investigacion.poi_package.validador import (  # noqa: E402
    NIVEL_ADVERTENCIA,
    NIVEL_ERROR,
    tiene_errores,
    validar_poi_package,
)


def _package_valido() -> dict:
    """Un POI_PACKAGE pequeño pero íntegramente válido: cero errores y
    cero advertencias esperadas. Cada prueba parte de una copia de
    este dict y lo rompe de una forma puntual."""
    return {
        "schema_version": "1.0",
        "package": {"source_type": "IMPORT", "actor": "test", "generated_at": None},
        "poi": {"codigo": "poi-test", "tipo": "CEMENTERIO", "nombre": "POI de prueba"},
        "obras": [{"codigo": "obra-test", "poi_ref": "poi-test", "tipo": "TUMBA", "nombre": "Obra de prueba"}],
        "elementos": [{
            "codigo": "elemento-test", "obra_ref": "obra-test", "tipo": "ESCULTURA",
            "nombre": "Elemento de prueba", "observable": True,
        }],
        "subelementos": [],
        "personas": [{"codigo": "persona-test", "nombre": "Persona", "nombre_alternativo": "", "resumen_identificacion": ""}],
        "historias": [], "acontecimientos": [],
        "simbolos": [{"codigo": "simbolo-test", "nombre": "Símbolo", "descripcion_general": ""}],
        "relaciones": [
            {"codigo": "relacion-test", "tipo": "ENTERRADO_EN", "origen_ref": "persona-test", "destino_ref": "obra-test"},
        ],
        "fuentes": [{
            "codigo": "fuente-test", "tipo_fuente": "OFICIAL_INSTITUCIONAL", "titulo": "Fuente de prueba",
            "autor_institucion": "", "url": "", "referencia": "", "fecha": None, "fecha_consulta": "",
            "calidad": "A", "notas": "",
        }],
        "evidencias": [{
            "codigo": "evidencia-test", "fuente_ref": "fuente-test", "tipo": "DOCUMENTO",
            "detalle": "Detalle de prueba.", "ubicacion_en_fuente": "",
        }],
        "afirmaciones": [{
            "codigo": "afirmacion-test", "entidad_ref": "elemento-test", "tipo": "OBSERVACION",
            "texto": "Texto de prueba.", "certeza": "ALTA",
            "evidencias": [{"evidencia_ref": "evidencia-test", "stance": "APOYA"}],
        }],
        "discrepancias": [],
        "contenidos": [{
            "codigo": "contenido-test", "entidad_ref": "obra-test", "tipo": "PRINCIPAL",
            "titulo": None, "texto": {"es": "Texto turístico de prueba."}, "orden": 0,
            "afirmaciones_ref": ["afirmacion-test"],
        }],
        "imagenes": [],
        "zonas_imagen": [],
        "juegos_observacion": [{
            "codigo": "juego-test", "entidad_ref": "elemento-test", "tipo": "ENCONTRAR",
            "consigna": {"es": "Encontrá X."}, "pista": None,
            "explicacion_post_respuesta": {"es": "Explicación."}, "orden": 0, "zonas_imagen_ref": [],
        }],
    }


class PruebasPackageValido(unittest.TestCase):
    def test_package_valido_no_produce_ningun_problema(self):
        problemas = validar_poi_package(_package_valido())
        self.assertEqual(problemas, [])
        self.assertFalse(tiene_errores(problemas))

    def test_arrays_vacios_son_validos(self):
        """Un package mínimo -- solo POI, una AFIRMACION con su
        EVIDENCIA/FUENTE, el resto de las 17 colecciones vacías --
        no debe producir ningún error (M7.2A sección 4)."""
        datos = {
            "schema_version": "1.0",
            "package": {"source_type": "IMPORT", "actor": "test", "generated_at": None},
            "poi": {"codigo": "poi-min", "tipo": "CEMENTERIO", "nombre": "Mínimo"},
            "obras": [], "elementos": [], "subelementos": [], "personas": [], "historias": [],
            "acontecimientos": [], "simbolos": [], "relaciones": [],
            "fuentes": [{
                "codigo": "fuente-min", "tipo_fuente": "WEB", "titulo": "F", "autor_institucion": "",
                "url": "", "referencia": "", "fecha": None, "fecha_consulta": "", "calidad": "D", "notas": "",
            }],
            "evidencias": [{
                "codigo": "evidencia-min", "fuente_ref": "fuente-min", "tipo": "OTRO",
                "detalle": "d", "ubicacion_en_fuente": "",
            }],
            "afirmaciones": [{
                "codigo": "afirmacion-min", "entidad_ref": "poi-min", "tipo": "HIPOTESIS", "texto": "t",
                "certeza": "BAJA", "evidencias": [{"evidencia_ref": "evidencia-min", "stance": "APOYA"}],
            }],
            "discrepancias": [], "contenidos": [], "imagenes": [], "zonas_imagen": [], "juegos_observacion": [],
        }
        problemas = validar_poi_package(datos)
        self.assertFalse(tiene_errores(problemas))

    def test_juego_con_cero_zonas_es_valido(self):
        """Un juego in situ con zonas_imagen_ref: [] es válido (M7.2A
        sección 12) -- ya cubierto por _package_valido(), se deja
        explícito para trazabilidad directa con el requisito."""
        datos = _package_valido()
        self.assertEqual(datos["juegos_observacion"][0]["zonas_imagen_ref"], [])
        problemas = validar_poi_package(datos)
        self.assertFalse(tiene_errores(problemas))


class PruebasCodigoFaltanteYDuplicado(unittest.TestCase):
    def test_codigo_faltante_es_error(self):
        datos = _package_valido()
        datos["elementos"][0]["codigo"] = ""
        problemas = validar_poi_package(datos)
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.campo == "codigo" for p in problemas))

    def test_codigo_duplicado_entre_colecciones_entidad_es_error(self):
        """El mismo codigo en dos colecciones ENTIDAD distintas (por
        ejemplo un ELEMENTO y una PERSONA) es un error: comparten un
        único espacio de nombres real (M7.1B)."""
        datos = _package_valido()
        datos["personas"][0]["codigo"] = "elemento-test"  # mismo codigo que el elemento
        problemas = validar_poi_package(datos)
        self.assertTrue(any(p.nivel == NIVEL_ERROR and "duplicado" in p.mensaje for p in problemas))

    def test_codigo_duplicado_dentro_de_tabla_propia_es_error(self):
        datos = _package_valido()
        datos["fuentes"].append(copy.deepcopy(datos["fuentes"][0]))  # mismo codigo
        problemas = validar_poi_package(datos)
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.coleccion == "fuentes" for p in problemas))

    def test_mismo_codigo_en_dos_tablas_propias_distintas_no_es_error(self):
        """FUENTE y EVIDENCIA tienen espacios de nombres independientes
        entre sí (M7.1B): coincidir de casualidad no es un error."""
        datos = _package_valido()
        datos["evidencias"][0]["codigo"] = datos["fuentes"][0]["codigo"]
        datos["afirmaciones"][0]["evidencias"][0]["evidencia_ref"] = datos["fuentes"][0]["codigo"]
        problemas = validar_poi_package(datos)
        self.assertFalse(tiene_errores(problemas))


class PruebasReferencias(unittest.TestCase):
    def test_referencia_inexistente_es_advertencia_no_error(self):
        """Una referencia que no resuelve dentro del package es
        advertencia, nunca error: puede ser reutilización real contra
        UBIGUIA, no verificable sin red (M7.2A sección 7)."""
        datos = _package_valido()
        datos["elementos"][0]["obra_ref"] = "obra-que-no-existe-en-el-package"
        problemas = validar_poi_package(datos)
        self.assertFalse(tiene_errores(problemas))
        self.assertTrue(any(p.nivel == NIVEL_ADVERTENCIA and "no resuelve" in p.mensaje for p in problemas))

    def test_referencia_vacia_no_produce_advertencia(self):
        """Una ref opcional dejada en '' (no provista) no debe generar
        ruido -- solo se chequean refs con un valor real."""
        datos = _package_valido()
        datos["imagenes"] = [{
            "codigo": "imagen-test", "entidad_ref": "elemento-test",
            "asset": {"kind": "REMOTE_URL", "url": "https://ejemplo.invalid/x", "asset_ref": ""},
            "descripcion": None, "alt": None, "autor": "", "derechos": "CC0 (verificado)",
            "fuente_ref": "", "orden": 0,
        }]
        problemas = validar_poi_package(datos)
        self.assertFalse(any(p.campo == "fuente_ref" for p in problemas))


class PruebasEnums(unittest.TestCase):
    def test_enum_invalido_en_tipo_de_afirmacion_es_error(self):
        datos = _package_valido()
        datos["afirmaciones"][0]["tipo"] = "TIPO_INVENTADO"
        problemas = validar_poi_package(datos)
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.coleccion == "afirmaciones" and p.campo == "tipo" for p in problemas))

    def test_enum_invalido_en_certeza_es_error(self):
        datos = _package_valido()
        datos["afirmaciones"][0]["certeza"] = "SEGURISIMO"
        problemas = validar_poi_package(datos)
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.campo == "certeza" for p in problemas))

    def test_enum_invalido_en_calidad_de_fuente_es_error(self):
        datos = _package_valido()
        datos["fuentes"][0]["calidad"] = "S"
        problemas = validar_poi_package(datos)
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.coleccion == "fuentes" and p.campo == "calidad" for p in problemas))

    def test_catalogo_desconocido_es_advertencia_no_error(self):
        """Un `tipo` fuera de CATALOGOS_CONOCIDOS es advertencia: la
        lista es orientativa, no autoritativa (M7.2A sección 8)."""
        datos = _package_valido()
        datos["elementos"][0]["tipo"] = "TIPO_NUEVO_NO_SEMBRADO_TODAVIA"
        problemas = validar_poi_package(datos)
        self.assertFalse(tiene_errores(problemas))
        self.assertTrue(any(p.nivel == NIVEL_ADVERTENCIA and p.coleccion == "elementos" for p in problemas))


class PruebasClaimsYPrincipal(unittest.TestCase):
    def test_claim_sin_evidencia_es_error(self):
        datos = _package_valido()
        datos["afirmaciones"][0]["evidencias"] = []
        problemas = validar_poi_package(datos)
        self.assertTrue(any(
            p.nivel == NIVEL_ERROR and p.coleccion == "afirmaciones" and "evidencia" in p.mensaje
            for p in problemas
        ))

    def test_hipotesis_baja_tambien_requiere_evidencia(self):
        """M7.2A sección 9: una HIPOTESIS de certeza BAJA sigue
        necesitando evidencia -- no hay excepción por tipo ni certeza."""
        datos = _package_valido()
        datos["afirmaciones"][0]["tipo"] = "HIPOTESIS"
        datos["afirmaciones"][0]["certeza"] = "BAJA"
        datos["afirmaciones"][0]["evidencias"] = []
        problemas = validar_poi_package(datos)
        self.assertTrue(tiene_errores(problemas))

    def test_dos_principal_para_la_misma_entidad_es_error(self):
        datos = _package_valido()
        segundo_principal = copy.deepcopy(datos["contenidos"][0])
        segundo_principal["codigo"] = "contenido-test-2"
        datos["contenidos"].append(segundo_principal)
        problemas = validar_poi_package(datos)
        self.assertTrue(any(
            p.nivel == NIVEL_ERROR and p.coleccion == "contenidos" and "PRINCIPAL" in p.mensaje
            for p in problemas
        ))

    def test_un_principal_y_varios_saber_mas_no_es_error(self):
        datos = _package_valido()
        saber_mas = copy.deepcopy(datos["contenidos"][0])
        saber_mas["codigo"] = "contenido-saber-mas"
        saber_mas["tipo"] = "SABER_MAS"
        datos["contenidos"].append(saber_mas)
        problemas = validar_poi_package(datos)
        self.assertFalse(tiene_errores(problemas))


class PruebasReglasAdicionales(unittest.TestCase):
    def test_relacion_autoreferencia_es_error(self):
        datos = _package_valido()
        datos["relaciones"][0]["destino_ref"] = datos["relaciones"][0]["origen_ref"]
        problemas = validar_poi_package(datos)
        self.assertTrue(any(p.nivel == NIVEL_ERROR and p.coleccion == "relaciones" for p in problemas))

    def test_local_upload_es_error(self):
        datos = _package_valido()
        datos["imagenes"] = [{
            "codigo": "imagen-test", "entidad_ref": "elemento-test",
            "asset": {"kind": "LOCAL_UPLOAD", "url": "", "asset_ref": "abc123"},
            "descripcion": None, "alt": None, "autor": "", "derechos": "", "fuente_ref": "", "orden": 0,
        }]
        problemas = validar_poi_package(datos)
        self.assertTrue(any(p.nivel == NIVEL_ERROR and "LOCAL_UPLOAD" in p.mensaje for p in problemas))

    def test_imagen_sin_derechos_es_advertencia(self):
        datos = _package_valido()
        datos["imagenes"] = [{
            "codigo": "imagen-test", "entidad_ref": "elemento-test",
            "asset": {"kind": "REMOTE_URL", "url": "https://ejemplo.invalid/x", "asset_ref": ""},
            "descripcion": None, "alt": None, "autor": "", "derechos": "", "fuente_ref": "", "orden": 0,
        }]
        problemas = validar_poi_package(datos)
        self.assertFalse(tiene_errores(problemas))
        self.assertTrue(any(p.nivel == NIVEL_ADVERTENCIA and p.campo == "derechos" for p in problemas))

    def test_imagen_con_derechos_no_produce_advertencia(self):
        datos = _package_valido()
        datos["imagenes"] = [{
            "codigo": "imagen-test", "entidad_ref": "elemento-test",
            "asset": {"kind": "REMOTE_URL", "url": "https://ejemplo.invalid/x", "asset_ref": ""},
            "descripcion": None, "alt": None, "autor": "", "derechos": "CC0, dominio público confirmado",
            "fuente_ref": "", "orden": 0,
        }]
        problemas = validar_poi_package(datos)
        self.assertFalse(any(p.campo == "derechos" for p in problemas))


if __name__ == "__main__":
    unittest.main()
