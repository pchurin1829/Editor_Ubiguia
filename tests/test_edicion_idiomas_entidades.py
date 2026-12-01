"""Edición de contenidos por idioma y gestión de entidades (VIS-04/05/
06/09/11/12/13). Sin red ni proveedores externos."""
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

import ui_investigacion  # noqa: E402
from motor_investigacion import estados  # noqa: E402
from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import ediciones_manuales as em  # noqa: E402


def _paquete():
    return {
        "schema_version": "1.0", "package": {"source_type": "EDITOR", "actor": "t", "generated_at": None},
        "poi": {"codigo": "poi-t", "tipo": "PARQUE", "nombre": "Parque"},
        "obras": [{"codigo": "obra-lago", "poi_ref": "poi-t", "tipo": "ESPACIO_VERDE", "nombre": "Lago"}],
        "elementos": [], "subelementos": [], "personas": [], "historias": [{"codigo": "hist-1", "titulo": "Fundación", "resumen": "R."}],
        "acontecimientos": [], "simbolos": [{"codigo": "simb-1", "nombre": "Escudo", "descripcion_general": "D."}],
        "relaciones": [], "fuentes": [], "evidencias": [], "afirmaciones": [], "discrepancias": [],
        "contenidos": [{"codigo": "cont-1", "entidad_ref": "obra-lago", "tipo": "PRINCIPAL", "titulo": {"es": "El lago"},
                        "texto": {"es": "Texto ES.", "en": "Text EN."}, "orden": 0, "afirmaciones_ref": []}],
        "imagenes": [], "zonas_imagen": [], "juegos_observacion": [],
        "audios": [
            {"codigo": "audio-1-es", "contenido_ref": "cont-1", "idioma": "es", "tipo_audio": "GENERAL", "orden": 0,
             "archivo": "/uploads/poi-audios/audio-1-es.mp3", "duracion_seg": 10, "mime": "audio/mpeg", "origen": "HUMANO"},
            {"codigo": "audio-1-en", "contenido_ref": "cont-1", "idioma": "en", "tipo_audio": "GENERAL", "orden": 0,
             "archivo": "/uploads/poi-audios/audio-1-en.mp3", "duracion_seg": 10, "mime": "audio/mpeg", "origen": "HUMANO"},
        ],
    }


