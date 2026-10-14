"""Pruebas focalizadas OCT-3C — Publicación de POIs desde EDITOR_UBIGUIA.

Alcance exclusivo: cliente `publicar_poi`, botón "Publicar en UBIGUIA" y
su habilitación/confirmación. Todo mockeado -- ninguna prueba toca la red
real ni bases de UBIGUIA.

Casos:
 1. Publicación exitosa.
 2. POI ya publicado.
 3. Error 401 y reautenticación.
 4. Error 404.
 5. Error 409.
 6. Error de comunicación.
 7. Publicación deshabilitada sin guardado exitoso.
 8. Confirmación cancelada: ninguna petición.
 9. Cambio del paquete después de guardar: publicación deshabilitada.
10. Doble clic: una única petición.

Ejecutar con:  python -m unittest tests.test_oct3c_publicacion -v
"""
import gc
import json
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import httpx  # noqa: E402

from constants import POI_JSON, POI_MASTER_FILE  # noqa: E402
import ui_investigacion  # noqa: E402
from motor_investigacion import estados  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.motor import ejecutar_investigacion  # noqa: E402
from motor_investigacion.proveedor_simulado import ProveedorInvestigacionSimulado  # noqa: E402
from motor_investigacion import ubiguia_client  # noqa: E402
from motor_investigacion.ubiguia_client import (  # noqa: E402
    ErrorClienteUbiguia,
    ResultadoIngesta,
    ResultadoPublicacion,
    UbiguiaApiClient,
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


def _publicacion_json(**overrides) -> dict:
    datos = {
        "poi_codigo": "poi-x",
        "ya_estaba_publicado": False,
        "entidades_publicadas_por_tipo": {"obras": 1, "elementos": 2},
        "contenidos_publicados": 3,
        "juegos_publicados": 1,
    }
    datos.update(overrides)
    return datos


class PruebasClientePublicacion(unittest.TestCase):
    def _cliente(self) -> UbiguiaApiClient:
        return UbiguiaApiClient(base_url="http://ubiguia-test.invalid", email="admin@ubiguia.com", password="x")

    def test_1_publicacion_exitosa(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(200, _publicacion_json())]
            resultado = cliente.publicar_poi("poi-x")
        self.assertIsInstance(resultado, ResultadoPublicacion)
        self.assertNotIsInstance(resultado, ResultadoIngesta)
        self.assertEqual(resultado.poi_codigo, "poi-x")
        self.assertFalse(resultado.ya_estaba_publicado)
        self.assertEqual(resultado.contenidos_publicados, 3)
        self.assertEqual(resultado.juegos_publicados, 1)
        # La publicación viaja solo en la URL, sin POI_PACKAGE en el cuerpo.
        url_publicar = mock_post.call_args_list[1].args[0]
        self.assertIn("/api/v1/internal/pois/poi-x/publicar", url_publicar)
        kwargs_publicar = mock_post.call_args_list[1].kwargs
        self.assertNotIn("content", kwargs_publicar)
        self.assertNotIn("json", kwargs_publicar)

    def test_2_poi_ya_publicado(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(200, _publicacion_json(ya_estaba_publicado=True))]
            resultado = cliente.publicar_poi("poi-x")
        self.assertTrue(resultado.ya_estaba_publicado)
        self.assertEqual(resultado.poi_codigo, "poi-x")

    def test_3_error_401_reautentica_una_vez(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [
                _login_ok("tok-viejo"),
                _respuesta(401, text="expired"),
                _login_ok("tok-nuevo"),
                _respuesta(200, _publicacion_json()),
            ]
            resultado = cliente.publicar_poi("poi-x")
        self.assertEqual(resultado.poi_codigo, "poi-x")
        self.assertEqual(cliente._token, "tok-nuevo")
        self.assertEqual(mock_post.call_count, 4)

    def test_4_error_404_poi_inexistente(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(404, text="not found")]
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.publicar_poi("poi-fantasma")
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertIn("poi-fantasma", str(ctx.exception))

    def test_5_error_409_poi_archivado(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(409, text="archived")]
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.publicar_poi("poi-x")
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("archivado", str(ctx.exception).lower())

    def test_6_error_de_comunicacion(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), httpx.ConnectError("connection refused")]
            with self.assertRaises(ErrorClienteUbiguia) as ctx:
                cliente.publicar_poi("poi-x")
        self.assertIn("no se pudo conectar", str(ctx.exception).lower())

    def test_respuesta_inesperada_sin_campos(self):
        cliente = self._cliente()
        with mock.patch("motor_investigacion.ubiguia_client.httpx.post") as mock_post:
            mock_post.side_effect = [_login_ok(), _respuesta(200, {"inesperado": True})]
            with self.assertRaises(ErrorClienteUbiguia):
                cliente.publicar_poi("poi-x")


def _crear_poi_de_prueba(base_dir: Path) -> Path:
    poi_dir = base_dir / "01-POI de Prueba OCT3C"
    poi_dir.mkdir(parents=True, exist_ok=True)
    (poi_dir / POI_JSON).write_text(
        json.dumps(
            {
                "poi_id": "poi-oct3c-001",
                "poi_name": "POI de Prueba OCT3C",
                "category": "Prueba",
                "country": "ARGENTINA",
                "province": "BUENOS AIRES",
                "city": "CIUDAD DE PRUEBA",
            },
            ensure_ascii=False,
            indent=4,
        ),
        encoding="utf-8",
    )
    (poi_dir / POI_MASTER_FILE).write_text("# POI MASTER\n\n# POI de Prueba OCT3C\n", encoding="utf-8")
    return poi_dir


class EditorFalso(tk.Toplevel):
    def __init__(self, master, poi_dir: Path):
        super().__init__(master)
        self.withdraw()
        self._poi_dir = poi_dir
        self.status_var = tk.StringVar(value="")
        self._seleccion: list[str] = []
        self.build_ui()

    def build_ui(self):
        self.main_frame = ttk.Frame(self)
        self.main_frame.pack()

    def update_status(self):
        if not self._seleccion:
            self.status_var.set("Seleccione un POI para ver su estado.")
        else:
            self.status_var.set(f"{self._poi_dir.name}\n\nEstado base de prueba")

    def selected_names(self):
        return self._seleccion

    def selected_path(self):
        return self._poi_dir if self._seleccion else None

    def current_city_path(self):
        return self._poi_dir.parent

    def seleccionar_poi_de_prueba(self):
        self._seleccion = [self._poi_dir.name]


ui_investigacion.apply_investigacion_ui(EditorFalso)


class PruebasUIPublicacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._raiz = tk.Tk()
        cls._raiz.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls._raiz.destroy()
        gc.collect()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.poi_dir = _crear_poi_de_prueba(Path(self._tmp.name))
        ejecutar_investigacion(self.poi_dir, ProveedorInvestigacionSimulado())
        self.editor = EditorFalso(self._raiz, self.poi_dir)
        self.addCleanup(self.editor.destroy)
        self.editor.seleccionar_poi_de_prueba()
        self.editor.update_status()
        self.editor.revisar_investigacion_seleccionada()
        self.addCleanup(self.editor.ventana_revision.destroy)
        self.ventana = self.editor.ventana_revision

    def _esperar(self, condicion, timeout=5.0):
        inicio = time.monotonic()
        while time.monotonic() - inicio < timeout:
            self.editor.update()
            if condicion():
                return
            time.sleep(0.02)
        raise AssertionError("Timeout esperando condición asíncrona.")

    def _guardar_exitoso_y_esperar_publicar_habilitado(self):
        cliente_falso = mock.Mock()
        cliente_falso.validar_poi_package.return_value = ubiguia_client.ResultadoIngesta(
            success=True, poi_codigo="poi-x", created=0, updated=0, reused=1)
        cliente_falso.guardar_poi_package.return_value = ubiguia_client.ResultadoIngesta(
            success=True, poi_codigo="poi-x", created=2, updated=0, reused=1)
        with (
            mock.patch.object(ui_investigacion, "crear_cliente_desde_env", return_value=cliente_falso),
            mock.patch.object(ui_investigacion.messagebox, "askyesno", return_value=True),
            mock.patch.object(ui_investigacion.messagebox, "showinfo"),
        ):
            self.ventana.btn_guardar_ubiguia.invoke()
            self._esperar(lambda: str(self.ventana.btn_publicar_ubiguia["state"]) == "normal")
        return cliente_falso

    def test_7_publicacion_deshabilitada_sin_guardado_exitoso(self):
        self.assertEqual(str(self.ventana.btn_publicar_ubiguia["state"]), "disabled")
        with (
            mock.patch.object(ui_investigacion, "crear_cliente_desde_env") as mock_crear,
            mock.patch.object(ui_investigacion.messagebox, "showwarning") as mock_warn,
        ):
            ui_investigacion._publicar_en_ubiguia(self.editor, self.ventana, self.poi_dir)
            self.editor.update()
        mock_crear.assert_not_called()
        mock_warn.assert_called_once()

    def test_8_confirmacion_cancelada_ninguna_peticion(self):
        self._guardar_exitoso_y_esperar_publicar_habilitado()
        cliente_falso = mock.Mock()
        with (
            mock.patch.object(ui_investigacion, "crear_cliente_desde_env", return_value=cliente_falso),
            mock.patch.object(ui_investigacion.messagebox, "askyesno", return_value=False) as mock_ask,
        ):
            ui_investigacion._publicar_en_ubiguia(self.editor, self.ventana, self.poi_dir)
            self.editor.update()
        mock_ask.assert_called_once()
        texto = mock_ask.call_args[0][1]
        # Advertencia sobre el árbol completo y borradores.
        self.assertIn("TODO el árbol", texto)
        self.assertIn("borrador", texto.lower())
        cliente_falso.publicar_poi.assert_not_called()
        # Sigue habilitado: cancelar no invalida el guardado.
        self.assertEqual(str(self.ventana.btn_publicar_ubiguia["state"]), "normal")

    def test_9_cambio_del_paquete_invalida_publicacion(self):
        self._guardar_exitoso_y_esperar_publicar_habilitado()
        # Simula edición del paquete después del guardado.
        paquete = adaptador_poi.leer_poi_package(self.poi_dir)
        paquete["poi"]["nombre"] = "Nombre modificado tras guardar"
        adaptador_poi.escribir_poi_package(self.poi_dir, paquete)
        ui_investigacion._refrescar_boton_publicar(self.ventana, self.poi_dir)
        self.assertEqual(str(self.ventana.btn_publicar_ubiguia["state"]), "disabled")
        # Intentar publicar no llama al backend.
        cliente_falso = mock.Mock()
        with (
            mock.patch.object(ui_investigacion, "crear_cliente_desde_env", return_value=cliente_falso),
            mock.patch.object(ui_investigacion.messagebox, "showwarning"),
        ):
            ui_investigacion._publicar_en_ubiguia(self.editor, self.ventana, self.poi_dir)
            self.editor.update()
        cliente_falso.publicar_poi.assert_not_called()

    def test_10_doble_clic_una_unica_peticion(self):
        self._guardar_exitoso_y_esperar_publicar_habilitado()
        cliente_falso = mock.Mock()

        def _publicar_lento(codigo):
            time.sleep(0.6)
            return ubiguia_client.ResultadoPublicacion(
                poi_codigo=codigo, ya_estaba_publicado=False,
                entidades_publicadas_por_tipo={"obras": 1},
                contenidos_publicados=2, juegos_publicados=1)

        cliente_falso.publicar_poi.side_effect = _publicar_lento
        with (
            mock.patch.object(ui_investigacion, "crear_cliente_desde_env", return_value=cliente_falso),
            mock.patch.object(ui_investigacion.messagebox, "askyesno", return_value=True),
            mock.patch.object(ui_investigacion.messagebox, "showinfo"),
        ):
            ui_investigacion._publicar_en_ubiguia(self.editor, self.ventana, self.poi_dir)
            # Segundo intento mientras la primera publicación sigue en curso.
            ui_investigacion._publicar_en_ubiguia(self.editor, self.ventana, self.poi_dir)
            self._esperar(
                lambda: self.ventana.estado_ubiguia_var.get() == ui_investigacion.ESTADO_UBIGUIA_PUBLICADO,
                timeout=8.0)
        self.assertEqual(cliente_falso.publicar_poi.call_count, 1)
        # Usa el código confirmado por el backend tras el guardado.
        self.assertEqual(cliente_falso.publicar_poi.call_args[0][0], "poi-x")

    def test_publicacion_exitosa_muestra_resultado(self):
        self._guardar_exitoso_y_esperar_publicar_habilitado()
        cliente_falso = mock.Mock()
        cliente_falso.publicar_poi.return_value = ubiguia_client.ResultadoPublicacion(
            poi_codigo="poi-x", ya_estaba_publicado=False,
            entidades_publicadas_por_tipo={"obras": 1},
            contenidos_publicados=2, juegos_publicados=1)
        with (
            mock.patch.object(ui_investigacion, "crear_cliente_desde_env", return_value=cliente_falso),
            mock.patch.object(ui_investigacion.messagebox, "askyesno", return_value=True),
            mock.patch.object(ui_investigacion.messagebox, "showinfo") as mock_info,
        ):
            ui_investigacion._publicar_en_ubiguia(self.editor, self.ventana, self.poi_dir)
            self._esperar(
                lambda: self.ventana.estado_ubiguia_var.get() == ui_investigacion.ESTADO_UBIGUIA_PUBLICADO,
                timeout=8.0)
        mock_info.assert_called_once()
        self.assertIn("poi-x", mock_info.call_args[0][1])


if __name__ == "__main__":
    unittest.main()
