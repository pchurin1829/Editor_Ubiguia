"""Mecanismo común de ventanas (VIS-01/03/09/10), panel de estado POI
v1.0 (VIS-02) y gestor de imágenes (VIS-14/15). Sin red."""
import json
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ / "src") not in sys.path:
    sys.path.insert(0, str(RAIZ / "src"))

import estado_poi  # noqa: E402
import etiquetas_poi  # noqa: E402
import ui_imagenes  # noqa: E402
import ventanas  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import imagenes as imagenes_package  # noqa: E402

AREA = (0, 0, 1680, 1010)


class PruebasGeometria(unittest.TestCase):
    def test_centra_sobre_el_padre(self):
        w, h, x, y = ventanas.calcular_geometria(AREA, (200, 100, 1000, 800), 600, 400)
        self.assertEqual((w, h), (600, 400))
        self.assertEqual(x + (600 + ventanas.DECORACION_ANCHO) // 2, 200 + 500)
        self.assertEqual(y + (400 + ventanas.DECORACION_ALTO) // 2, 100 + 400)

    def test_nunca_queda_por_encima_del_area_ni_la_barra_de_titulo_fuera(self):
        # Padre pegado arriba y ventana alta: antes quedaba con el título fuera de pantalla.
        w, h, x, y = ventanas.calcular_geometria(AREA, (100, 0, 600, 300), 700, 900)
        self.assertGreaterEqual(y, AREA[1] + ventanas.MARGEN)
        self.assertLessEqual(y + h + ventanas.DECORACION_ALTO, AREA[3] - ventanas.MARGEN)

    def test_recorta_al_area_disponible(self):
        w, h, x, y = ventanas.calcular_geometria((0, 0, 800, 600), None, 2000, 2000)
        self.assertLessEqual(w + ventanas.DECORACION_ANCHO, 800 - 2 * ventanas.MARGEN)
        self.assertLessEqual(h + ventanas.DECORACION_ALTO, 600 - 2 * ventanas.MARGEN)
        self.assertGreaterEqual(x, ventanas.MARGEN)

    def test_segundo_monitor_con_coordenadas_negativas(self):
        area = (-1920, 0, 0, 1040)
        w, h, x, y = ventanas.calcular_geometria(area, (-1800, 50, 400, 300), 800, 600)
        self.assertGreaterEqual(x, -1920 + ventanas.MARGEN)
        self.assertLessEqual(x + w + ventanas.DECORACION_ANCHO, 0 - ventanas.MARGEN)

    def test_padre_parcialmente_fuera_de_pantalla(self):
        w, h, x, y = ventanas.calcular_geometria(AREA, (1500, 900, 800, 600), 600, 400)
        self.assertLessEqual(x + w + ventanas.DECORACION_ANCHO, AREA[2] - ventanas.MARGEN)
        self.assertLessEqual(y + h + ventanas.DECORACION_ALTO, AREA[3] - ventanas.MARGEN)


class _ConTk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()


class PruebasWidgets(_ConTk):
    def test_fila_adaptable_respeta_saltos_y_reacomoda_sin_ocultar(self):
        fila = ventanas.FilaAdaptable(self.root)
        grupos = [ttk.Frame(fila, width=w, height=30) for w in (400, 500, 300, 200)]
        for i, g in enumerate(grupos):
            fila.agregar(g, nueva_fila=(i == 2))
        self.assertEqual([len(f) for f in fila._distribuir(1200)], [2, 2])   # POI+Contenido / Exportar+Mant.
        self.assertEqual([len(f) for f in fila._distribuir(800)], [1, 1, 2])  # Contenido baja de fila
        self.assertEqual(sum(len(f) for f in fila._distribuir(300)), 4)       # nunca se pierde un grupo

    def test_abrir_unica_reutiliza_la_ventana_existente(self):
        registro, creadas = {}, []

        def crear():
            w = tk.Toplevel(self.root)
            creadas.append(w)
            return w

        a = ventanas.abrir_unica(registro, ("audios", "POI"), crear)
        b = ventanas.abrir_unica(registro, ("audios", "POI"), crear)
        self.assertIs(a, b)
        self.assertEqual(len(creadas), 1)
        a.destroy()
        self.root.update()
        c = ventanas.abrir_unica(registro, ("audios", "POI"), crear)
        self.assertIsNot(c, a)
        c.destroy()

    def test_preparar_ventana_la_deja_dentro_del_area_visible(self):
        win = tk.Toplevel(self.root)
        ttk.Label(win, text="x").pack()
        ventanas.preparar_ventana(win, None, 5000, 5000)
        self.root.update()
        area = ventanas.area_trabajo(win)
        self.assertGreaterEqual(win.winfo_y(), area[1])
        self.assertLessEqual(win.winfo_rootx() + win.winfo_width(), area[2])
        win.destroy()

    def test_huella_detecta_cambios(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "a.json"
            self.assertIsNone(ventanas.huella_archivo(ruta))
            ruta.write_text("1")
            h1 = ventanas.huella_archivo(ruta)
            ruta.write_text("12")
            self.assertNotEqual(h1, ventanas.huella_archivo(ruta))


def _paquete():
    return {
        "schema_version": "1.0", "package": {"source_type": "EDITOR", "actor": "t", "generated_at": None},
        "poi": {"codigo": "poi-t", "tipo": "PARQUE", "nombre": "Parque de prueba"},
        "obras": [{"codigo": "obra-1", "nombre": "Lago"}], "elementos": [], "subelementos": [], "personas": [],
        "historias": [], "acontecimientos": [], "simbolos": [],
        "relaciones": [{"codigo": "rel-1", "tipo": "REPRESENTA", "origen_ref": "obra-1", "destino_ref": "poi-t"}],
        "fuentes": [], "evidencias": [], "afirmaciones": [], "discrepancias": [],
        "contenidos": [{"codigo": "cont-1", "entidad_ref": "poi-t", "tipo": "PRINCIPAL", "titulo": None,
                        "texto": {"es": "Texto del parque."}, "orden": 0, "afirmaciones_ref": []}],
        "imagenes": [], "zonas_imagen": [], "juegos_observacion": [],
    }


class PruebasEstadoYEtiquetas(unittest.TestCase):
    def test_etiquetas_descriptivas_con_tipo(self):
        etiquetas = [e["etiqueta"] for e in etiquetas_poi.entidades(_paquete())]
        self.assertEqual(etiquetas[0], "POI: Parque de prueba")
        self.assertIn("Obra: Lago", etiquetas)
        self.assertTrue(etiquetas[-1].startswith("Relación:"))  # relaciones al final
        self.assertEqual(etiquetas_poi.etiqueta_contenido(_paquete()["contenidos"][0], {"poi-t": "Parque de prueba"}),
                         "Texto del parque. (Principal) — Parque de prueba")

    def test_estado_distingue_asociaciones_archivos_y_legado(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = Path(tmp) / "01-POI"
            (poi / "imagenes").mkdir(parents=True)
            (poi / "imagenes" / "suelta.jpg").write_bytes(b"x")  # archivo sin asociar
            (poi / "poi.json").write_text(json.dumps({"lat": -34.9, "lng": -57.9, "destino_ref": "destino.x"}),
                                          encoding="utf-8")
            adaptador_poi.escribir_poi_package(poi, _paquete())
            texto = estado_poi.resumen_estado(poi)
        self.assertIn("✓ Ubicación: -34.900000, -57.900000", texto)
        self.assertIn("✓ Destino: destino.x", texto)
        self.assertIn("Contenidos: 1 (1 principal, 0 saber más)", texto)
        self.assertIn("✗ Imágenes asociadas: 0", texto)
        self.assertIn("Archivos en la carpeta (no implica asociación)", texto)
        self.assertIn("Imágenes: 1", texto)
        self.assertIn("Flujo legado", texto)

    def test_estado_sin_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi = Path(tmp) / "01-POI"
            poi.mkdir()
            self.assertIn("POI_PACKAGE: todavía no generado", estado_poi.resumen_estado(poi))


class PruebasImagenes(_ConTk):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.poi = Path(self._tmp.name) / "POI"
        (self.poi / "imagenes").mkdir(parents=True)
        (self.poi / "imagenes" / "a.jpg").write_bytes(b"jpg")
        adaptador_poi.escribir_poi_package(self.poi, _paquete())
        imagenes_package.escribir_entradas(self.poi, [{
            "codigo": "img-1", "entidad_ref": "obra-1", "archivo_local": "imagenes/a.jpg", "url": "",
            "descripcion": "Lago", "alt": "Lago", "autor": "A", "derechos": "CC0", "fuente_ref": "", "orden": 1,
        }])

    def tearDown(self):
        self._tmp.cleanup()

    def _abrir(self):
        win = ui_imagenes.abrir_gestor_imagenes(self.root, self.poi)
        self.addCleanup(lambda: win.winfo_exists() and win.destroy())
        return win

    def test_eliminar_pide_confirmacion_identificando_la_imagen_y_conserva_el_archivo(self):
        win = self._abrir()
        with mock.patch("tkinter.messagebox.askyesno", return_value=False) as pregunta:
            win.imagenes_eliminar()
        self.assertIn("Lago", pregunta.call_args.args[1])
        self.assertIs(pregunta.call_args.kwargs["parent"], win)  # el diálogo no queda detrás
        self.assertEqual(len(imagenes_package.leer_entradas_crudas(self.poi)), 1)
        with mock.patch("tkinter.messagebox.askyesno", return_value=True):
            win.imagenes_eliminar()
        self.assertEqual(imagenes_package.leer_entradas_crudas(self.poi), [])
        self.assertTrue((self.poi / "imagenes" / "a.jpg").is_file())
        self.assertEqual(adaptador_poi.leer_poi_package(self.poi)["imagenes"], [])  # sincronizado

    def test_no_elimina_si_hay_zonas_o_juegos_dependientes(self):
        paquete = _paquete()
        paquete["zonas_imagen"] = [{"codigo": "zona-1", "imagen_ref": "img-1", "entidad_ref": "obra-1"}]
        paquete["juegos_observacion"] = [{"codigo": "juego-1", "zonas_imagen_ref": ["zona-1"]}]
        adaptador_poi.escribir_poi_package(self.poi, paquete)
        win = self._abrir()
        with mock.patch("tkinter.messagebox.showerror") as error, mock.patch("tkinter.messagebox.askyesno") as pregunta:
            win.imagenes_eliminar()
        pregunta.assert_not_called()
        self.assertIn("juego-1", error.call_args.args[1])
        self.assertEqual(len(imagenes_package.leer_entradas_crudas(self.poi)), 1)

    def test_guardar_sincroniza_y_entidad_se_muestra_por_nombre(self):
        win = self._abrir()
        self.assertEqual(win.imagenes_vars["entidad"].get(), "Obra: Lago")
        win.imagenes_vars["url"].set("https://ejemplo.org/lago.jpg")
        with mock.patch("tkinter.messagebox.showinfo"):
            self.assertTrue(win.imagenes_guardar())
        paquete = adaptador_poi.leer_poi_package(self.poi)
        self.assertEqual(paquete["imagenes"][0]["asset"]["url"], "https://ejemplo.org/lago.jpg")
        self.assertEqual(paquete["imagenes"][0]["entidad_ref"], "obra-1")

    def test_fuente_ref_fuera_de_la_lista_se_conserva_al_guardar(self):
        entradas = imagenes_package.leer_entradas_crudas(self.poi)
        entradas[0]["fuente_ref"] = "fuente-existente-en-ubiguia"
        imagenes_package.escribir_entradas(self.poi, entradas)
        win = self._abrir()
        win.imagenes_vars["autor"].set("Otro autor")
        with mock.patch("tkinter.messagebox.showinfo"):
            self.assertTrue(win.imagenes_guardar())
        self.assertEqual(imagenes_package.leer_entradas_crudas(self.poi)[0]["fuente_ref"], "fuente-existente-en-ubiguia")

    def test_guardar_no_cambia_posicion_ni_tamano_de_la_ventana(self):
        win = self._abrir()
        win.update()
        antes = (win.winfo_x(), win.winfo_y(), win.winfo_width(), win.winfo_height())
        win.imagenes_vars["autor"].set("Otro autor")
        with mock.patch("tkinter.messagebox.showinfo"):
            self.assertTrue(win.imagenes_guardar())
        win.update()
        self.assertEqual((win.winfo_x(), win.winfo_y(), win.winfo_width(), win.winfo_height()), antes)

    def test_url_no_http_se_rechaza(self):
        win = self._abrir()
        win.imagenes_vars["url"].set("C:/fotos/lago.jpg")
        with mock.patch("tkinter.messagebox.showwarning") as aviso:
            self.assertFalse(win.imagenes_guardar())
        aviso.assert_called_once()

    def test_cambios_sin_guardar_detectados(self):
        win = self._abrir()
        self.assertFalse(win.imagenes_hay_cambios())
        win.imagenes_vars["autor"].set("Otro")
        self.assertTrue(win.imagenes_hay_cambios())


if __name__ == "__main__":
    unittest.main()