class _ConPOI(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.poi = Path(self._tmp.name) / "01-POI"
        self.poi.mkdir()
        adaptador_poi.escribir_poi_package(self.poi, _paquete())

    def tearDown(self):
        self._tmp.cleanup()

    def _contenido(self):
        return adaptador_poi.leer_poi_package(self.poi)["contenidos"][0]


class PruebasIdiomas(_ConPOI):
    def test_editar_ingles_no_toca_espanol_y_marca_solo_el_audio_en(self):
        r = em.aplicar_edicion_contenido(self.poi, "cont-1", texto="New EN text.", idioma="en")
        c = self._contenido()
        self.assertEqual(c["texto"], {"es": "Texto ES.", "en": "New EN text."})
        self.assertEqual(r["audios_afectados"], ["audio-1-en"])
        self.assertEqual(em.audios_posiblemente_desactualizados(self.poi), ["audio-1-en"])

    def test_agregar_portugues_sin_traducir_nada_mas(self):
        em.aplicar_edicion_contenido(self.poi, "cont-1", titulo="O lago", texto="Texto PT.", idioma="pt")
        c = self._contenido()
        self.assertEqual(c["texto"]["pt"], "Texto PT.")
        self.assertEqual(c["titulo"], {"es": "El lago", "pt": "O lago"})
        self.assertEqual(c["texto"]["en"], "Text EN.")

    def test_vaciar_ingles_elimina_esa_traduccion_y_espanol_sigue_obligatorio(self):
        em.aplicar_edicion_contenido(self.poi, "cont-1", texto="", idioma="en")
        self.assertEqual(self._contenido()["texto"], {"es": "Texto ES."})
        with self.assertRaises(em.ErrorEdicionManual):
            em.aplicar_edicion_contenido(self.poi, "cont-1", texto="  ", idioma="es")

    def test_idioma_invalido(self):
        with self.assertRaises(em.ErrorEdicionManual):
            em.aplicar_edicion_contenido(self.poi, "cont-1", texto="x", idioma="fr")

    def test_listado_expone_textos_y_pendientes_por_idioma(self):
        em.aplicar_edicion_contenido(self.poi, "cont-1", texto="Otro ES.", idioma="es")
        c = em.listar_contenidos_editables(self.poi)[0]
        self.assertEqual(c["textos"]["en"], "Text EN.")
        self.assertEqual(c["audios_pendientes_por_idioma"], {"es": ["audio-1-es"], "en": [], "pt": []})


class PruebasEntidades(_ConPOI):
    def test_editar_simbolo_e_historia(self):
        em.aplicar_edicion_entidad(self.poi, "simbolos", "simb-1", descripcion_general="Nueva descripción.")
        em.aplicar_edicion_entidad(self.poi, "historias", "hist-1", titulo="Fundación de la ciudad")
        p = adaptador_poi.leer_poi_package(self.poi)
        self.assertEqual(p["simbolos"][0]["descripcion_general"], "Nueva descripción.")
        self.assertEqual(p["historias"][0]["titulo"], "Fundación de la ciudad")
        with self.assertRaises(em.ErrorEdicionManual):
            em.aplicar_edicion_entidad(self.poi, "historias", "hist-1", titulo=" ")

    def test_crear_obra_y_elemento_con_catalogo_y_referencia_existente(self):
        codigo_obra = em.crear_entidad(self.poi, "obras", nombre="Fuente Ñandú", tipo="MONUMENTO", ref="poi-t")
        self.assertEqual(codigo_obra, "obra-fuente-nandu")
        codigo_el = em.crear_entidad(self.poi, "elementos", nombre="Placa", tipo="PLACA", ref=codigo_obra, observable=True)
        p = adaptador_poi.leer_poi_package(self.poi)
        self.assertIn({"codigo": "obra-fuente-nandu", "poi_ref": "poi-t", "tipo": "MONUMENTO", "nombre": "Fuente Ñandú"},
                      p["obras"])
        elemento = next(e for e in p["elementos"] if e["codigo"] == codigo_el)
        self.assertEqual((elemento["obra_ref"], elemento["observable"]), (codigo_obra, True))
        # Código único: un segundo con el mismo nombre no pisa al primero.
        self.assertEqual(em.crear_entidad(self.poi, "obras", nombre="Fuente Ñandú", tipo="MONUMENTO", ref="poi-t"),
                         "obra-fuente-nandu-2")

    def test_crear_rechaza_tipo_fuera_de_catalogo_ref_inexistente_y_colecciones_no_admitidas(self):
        with self.assertRaises(em.ErrorEdicionManual):
            em.crear_entidad(self.poi, "obras", nombre="X", tipo="INVENTADO", ref="poi-t")
        with self.assertRaises(em.ErrorEdicionManual):
            em.crear_entidad(self.poi, "elementos", nombre="X", tipo="PLACA", ref="obra-no-existe")
        with self.assertRaises(em.ErrorEdicionManual):
            em.crear_entidad(self.poi, "subelementos", nombre="X")
        with self.assertRaises(em.ErrorEdicionManual):
            em.crear_entidad(self.poi, "personas", nombre="  ")

    def test_eliminar_solo_sin_referencias_y_sin_cascada(self):
        with self.assertRaises(em.ErrorEdicionManual) as ctx:
            em.eliminar_entidad(self.poi, "obras", "obra-lago")  # la referencia cont-1
        self.assertIn("cont-1", str(ctx.exception))
        self.assertEqual(len(adaptador_poi.leer_poi_package(self.poi)["obras"]), 1)
        em.eliminar_entidad(self.poi, "simbolos", "simb-1")
        p = adaptador_poi.leer_poi_package(self.poi)
        self.assertEqual(p["simbolos"], [])
        self.assertEqual(p["contenidos"], _paquete()["contenidos"])

    def test_referencias_incluye_imagenes_del_manifiesto(self):
        from motor_investigacion.poi_package import imagenes as imagenes_package
        imagenes_package.escribir_entradas(self.poi, [{"codigo": "img-x", "entidad_ref": "simb-1", "url": ""}])
        self.assertTrue(any("img-x" in r for r in em.referencias_a(self.poi, "simb-1")))


class EditorFalso(ttk.Frame):
    def __init__(self, master, poi_dir):
        super().__init__(master)
        self._poi_dir = poi_dir
        self.status_var = tk.StringVar()

    def build_ui(self):
        pass

    def selected_names(self):
        return [self._poi_dir.name]

    def current_city_path(self):
        return self._poi_dir.parent

    def selected_path(self):
        return self._poi_dir

    def update_status(self):
        pass


ui_investigacion.apply_investigacion_ui(EditorFalso)


class PruebasVentanaRevision(_ConPOI):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        super().setUp()
        carpeta = adaptador_poi.ruta_research(self.poi)
        carpeta.mkdir(parents=True, exist_ok=True)
        estados.crear_estado_inicial(carpeta, "POI", "poi-t", "editor", "manual")
        self.editor = EditorFalso(self.root, self.poi)
        self.editor.btn_investigar_poi = self.editor.btn_pipeline_turistico = ttk.Button(self.editor)
        self.editor.btn_revisar_investigacion = self.editor.btn_aprobar_investigacion = ttk.Button(self.editor)
        self.editor.revisar_investigacion_seleccionada()
        self.ventana = self.editor.ventana_revision
        self.addCleanup(lambda: self.ventana.winfo_exists() and self.ventana.destroy())

    def test_una_sola_ventana_por_poi(self):
        self.editor.revisar_investigacion_seleccionada()
        self.assertIs(self.editor.ventana_revision, self.ventana)

    def test_lista_descriptiva_y_cambio_de_idioma(self):
        self.assertTrue(self.ventana.lista_editar_contenido.get(0).startswith("El lago (Principal) — Lago"))
        self.ventana.cambiar_idioma_editar_contenido("en")
        self.assertEqual(self.ventana.texto_editar_contenido.get("1.0", "end-1c"), "Text EN.")
        self.ventana.cambiar_idioma_editar_contenido("pt")
        self.assertEqual(self.ventana.texto_editar_contenido.get("1.0", "end-1c"), "")

    def test_cambiar_idioma_con_cambios_pregunta_y_cancelar_conserva(self):
        self.ventana.texto_editar_contenido.insert("end", " editado")
        with mock.patch("ui_investigacion.messagebox.askyesnocancel", return_value=None) as pregunta:
            self.ventana.cambiar_idioma_editar_contenido("en")
        pregunta.assert_called_once()
        self.assertEqual(self.ventana.idioma_editar_contenido_var.get(), "es")
        self.assertIn("editado", self.ventana.texto_editar_contenido.get("1.0", "end-1c"))

    def test_descartar_restaura(self):
        self.ventana.texto_editar_contenido.insert("end", " editado")
        self.assertTrue(self.ventana.hay_cambios_editar_contenido())
        self.ventana.descartar_editar_contenido()
        self.assertFalse(self.ventana.hay_cambios_editar_contenido())
        self.assertEqual(self.ventana.texto_editar_contenido.get("1.0", "end-1c"), "Texto ES.")

    def test_guardar_en_ingles_mensaje_simple_y_boton_revisado(self):
        self.assertEqual(str(self.ventana.btn_marcar_audio_revisado["state"]), "disabled")
        self.ventana.cambiar_idioma_editar_contenido("en")
        self.ventana.texto_editar_contenido.delete("1.0", "end")
        self.ventana.texto_editar_contenido.insert("1.0", "Edited EN.")
        with mock.patch("ui_investigacion.messagebox.showwarning") as aviso:
            self.ventana.btn_guardar_contenido.invoke()
        texto = aviso.call_args.args[1]
        self.assertTrue(texto.startswith("Cambios guardados."))
        self.assertIn("Inglés", texto)
        self.assertEqual(self._contenido()["texto"]["es"], "Texto ES.")
        self.assertEqual(str(self.ventana.btn_marcar_audio_revisado["state"]), "normal")

    def test_cerrar_con_cambios_pide_confirmacion(self):
        self.ventana.texto_editar_contenido.insert("end", " editado")
        with mock.patch("ui_investigacion.messagebox.askyesno", return_value=False) as pregunta:
            self.ventana.cerrar_con_confirmacion()
        pregunta.assert_called_once()
        self.assertTrue(self.ventana.winfo_exists())

    def test_entidades_nuevas_colecciones_y_eliminar_con_referencias(self):
        self.assertEqual(self.ventana.coleccion_editar_entidad_var.get(), "obras")
        self.ventana.cambiar_coleccion_editar_entidad("simbolos")
        self.assertIn("descripcion_general", self.ventana.campos_editar_entidad())
        self.ventana.cambiar_coleccion_editar_entidad("obras")
        with mock.patch("ui_investigacion.messagebox.showerror") as error, \
             mock.patch("ui_investigacion.messagebox.askyesno") as pregunta:
            self.ventana.eliminar_editar_entidad()
        pregunta.assert_not_called()
        self.assertIn("cont-1", error.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
