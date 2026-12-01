"""Cambio de idioma/contenido con modificaciones pendientes en "Editar
contenido" (incidencia del segundo ciclo visual, 2026-12-01).

Defecto reproducido: el radiobutton actualiza `idioma_var` ANTES de
ejecutar su comando; al responder "Sí" se guardaba el formulario del
idioma anterior en el idioma solicitado (escritura cruzada EN -> PT).

Todas las verificaciones se hacen sobre el JSON persistido. Sin red.
"""
import copy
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


def _audio(codigo, idioma):
    return {"codigo": codigo, "contenido_ref": "cont-1", "idioma": idioma, "tipo_audio": "GENERAL", "orden": 0,
            "archivo": f"/uploads/poi-audios/{codigo}.mp3", "duracion_seg": 10, "mime": "audio/mpeg",
            "origen": "HUMANO"}


def _paquete():
    return {
        "schema_version": "1.0", "package": {"source_type": "EDITOR", "actor": "t", "generated_at": None},
        "poi": {"codigo": "poi-t", "tipo": "PARQUE", "nombre": "Parque"},
        "obras": [], "elementos": [], "subelementos": [], "personas": [], "historias": [], "acontecimientos": [],
        "simbolos": [], "relaciones": [], "fuentes": [], "evidencias": [], "afirmaciones": [], "discrepancias": [],
        "contenidos": [
            {"codigo": "cont-1", "entidad_ref": "poi-t", "tipo": "PRINCIPAL",
             "titulo": {"es": "Título ES", "en": "Title EN"},
             "texto": {"es": "Texto ES.", "en": "Text EN.", "pt": "Texto PT."}, "orden": 0, "afirmaciones_ref": []},
            {"codigo": "cont-2", "entidad_ref": "poi-t", "tipo": "SABER_MAS", "titulo": {"es": "Otro"},
             "texto": {"es": "Otro texto."}, "orden": 1, "afirmaciones_ref": []},
        ],
        "imagenes": [], "zonas_imagen": [], "juegos_observacion": [],
        "audios": [_audio("audio-1-es", "es"), _audio("audio-1-en", "en"), _audio("audio-1-pt", "pt")],
    }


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

PREGUNTA = "ui_investigacion.messagebox.askyesnocancel"


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.poi = Path(self._tmp.name) / "01-POI"
        self.poi.mkdir()
        adaptador_poi.escribir_poi_package(self.poi, _paquete())
        carpeta = adaptador_poi.ruta_research(self.poi)
        estados.crear_estado_inicial(carpeta, "POI", "poi-t", "editor", "manual")
        self.editor = EditorFalso(self.root, self.poi)
        self.editor.btn_investigar_poi = self.editor.btn_pipeline_turistico = ttk.Button(self.editor)
        self.editor.btn_revisar_investigacion = self.editor.btn_aprobar_investigacion = ttk.Button(self.editor)
        self.v = self._abrir()
        self._silenciar = mock.patch.multiple("ui_investigacion.messagebox", showinfo=mock.DEFAULT,
                                              showwarning=mock.DEFAULT, askyesno=mock.DEFAULT)
        self._silenciar.start()
        self.addCleanup(self._silenciar.stop)

    def _abrir(self):
        self.editor.revisar_investigacion_seleccionada()
        v = self.editor.ventana_revision
        self.addCleanup(lambda: v.winfo_exists() and v.destroy())
        return v

    # --- helpers -------------------------------------------------------
    def _contenido(self, codigo="cont-1"):
        return next(c for c in adaptador_poi.leer_poi_package(self.poi)["contenidos"] if c["codigo"] == codigo)

    def _form(self):
        return (self.v.titulo_editar_contenido_var.get(), self.v.texto_editar_contenido.get("1.0", "end-1c"))

    def _escribir(self, titulo=None, texto=None):
        if titulo is not None:
            self.v.titulo_editar_contenido_var.set(titulo)
        if texto is not None:
            self.v.texto_editar_contenido.delete("1.0", "end")
            self.v.texto_editar_contenido.insert("1.0", texto)

    def _ir_a(self, idioma, respuesta="sin pregunta"):
        """Simula el clic real en el radiobutton: la variable cambia
        primero y después se ejecuta el comando."""
        if respuesta == "sin pregunta":
            with mock.patch(PREGUNTA) as pregunta:
                self.v.cambiar_idioma_editar_contenido(idioma)
            pregunta.assert_not_called()
        else:
            with mock.patch(PREGUNTA, return_value=respuesta) as pregunta:
                self.v.cambiar_idioma_editar_contenido(idioma)
            pregunta.assert_called_once()


