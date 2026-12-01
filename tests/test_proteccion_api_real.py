"""Protección contra el consumo accidental de APIs pagas en pruebas
(`motor_investigacion.proteccion_api_real`). Todas simuladas: ningún
cliente real llega a construirse ni se hace ninguna solicitud HTTP.

Ejecutar con:  python -m unittest tests.test_proteccion_api_real -v
"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import anthropic  # noqa: E402

from motor_investigacion import proteccion_api_real, proveedor_activo  # noqa: E402
from motor_investigacion.proveedor_anthropic import (  # noqa: E402
    ErrorProveedorAnthropic,
    ProveedorInvestigacionAnthropic,
)
from motor_investigacion.proveedor_anthropic_etapas import ProveedorAnthropicPorEtapas  # noqa: E402
from motor_investigacion.proveedor_etapas_simulado import ProveedorEtapasSimulado  # noqa: E402
from motor_investigacion.proveedor_simulado import ProveedorInvestigacionSimulado  # noqa: E402

VAR = proteccion_api_real.VARIABLE_AUTORIZACION


class _ClienteEspia(anthropic.Anthropic):
    """Clase real (subclase del SDK) que nunca abre conexiones: si se
    construye, registra la construcción y corta."""
    construcciones = 0

    def __init__(self, *args, **kwargs):  # noqa: D401
        type(self).construcciones += 1
        raise RuntimeError("cliente espía construido")


def _sin_autorizacion():
    entorno = {k: v for k, v in os.environ.items() if k != VAR}
    return mock.patch.dict(os.environ, entorno, clear=True)


class PruebasDeteccion(unittest.TestCase):
    def test_detecta_que_corre_dentro_de_pruebas(self):
        self.assertTrue(proteccion_api_real.en_pruebas_automatizadas())

    def test_sin_autorizacion_esta_bloqueada(self):
        with _sin_autorizacion():
            self.assertTrue(proteccion_api_real.api_real_bloqueada())

    def test_con_autorizacion_explicita_no_esta_bloqueada(self):
        with mock.patch.dict(os.environ, {VAR: "1"}):
            self.assertFalse(proteccion_api_real.api_real_bloqueada())

    def test_valores_distintos_de_1_no_autorizan(self):
        for valor in ("", "0", "true", "si"):
            with mock.patch.dict(os.environ, {VAR: valor}):
                self.assertTrue(proteccion_api_real.api_real_bloqueada(), valor)


class PruebasSeleccionDeProveedor(unittest.TestCase):
    """Con USAR_PROVEEDOR_REAL=True (configuración operativa), las
    pruebas ordinarias reciben siempre el proveedor simulado."""

    def test_crear_proveedor_usa_simulado_aunque_la_constante_sea_true(self):
        with _sin_autorizacion(), mock.patch.object(proveedor_activo, "USAR_PROVEEDOR_REAL", True):
            self.assertIsInstance(proveedor_activo.crear_proveedor(), ProveedorInvestigacionSimulado)

    def test_crear_proveedor_etapas_usa_simulado_aunque_la_constante_sea_true(self):
        with _sin_autorizacion(), mock.patch.object(proveedor_activo, "USAR_PROVEEDOR_REAL", True):
            self.assertIsInstance(proveedor_activo.crear_proveedor_etapas(), ProveedorEtapasSimulado)

    def test_con_autorizacion_se_respeta_la_constante(self):
        with mock.patch.dict(os.environ, {VAR: "1"}), \
                mock.patch.object(proveedor_activo, "USAR_PROVEEDOR_REAL", True):
            self.assertIsInstance(proveedor_activo.crear_proveedor_etapas(), ProveedorAnthropicPorEtapas)

    def test_constante_false_sigue_siendo_simulado_con_autorizacion(self):
        with mock.patch.dict(os.environ, {VAR: "1"}), \
                mock.patch.object(proveedor_activo, "USAR_PROVEEDOR_REAL", False):
            self.assertIsInstance(proveedor_activo.crear_proveedor(), ProveedorInvestigacionSimulado)


class PruebasBarreraCliente(unittest.TestCase):
    """Segunda barrera: aunque una prueba instancie directamente el
    proveedor real con una clave presente, el cliente real del SDK no
    se construye sin autorización."""

    def setUp(self):
        _ClienteEspia.construcciones = 0

    def test_bloquea_el_cliente_real_sin_autorizacion(self):
        with _sin_autorizacion(), \
                mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "clave-falsa"}), \
                mock.patch.object(anthropic, "Anthropic", _ClienteEspia):
            for proveedor in (ProveedorInvestigacionAnthropic(), ProveedorAnthropicPorEtapas()):
                with self.assertRaises(ErrorProveedorAnthropic) as ctx:
                    proveedor._crear_cliente()
                self.assertIn(VAR, str(ctx.exception))
        self.assertEqual(_ClienteEspia.construcciones, 0)

    def test_el_mensaje_no_expone_la_clave(self):
        with _sin_autorizacion(), \
                mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "clave-secreta-123"}), \
                mock.patch.object(anthropic, "Anthropic", _ClienteEspia):
            with self.assertRaises(ErrorProveedorAnthropic) as ctx:
                ProveedorInvestigacionAnthropic()._crear_cliente()
        self.assertNotIn("clave-secreta-123", str(ctx.exception))

    def test_con_autorizacion_la_barrera_deja_pasar(self):
        with mock.patch.dict(os.environ, {VAR: "1", "ANTHROPIC_API_KEY": "clave-falsa"}), \
                mock.patch.object(anthropic, "Anthropic", _ClienteEspia):
            with self.assertRaises(RuntimeError):
                ProveedorInvestigacionAnthropic()._crear_cliente()
        self.assertEqual(_ClienteEspia.construcciones, 1)

    def test_un_cliente_mockeado_por_la_prueba_sigue_funcionando(self):
        with _sin_autorizacion(), \
                mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "clave-falsa"}), \
                mock.patch.object(anthropic, "Anthropic") as ClienteFalso:
            cliente = ProveedorInvestigacionAnthropic()._crear_cliente()
        self.assertIs(cliente, ClienteFalso.return_value)


if __name__ == "__main__":
    unittest.main()
