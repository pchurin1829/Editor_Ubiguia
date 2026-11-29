"""Pruebas del cliente HTTP hacia UBIGUIA (M7.2B).

Todas mockeadas (`httpx.post`) -- ninguna requiere UBIGUIA levantado
(sección 16 del incremento). El test real de integración contra un
UBIGUIA local vive fuera de la suite automática (sección 17).

Ejecutar con:  python -m unittest discover -s tests -v
"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import httpx  # noqa: E402

from motor_investigacion.ubiguia_client import (  # noqa: E402
    CiudadResumen,
    ErrorClienteUbiguia,
    ErrorConfiguracionUbiguia,
    ErrorIngesta,
    PoiResumen,
    ResultadoIngesta,
    UbiguiaApiClient,
    _traducir_error,
    crear_cliente_desde_env,
)


def _respuesta(status_code: int, json_data=None, text: str = "") -> httpx.Response:
    request = httpx.Request("POST", "http://ubiguia-test.invalid/x")
    if json_data is not None:
        return httpx.Response(status_code, json=json_data, request=request)
    return httpx.Response(status_code, text=text, request=request)


def _login_ok(token: str = "tok-1") -> httpx.Response:
    return _respuesta(200, {
        "access_token": token, "token_type": "bearer",
        "admin": {"id": 1, "name": "Admin", "email": "admin@ubiguia.com", "created_at": "2026-09-01T00:00:00Z"},
    })


def _ingestion_result(**overrides) -> dict:
    datos = {
        "success": True, "poi_codigo": "poi-x", "created": 1, "updated": 0, "reused": 2,
        "created_by_type": {"obras": 1}, "updated_by_type": {}, "reused_by_type": {"pois": 1, "elementos": 1},
        "warnings": [], "errors": [],
    }
    datos.update(overrides)
    return datos


class PruebasTraduccionErrores(unittest.TestCase):
    def test_unknown_catalog_code_interpola_el_valor(self):
        error = ErrorIngesta(path="poi", code="UNKNOWN_CATALOG_CODE", message="'PLAZA' no existe en tipos_poi. No se autocrea.")
        self.assertEqual(error.mensaje_legible(), "UBIGUIA todavía no reconoce el tipo PLAZA.")

    def test_claim_without_evidence(self):
        error = ErrorIngesta(path="afirmaciones[0]", code="CLAIM_WITHOUT_EVIDENCE", message="sin evidencia")
        self.assertEqual(error.mensaje_legible(), "Hay una afirmación sin evidencia.")

    def test_unknown_reference_interpola_el_valor(self):
        error = ErrorIngesta(path="contenidos[0]", code="UNKNOWN_REFERENCE", message="codigo 'elemento-x' no existe (ni en este package ni en la base).")
        self.assertIn("elemento-x", error.mensaje_legible())

    def test_immutable_structure_conflict(self):
        error = ErrorIngesta(path="elementos[0]", code="IMMUTABLE_STRUCTURE_CONFLICT", message="'obra_id' de 'elemento-x' no puede cambiar...")
        self.assertIn("ya existe en UBIGUIA", error.mensaje_legible())

    def test_codigo_desconocido_no_lanza_y_da_mensaje_generico(self):
        error = ErrorIngesta(path="x", code="ALGO_NUEVO_NO_MAPEADO", message="detalle técnico")
        mensaje = error.mensaje_legible()
        self.assertIn("ALGO_NUEVO_NO_MAPEADO", mensaje)

    def test_mensaje_legible_nunca_reemplaza_los_campos_tecnicos(self):
        error = ErrorIngesta(path="ruta/x", code="UNKNOWN_CATALOG_CODE", message="'X' no existe.")
        error.mensaje_legible()
        self.assertEqual(error.path, "ruta/x")
        self.assertEqual(error.code, "UNKNOWN_CATALOG_CODE")
        self.assertEqual(error.message, "'X' no existe.")


class PruebasConfiguracion(unittest.TestCase):
    def setUp(self):
        self._entorno_previo = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self._entorno_previo)))

    def test_falta_configuracion_lanza_error_claro(self):
        with mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch("motor_investigacion.ubiguia_client._cargar_env_local"):
            with self.assertRaises(ErrorConfiguracionUbiguia) as ctx:
                crear_cliente_desde_env()
        self.assertIn("UBIGUIA_API_URL", str(ctx.exception))
        self.assertIn("UBIGUIA_ADMIN_EMAIL", str(ctx.exception))
        self.assertIn("UBIGUIA_ADMIN_PASSWORD", str(ctx.exception))

    def test_configuracion_completa_construye_cliente(self):
        variables = {
            "UBIGUIA_API_URL": "http://localhost:9999",
            "UBIGUIA_ADMIN_EMAIL": "admin@ubiguia.com",
            "UBIGUIA_ADMIN_PASSWORD": "clave-de-prueba",
        }
        with mock.patch.dict(os.environ, variables, clear=True), \
             mock.patch("motor_investigacion.ubiguia_client._cargar_env_local"):
            cliente = crear_cliente_desde_env()
        self.assertIsInstance(cliente, UbiguiaApiClient)
        self.assertEqual(cliente._base_url, "http://localhost:9999")
        self.assertEqual(cliente._email, "admin@ubiguia.com")

    def test_no_pide_credenciales_de_forma_interactiva(self):
        # No debe existir ningún camino que llame a input()/getpass().
        import inspect

        from motor_investigacion import ubiguia_client
        codigo_fuente = inspect.getsource(ubiguia_client)
        self.assertNotIn("input(", codigo_fuente)
        self.assertNotIn("getpass", codigo_fuente)


class PruebasCliente(unittest.TestCase):
    def _cliente(self) -> UbiguiaApiClient:
        return UbiguiaApiClient(base_url="http://ubiguia-test.invalid", email="admin@ubiguia.com", password="x")

    def test_validacion_exitosa(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(200, _ingestion_result(created=0, reused=3))]
            resultado = cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertIsInstance(resultado, ResultadoIngesta)
        self.assertTrue(resultado.success)
        self.assertEqual(resultado.reused, 3)
        self.assertEqual(resultado.errors, [])

    def test_ingesta_exitosa(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(200, _ingestion_result(created=14, updated=0, reused=3))]
            resultado = cliente.guardar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertTrue(resultado.success)
        self.assertEqual(resultado.created, 14)

    def test_error_remoto_de_negocio_no_es_excepcion(self):
        """`success: false` con `errors` es un resultado NORMAL (HTTP
        200) -- nunca una excepción."""
        cliente = self._cliente()
        datos_error = _ingestion_result(
            success=False, created=0, updated=0, reused=0,
            errors=[{"path": "poi", "code": "UNKNOWN_CATALOG_CODE", "message": "'PLAZA' no existe en tipos_poi. No se autocrea."}],
        )
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(200, datos_error)]
            resultado = cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertFalse(resultado.success)
        self.assertEqual(len(resultado.errors), 1)
        self.assertEqual(resultado.errors[0].code, "UNKNOWN_CATALOG_CODE")
        self.assertIn("PLAZA", resultado.errors[0].mensaje_legible())

    def test_error_de_autenticacion_en_login(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.return_value = _respuesta(401, text="Invalid credentials")
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertEqual(ctx.exception.status_code, 401)

    def test_backend_no_disponible_error_de_transporte(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = httpx.ConnectError("connection refused")
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertIn("no se pudo conectar", str(ctx.exception).lower())

    def test_backend_no_disponible_error_5xx(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(500, text="internal error")]
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertEqual(ctx.exception.status_code, 500)

    def test_error_http_generico_4xx(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(422, text="Unprocessable")]
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertEqual(ctx.exception.status_code, 422)

    def test_token_se_reutiliza_sin_volver_a_loguearse(self):
        """Idempotencia lógica del cliente: dos llamadas en la misma
        instancia usan el mismo token, un único login."""
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [
                _login_ok(), _respuesta(200, _ingestion_result()), _respuesta(200, _ingestion_result()),
            ]
            cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
            cliente.guardar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertEqual(mock_post.call_count, 3)  # 1 login + 2 llamadas de negocio

    def test_token_vencido_reintenta_login_una_vez(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [
                _login_ok("tok-viejo"),          # login inicial
                _respuesta(401, text="expired"),  # token vencido a mitad de sesion
                _login_ok("tok-nuevo"),           # relogin
                _respuesta(200, _ingestion_result()),  # reintento exitoso
            ]
            resultado = cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertTrue(resultado.success)
        self.assertEqual(cliente._token, "tok-nuevo")
        self.assertEqual(mock_post.call_count, 4)

    def test_401_persistente_tras_reintento_lanza_error_claro(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(401), _login_ok(), _respuesta(401)]
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertEqual(ctx.exception.status_code, 401)

    def test_no_hace_ninguna_llamada_de_red_real(self):
        # Confirma que httpx.post está efectivamente mockeado en todas
        # las pruebas de esta clase -- ninguna alcanza la red real.
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(200, _ingestion_result())]
            cliente.validar_poi_package({"poi": {"codigo": "poi-x"}})
        self.assertTrue(mock_post.called)


def _respuesta_get(status_code: int, json_data=None, text: str = "") -> httpx.Response:
    request = httpx.Request("GET", "http://ubiguia-test.invalid/x")
    if json_data is not None:
        return httpx.Response(status_code, json=json_data, request=request)
    return httpx.Response(status_code, text=text, request=request)


class PruebasListarPois(unittest.TestCase):
    """M7.4B: GET /internal/pois -- selector de POI padre."""

    def _cliente(self) -> UbiguiaApiClient:
        return UbiguiaApiClient(base_url="http://ubiguia-test.invalid", email="admin@ubiguia.com", password="x")

    def test_listar_pois_devuelve_objetos_poiresumen(self):
        cliente = self._cliente()
        datos = [
            {"codigo": "poi-cementerio-recoleta", "nombre": "Cementerio de la Recoleta", "tipo": "CEMENTERIO"},
        ]
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = [_respuesta_get(200, datos)]
            resultado = cliente.listar_pois()

        self.assertEqual(len(resultado), 1)
        self.assertIsInstance(resultado[0], PoiResumen)
        self.assertEqual(resultado[0].codigo, "poi-cementerio-recoleta")
        self.assertEqual(resultado[0].nombre, "Cementerio de la Recoleta")

    def test_listar_pois_pasa_q_como_parametro_de_query(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = [_respuesta_get(200, [])]
            cliente.listar_pois(q="recoleta")

        _, kwargs = mock_get.call_args
        self.assertEqual(kwargs["params"], {"q": "recoleta"})

    def test_listar_pois_sin_resultados_devuelve_lista_vacia(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = [_respuesta_get(200, [])]
            resultado = cliente.listar_pois(q="no-existe")

        self.assertEqual(resultado, [])

    def test_listar_pois_reutiliza_token_ya_logueado(self):
        cliente = self._cliente()
        cliente._token = "tok-ya-logueado"
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_get.side_effect = [_respuesta_get(200, [])]
            cliente.listar_pois()

        self.assertFalse(mock_post.called)  # no hizo login de nuevo

    def test_listar_pois_error_de_transporte(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = httpx.ConnectError("connection refused")
            with self.assertRaises(ErrorClienteUbiguia):
                cliente.listar_pois()

    def test_listar_pois_backend_no_disponible(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = [_respuesta_get(503, text="unavailable")]
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.listar_pois()
        self.assertEqual(ctx.exception.status_code, 503)


class PruebasListarCiudades(unittest.TestCase):
    """Sección 1 del plan de cierre (geodata/destino_ref): GET
    /recorridos/admin/ciudades -- selector de `destino_ref`."""

    def _cliente(self) -> UbiguiaApiClient:
        return UbiguiaApiClient(base_url="http://ubiguia-test.invalid", email="admin@ubiguia.com", password="x")

    def test_listar_ciudades_devuelve_objetos_ciudadresumen(self):
        cliente = self._cliente()
        datos = [{"id": 1, "nombre": "La Plata", "codigo": "la-plata"}]
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = [_respuesta_get(200, datos)]
            resultado = cliente.listar_ciudades()

        self.assertEqual(len(resultado), 1)
        self.assertIsInstance(resultado[0], CiudadResumen)
        self.assertEqual(resultado[0].codigo, "la-plata")
        self.assertEqual(resultado[0].nombre, "La Plata")

    def test_listar_ciudades_sin_resultados_devuelve_lista_vacia(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = [_respuesta_get(200, [])]
            resultado = cliente.listar_ciudades()
        self.assertEqual(resultado, [])

    def test_listar_ciudades_error_de_transporte(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = httpx.ConnectError("connection refused")
            with self.assertRaises(ErrorClienteUbiguia):
                cliente.listar_ciudades()

    def test_listar_ciudades_backend_no_disponible(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post, \
             mock.patch("motor_investigacion.ubiguia_client.httpx.get") as mock_get:
            mock_post.side_effect = [_login_ok()]
            mock_get.side_effect = [_respuesta_get(503, text="unavailable")]
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.listar_ciudades()
        self.assertEqual(ctx.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