class PruebasInglesAPortugues(_Base):
    def setUp(self):
        super().setUp()
        self._ir_a("en")
        self.antes = copy.deepcopy(self._contenido())
        self._escribir("Title EN editado", "Text EN. TEST SIN GUARDAR")

    def test_si_guarda_solo_en_ingles_y_carga_portugues(self):
        self._ir_a("pt", True)
        c = self._contenido()
        self.assertEqual(c["texto"], {"es": "Texto ES.", "en": "Text EN. TEST SIN GUARDAR", "pt": "Texto PT."})
        self.assertEqual(c["titulo"], {"es": "Título ES", "en": "Title EN editado"})
        self.assertEqual(self.v.idioma_editar_contenido_var.get(), "pt")
        self.assertEqual(self._form(), ("", "Texto PT."))  # nunca se copia el inglés

    def test_no_descarta_y_carga_portugues_sin_escribir(self):
        self._ir_a("pt", False)
        self.assertEqual(self._contenido(), self.antes)
        self.assertEqual(self.v.idioma_editar_contenido_var.get(), "pt")
        self.assertEqual(self._form(), ("", "Texto PT."))

    def test_cancelar_conserva_ingles_y_cambios_pendientes(self):
        self._ir_a("pt", None)
        self.assertEqual(self._contenido(), self.antes)
        self.assertEqual(self.v.idioma_editar_contenido_var.get(), "en")
        self.assertEqual(self._form(), ("Title EN editado", "Text EN. TEST SIN GUARDAR"))
        self.assertTrue(self.v.hay_cambios_editar_contenido())


class PruebasPortuguesAEspanol(_Base):
    def setUp(self):
        super().setUp()
        self._ir_a("pt")
        self.antes = copy.deepcopy(self._contenido())
        self._escribir("Título PT", "Texto PT editado.")

    def test_si_guarda_solo_en_portugues(self):
        self._ir_a("es", True)
        c = self._contenido()
        self.assertEqual(c["texto"], {"es": "Texto ES.", "en": "Text EN.", "pt": "Texto PT editado."})
        self.assertEqual(c["titulo"], {"es": "Título ES", "en": "Title EN", "pt": "Título PT"})
        self.assertEqual(self._form(), ("Título ES", "Texto ES."))

    def test_no_descarta(self):
        self._ir_a("es", False)
        self.assertEqual(self._contenido(), self.antes)
        self.assertEqual(self._form(), ("Título ES", "Texto ES."))

    def test_cancelar_permanece_en_portugues(self):
        self._ir_a("es", None)
        self.assertEqual(self._contenido(), self.antes)
        self.assertEqual(self.v.idioma_editar_contenido_var.get(), "pt")
        self.assertEqual(self._form(), ("Título PT", "Texto PT editado."))


