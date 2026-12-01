"""Diálogo "Ubicación del POI" (segundo ciclo visual, 2026-12-01): con
UBIGUIA no disponible, el mensaje de error dejaba los botones fuera de
la ventana. Backend simulado localmente (nunca se conecta a nada)."""
import sys
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ / "src") not in sys.path:
    sys.path.insert(0, str(RAIZ / "src"))

import ui_main  # noqa: E402
from motor_investigacion.ubiguia_client import ErrorClienteUbiguia  # noqa: E402

DESTINO = "destino.argentina.buenos-aires.la-plata"
ERROR_CONEXION = ErrorClienteUbiguia(
    "No se pudo conectar con UBIGUIA en http://127.0.0.1:8001: [WinError 10061] No se puede establecer una "
    "conexión ya que el equipo de destino denegó expresamente dicha conexión"
)


def _cliente_ok():
    return SimpleNamespace(listar_ciudades=lambda: [
        SimpleNamespace(codigo=DESTINO, nombre="La Plata"),
        SimpleNamespace(codigo="destino.argentina.caba", nombre="CABA"),
    ])


class PruebasDialogoUbicacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.geometry("900x600+200+120")
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def _abrir(self, cliente, accion, lat=-34.909722, lng=-57.933611, destino=DESTINO):
        """Abre el diálogo real; `accion(win)` se ejecuta cuando terminó
        la consulta (simulada) a UBIGUIA y devuelve las observaciones."""
        observado = {}

        def _cuando_listo(intentos=0):
            dialogos = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]
            texto = "".join(str(l.cget("text")) for w in dialogos for l in _labels(w))
            if (not dialogos or "Cargando" in texto) and intentos < 60:
                self.root.after(100, lambda: _cuando_listo(intentos + 1))
                return
            win = dialogos[-1]
            win.update()
            observado.update(_medir(win, self.root))
            accion(win)

        parche = mock.patch.object(ui_main, "crear_cliente_desde_env",
                                   side_effect=cliente if isinstance(cliente, Exception) else None,
                                   return_value=None if isinstance(cliente, Exception) else cliente)
        with parche:
            self.root.after(100, _cuando_listo)
            resultado = ui_main.EditorUBIGUIA.ask_geodata_destino(self.root, "Ubicación del POI", lat, lng, destino)
        return resultado, observado

    def test_backend_no_disponible_botones_visibles_y_destino_conservado(self):
        def editar_y_aceptar(win):
            entradas = [w for w in _todos(win) if isinstance(w, tk.ttk.Entry)]
            entradas[0].delete(0, "end")
            entradas[0].insert(0, "-34.91")
            _boton(win, "OK").invoke()

        with self.assertLogs("editor_ubiguia", level="WARNING") as log:
            resultado, obs = self._abrir(ERROR_CONEXION, editar_y_aceptar)
        self.assertTrue(obs["botones_visibles"], obs)
        self.assertTrue(obs["centrada"], obs)
        self.assertIn("UBIGUIA no está disponible. Se conserva el destino previamente asignado.", obs["mensajes"])
        self.assertNotIn("WinError", obs["mensajes"])       # nada técnico para el usuario
        self.assertIn("WinError 10061", "\n".join(log.output))  # sí en el registro técnico
        self.assertEqual(resultado, {"lat": -34.91, "lng": -57.933611, "destino_ref": DESTINO})

    def test_backend_no_disponible_sin_destino_previo_no_inventa_uno(self):
        with self.assertLogs("editor_ubiguia", level="WARNING"):
            resultado, obs = self._abrir(ERROR_CONEXION, lambda w: _boton(w, "OK").invoke(), destino="")
        self.assertTrue(obs["botones_visibles"], obs)
        self.assertEqual(resultado["destino_ref"], "")

    def test_backend_no_disponible_cancelar(self):
        with self.assertLogs("editor_ubiguia", level="WARNING"):
            resultado, obs = self._abrir(ERROR_CONEXION, lambda w: _boton(w, "Cancelar").invoke())
        self.assertIsNone(resultado)
        self.assertTrue(obs["botones_visibles"], obs)

    def test_backend_disponible_preselecciona_y_permite_cambiar(self):
        def elegir_caba(win):
            combo = next(w for w in _todos(win) if isinstance(w, tk.ttk.Combobox))
            self.assertEqual(combo.get(), "La Plata")
            combo.set("CABA")
            combo.event_generate("<<ComboboxSelected>>")
            win.update()
            _boton(win, "OK").invoke()

        resultado, obs = self._abrir(_cliente_ok(), elegir_caba)
        self.assertTrue(obs["botones_visibles"], obs)
        self.assertTrue(obs["centrada"], obs)
        self.assertEqual(resultado["destino_ref"], "destino.argentina.caba")


def _todos(w):
    hijos = list(w.winfo_children())
    for h in list(hijos):
        hijos.extend(_todos(h))
    return hijos


def _labels(w):
    return [x for x in _todos(w) if isinstance(x, tk.ttk.Label)]


def _boton(win, texto):
    return next(w for w in _todos(win) if isinstance(w, tk.ttk.Button) and w.cget("text") == texto)


def _medir(win, padre):
    botones = [w for w in _todos(win) if isinstance(w, tk.ttk.Button)]
    fondo_ventana = win.winfo_rooty() + win.winfo_height()
    visibles = all(b.winfo_ismapped() and b.winfo_rooty() + b.winfo_height() <= fondo_ventana
                   and b.winfo_rootx() + b.winfo_width() <= win.winfo_rootx() + win.winfo_width() for b in botones)
    centro_win = win.winfo_rootx() + win.winfo_width() // 2
    centro_padre = padre.winfo_rootx() + padre.winfo_width() // 2
    return {
        "botones_visibles": visibles and len(botones) == 3,
        "centrada": abs(centro_win - centro_padre) <= 20,
        "mensajes": "\n".join(str(l.cget("text")) for l in _labels(win)) + "\n" + "\n".join(
            str(l.cget("textvariable") and win.getvar(l.cget("textvariable"))) for l in _labels(win)),
    }


if __name__ == "__main__":
    unittest.main()
