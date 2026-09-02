"""Pruebas de normalización centralizada de `codigo` (M7.2A).

Ejecutar con:  python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from motor_investigacion.poi_package.normalizacion import (  # noqa: E402
    LONGITUD_MAXIMA_CODIGO,
    CodigoVacioError,
    hacer_codigo_unico,
    normalizar_codigo,
)


class PruebasNormalizarCodigo(unittest.TestCase):
    def test_minusculas_y_guiones(self):
        self.assertEqual(normalizar_codigo("Sepulcro de Sarmiento"), "sepulcro-de-sarmiento")

    def test_quita_acentos_y_signos(self):
        self.assertEqual(normalizar_codigo("Cóndor (Ñandú) — símbolo"), "condor-nandu-simbolo")

    def test_colapsa_guiones_repetidos_y_extremos(self):
        self.assertEqual(normalizar_codigo("  ---Elemento---Test---  "), "elemento-test")

    def test_es_determinista(self):
        self.assertEqual(normalizar_codigo("Busto de Sarmiento"), normalizar_codigo("Busto de Sarmiento"))

    def test_texto_ya_normalizado_no_cambia(self):
        self.assertEqual(normalizar_codigo("elemento-condor-sarmiento"), "elemento-condor-sarmiento")

    def test_trunca_a_longitud_maxima(self):
        codigo = normalizar_codigo("x" * (LONGITUD_MAXIMA_CODIGO + 50))
        self.assertEqual(len(codigo), LONGITUD_MAXIMA_CODIGO)

    def test_truncado_no_termina_en_guion(self):
        # Construido para que el corte exacto en LONGITUD_MAXIMA_CODIGO caiga sobre un guion.
        base = "a" * (LONGITUD_MAXIMA_CODIGO - 1) + "-" + "b" * 10
        codigo = normalizar_codigo(base)
        self.assertFalse(codigo.endswith("-"))
        self.assertLessEqual(len(codigo), LONGITUD_MAXIMA_CODIGO)

    def test_solo_simbolos_lanza_codigo_vacio_error(self):
        with self.assertRaises(CodigoVacioError):
            normalizar_codigo("*** — ///")

    def test_cadena_vacia_lanza_codigo_vacio_error(self):
        with self.assertRaises(CodigoVacioError):
            normalizar_codigo("")

    def test_numeros_se_conservan(self):
        self.assertEqual(normalizar_codigo("Decreto 3039/1946"), "decreto-3039-1946")


class PruebasHacerCodigoUnico(unittest.TestCase):
    def test_sin_colision_devuelve_el_mismo_codigo(self):
        self.assertEqual(hacer_codigo_unico("elemento-x", set()), "elemento-x")

    def test_con_una_colision_agrega_sufijo_2(self):
        self.assertEqual(hacer_codigo_unico("elemento-x", {"elemento-x"}), "elemento-x-2")

    def test_con_varias_colisiones_incrementa_el_sufijo(self):
        usados = {"elemento-x", "elemento-x-2", "elemento-x-3"}
        self.assertEqual(hacer_codigo_unico("elemento-x", usados), "elemento-x-4")

    def test_no_modifica_el_set_recibido(self):
        usados = {"elemento-x"}
        hacer_codigo_unico("elemento-x", usados)
        self.assertEqual(usados, {"elemento-x"})

    def test_respeta_longitud_maxima_con_sufijo(self):
        codigo_largo = "x" * LONGITUD_MAXIMA_CODIGO
        resultado = hacer_codigo_unico(codigo_largo, {codigo_largo})
        self.assertLessEqual(len(resultado), LONGITUD_MAXIMA_CODIGO)
        self.assertTrue(resultado.endswith("-2"))


if __name__ == "__main__":
    unittest.main()