class PruebasGenerales(_Base):
    def test_cambio_sin_modificaciones_no_pregunta_ni_escribe(self):
        antes = self._contenido()
        self._ir_a("en")
        self.assertEqual(self._form(), ("Title EN", "Text EN."))
        self._ir_a("pt")
        self.assertEqual(self._form(), ("", "Texto PT."))
        self.assertEqual(self._contenido(), antes)

    def test_fallo_de_guardado_permanece_en_el_idioma_original(self):
        self._ir_a("en")
        antes = self._contenido()
        self._escribir(texto="Cambio que no se podrá guardar")
        with mock.patch.object(em, "aplicar_edicion_contenido", side_effect=em.ErrorEdicionManual("falla simulada")), \
             mock.patch("ui_investigacion.messagebox.showerror") as error:
            self._ir_a("pt", True)
        error.assert_called_once()
        self.assertEqual(self.v.idioma_editar_contenido_var.get(), "en")
        self.assertEqual(self._form()[1], "Cambio que no se podrá guardar")
        self.assertEqual(self._contenido(), antes)

    def test_persistencia_independiente_por_idioma_y_reapertura(self):
        for idioma, titulo, texto in (("es", "T-ES", "X-ES"), ("en", "T-EN", "X-EN"), ("pt", "T-PT", "X-PT")):
            self._ir_a(idioma, True) if self.v.hay_cambios_editar_contenido() else self._ir_a(idioma)
            self._escribir(titulo, texto)
            self.v.btn_guardar_contenido.invoke()
        c = self._contenido()
        self.assertEqual(c["titulo"], {"es": "T-ES", "en": "T-EN", "pt": "T-PT"})
        self.assertEqual(c["texto"], {"es": "X-ES", "en": "X-EN", "pt": "X-PT"})
        self.assertEqual(self._contenido("cont-2"), _paquete()["contenidos"][1])
        # Cierre y reapertura: cada idioma se recupera del JSON.
        self.v.destroy()
        self.v = self._abrir()
        for idioma, esperado in (("es", ("T-ES", "X-ES")), ("en", ("T-EN", "X-EN")), ("pt", ("T-PT", "X-PT"))):
            self._ir_a(idioma) if idioma != "es" else None
            self.assertEqual(self._form(), esperado)

    def _clic_en_lista(self, indice, respuesta):
        self.v.lista_editar_contenido.selection_clear(0, tk.END)
        self.v.lista_editar_contenido.selection_set(indice)
        with mock.patch(PREGUNTA, return_value=respuesta):
            self.v.al_seleccionar_contenido()

    def test_cambio_de_contenido_con_pendientes_guarda_en_el_contenido_e_idioma_de_origen(self):
        self._ir_a("en")
        self._escribir(texto="Text EN cambiado")
        self._clic_en_lista(1, True)
        self.assertEqual(self._contenido()["texto"]["en"], "Text EN cambiado")
        self.assertEqual(self._contenido("cont-2"), _paquete()["contenidos"][1])
        self.assertEqual(self._form(), ("", ""))  # cont-2 no tiene inglés: campos vacíos, sin copiar

    def test_cambio_de_contenido_no_descarta(self):
        self._ir_a("en")
        antes = self._contenido()
        self._escribir(texto="Text EN cambiado")
        self._clic_en_lista(1, False)
        self.assertEqual(self._contenido(), antes)
        self.assertEqual(self.v.lista_editar_contenido.curselection(), (1,))

    def test_cambio_de_contenido_cancelar_conserva_las_modificaciones(self):
        self._ir_a("en")
        antes = self._contenido()
        self._escribir(texto="Text EN cambiado")
        self._clic_en_lista(1, None)
        self.assertEqual(self._form()[1], "Text EN cambiado")
        self.assertEqual(self.v.lista_editar_contenido.curselection(), (0,))
        self.assertTrue(self.v.hay_cambios_editar_contenido())
        self.assertEqual(self._contenido(), antes)

    def test_entidades_cancelar_conserva_las_modificaciones(self):
        paquete = adaptador_poi.leer_poi_package(self.poi)
        paquete["simbolos"] = [{"codigo": "s1", "nombre": "Escudo", "descripcion_general": ""},
                               {"codigo": "s2", "nombre": "Bandera", "descripcion_general": ""}]
        adaptador_poi.escribir_poi_package(self.poi, paquete)
        self.v.destroy()
        self.v = self._abrir()
        self.v.cambiar_coleccion_editar_entidad("simbolos")
        self.v.nombre_editar_entidad_var.set("Escudo editado")
        self.v.lista_editar_entidad.selection_clear(0, tk.END)
        self.v.lista_editar_entidad.selection_set(1)
        with mock.patch(PREGUNTA, return_value=None):
            self.v.al_seleccionar_entidad()
        self.assertEqual(self.v.nombre_editar_entidad_var.get(), "Escudo editado")
        self.assertTrue(self.v.hay_cambios_editar_entidad())
        self.v.lista_editar_entidad.selection_clear(0, tk.END)
        self.v.lista_editar_entidad.selection_set(1)
        with mock.patch(PREGUNTA, return_value=True):
            self.v.al_seleccionar_entidad()
        nombres = [s["nombre"] for s in adaptador_poi.leer_poi_package(self.poi)["simbolos"]]
        self.assertEqual(nombres, ["Escudo editado", "Bandera"])
        self.assertEqual(self.v.nombre_editar_entidad_var.get(), "Bandera")

    def test_guardar_y_cambiar_idioma_no_mueven_la_ventana(self):
        self.v.update()
        antes = (self.v.winfo_x(), self.v.winfo_y(), self.v.winfo_width(), self.v.winfo_height())
        self._ir_a("en")
        self._escribir(texto="Otro EN")
        self._ir_a("pt", True)
        self.v.update()
        self.assertEqual((self.v.winfo_x(), self.v.winfo_y(), self.v.winfo_width(), self.v.winfo_height()), antes)

    def test_revision_de_audio_solo_en_el_idioma_editado(self):
        self._ir_a("en")
        self._escribir(texto="Text EN nuevo")
        self._ir_a("pt", True)
        self.assertEqual(em.audios_posiblemente_desactualizados(self.poi), ["audio-1-en"])
        # En portugués no hay pendientes: el botón queda deshabilitado.
        self.assertEqual(str(self.v.btn_marcar_audio_revisado["state"]), "disabled")
        self._ir_a("en")
        self.assertEqual(str(self.v.btn_marcar_audio_revisado["state"]), "normal")
        self.v.btn_marcar_audio_revisado.invoke()
        self.assertEqual(em.audios_posiblemente_desactualizados(self.poi), [])


if __name__ == "__main__":
    unittest.main()
