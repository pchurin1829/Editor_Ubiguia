"""Gestión de audios POI v1.0 (Tarea 4): reglas, incorporación de MP3,
duración real, sincronización con el poi_package y pantalla Tk.

Sin red ni servicios externos. La duración real se prueba con un MP3
generado localmente por ffmpeg (se omite si ffmpeg no está instalado).
"""
import json
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ / "src") not in sys.path:
    sys.path.insert(0, str(RAIZ / "src"))

from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import ediciones_manuales, gestion_audios as ga, multimedia  # noqa: E402
from motor_investigacion.poi_package.validador import validar_poi_package  # noqa: E402

CONTENIDOS = {"cont-principal", "cont-saber-mas"}


def _paquete():
    return {
        "schema_version": "1.0",
        "package": {"source_type": "EDITOR", "actor": "test", "generated_at": None},
        "poi": {"codigo": "poi-test", "tipo": "PARQUE", "nombre": "POI de prueba"},
        "obras": [], "elementos": [], "subelementos": [], "personas": [], "historias": [],
        "acontecimientos": [], "simbolos": [], "relaciones": [], "fuentes": [], "evidencias": [],
        "afirmaciones": [], "discrepancias": [],
        "contenidos": [
            {"codigo": "cont-principal", "entidad_ref": "poi-test", "tipo": "PRINCIPAL", "titulo": None,
             "texto": {"es": "Principal."}, "orden": 0, "afirmaciones_ref": []},
            {"codigo": "cont-saber-mas", "entidad_ref": "poi-test", "tipo": "SABER_MAS",
             "titulo": {"es": "Historia del lago"}, "texto": {"es": "Saber más."}, "orden": 1,
             "afirmaciones_ref": []},
        ],
        "imagenes": [], "zonas_imagen": [], "juegos_observacion": [],
    }


def _entrada(**kw):
    e = {"codigo": "audio-principal-es", "contenido_ref": "cont-principal", "idioma": "es",
         "tipo_audio": "GENERAL", "orden": 0, "duracion_seg": 30, "archivo_local": "", "archivo": "",
         "mime": "audio/mpeg", "origen": "HUMANO"}
    e.update(kw)
    return e


def _ffmpeg():
    return shutil.which("ffmpeg") or (r"C:\ffmpeg\bin\ffmpeg.exe" if Path(r"C:\ffmpeg\bin\ffmpeg.exe").is_file() else None)


class PruebasReglas(unittest.TestCase):
    def test_audio_no_publicable_se_puede_guardar(self):
        self.assertEqual(ga.verificar_entradas([_entrada(duracion_seg=None, archivo="")], CONTENIDOS), [])

    def test_dos_general_mismo_contenido_e_idioma(self):
        errores = ga.verificar_entradas([_entrada(), _entrada(codigo="audio-otro")], CONTENIDOS)
        self.assertTrue(any("GENERAL" in e for e in errores))

    def test_general_en_otro_idioma_es_valido(self):
        self.assertEqual(ga.verificar_entradas([_entrada(), _entrada(codigo="audio-en", idioma="en")], CONTENIDOS), [])

    def test_general_con_orden_distinto_de_cero(self):
        self.assertTrue(ga.verificar_entradas([_entrada(orden=2)], CONTENIDOS))

    def test_orden_repetido_en_complementarios(self):
        errores = ga.verificar_entradas([
            _entrada(codigo="a1", tipo_audio="COMPLEMENTARIO", orden=1),
            _entrada(codigo="a2", tipo_audio="COMPLEMENTARIO", orden=1),
        ], CONTENIDOS)
        self.assertTrue(any("orden 1" in e for e in errores))

    def test_contenido_inexistente_codigo_repetido_y_enums(self):
        errores = ga.verificar_entradas([
            _entrada(contenido_ref="no-existe"), _entrada(codigo="audio-principal-es", idioma="en"),
            _entrada(codigo="x", idioma="fr", tipo_audio="OTRO", origen="ROBOT"),
        ], CONTENIDOS)
        texto = "\n".join(errores)
        for fragmento in ("no existe", "repetido", "idioma inválido", "tipo de audio inválido", "origen inválido"):
            self.assertIn(fragmento, texto)

    def test_ruta_ubiguia_local_se_rechaza_y_uploads_o_url_se_aceptan(self):
        self.assertTrue(ga.verificar_entradas([_entrada(archivo="ESPAÑOL/x.mp3")], CONTENIDOS))
        self.assertEqual(ga.verificar_entradas([_entrada(archivo="/uploads/poi-audios/x.mp3")], CONTENIDOS), [])
        self.assertEqual(ga.verificar_entradas([_entrada(archivo="https://cdn.ejemplo/x.mp3")], CONTENIDOS), [])

    def test_saber_mas_general_se_mantiene_general(self):
        entrada = _entrada(codigo="audio-saber-mas-es", contenido_ref="cont-saber-mas")
        self.assertEqual(ga.verificar_entradas([entrada], CONTENIDOS), [])
        self.assertEqual(entrada["tipo_audio"], "GENERAL")

    def test_codigo_sugerido(self):
        self.assertEqual(ga.codigo_sugerido("cont-principal", "es", "GENERAL", 0, set()), "audio-principal-es")
        self.assertEqual(ga.codigo_sugerido("cont-principal", "en", "COMPLEMENTARIO", 2, set()), "audio-principal-en-02")
        self.assertEqual(ga.codigo_sugerido("cont-principal", "es", "GENERAL", 0, {"audio-principal-es"}),
                         "audio-principal-es-2")

    def test_ruta_estandar(self):
        self.assertEqual(ga.ruta_ubiguia_estandar("audio-x-es"), "/uploads/poi-audios/audio-x-es.mp3")


class _ConPOI(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.poi = self.tmp / "POI"
        self.poi.mkdir()
        adaptador_poi.escribir_poi_package(self.poi, _paquete())
        self.mp3 = self.tmp / "origen.mp3"
        self.mp3.write_bytes(b"mp3-de-prueba")

    def tearDown(self):
        self._tmp.cleanup()


class PruebasArchivos(_ConPOI):
    def test_incorpora_en_carpeta_oficial_sin_tocar_el_original(self):
        rel = ga.incorporar_mp3(self.poi, self.mp3, "en", "audio-principal-en")
        self.assertEqual(rel, "INGLES/audio/audio-principal-en.mp3")
        self.assertEqual((self.poi / rel).read_bytes(), b"mp3-de-prueba")
        self.assertTrue(self.mp3.is_file())

    def test_no_sobrescribe_un_archivo_distinto_y_reutiliza_uno_identico(self):
        rel1 = ga.incorporar_mp3(self.poi, self.mp3, "es", "a")
        self.assertEqual(ga.incorporar_mp3(self.poi, self.mp3, "es", "a"), rel1)
        otro = self.tmp / "otro.mp3"
        otro.write_bytes(b"otro-contenido")
        rel2 = ga.incorporar_mp3(self.poi, otro, "es", "a")
        self.assertNotEqual(rel1, rel2)
        self.assertEqual((self.poi / rel1).read_bytes(), b"mp3-de-prueba")

    def test_rechaza_no_mp3(self):
        wav = self.tmp / "x.wav"
        wav.write_bytes(b"x")
        with self.assertRaises(ga.ErrorGestionAudio):
            ga.incorporar_mp3(self.poi, wav, "es", "a")

    @unittest.skipUnless(_ffmpeg(), "ffmpeg no disponible")
    def test_mide_duracion_real_con_ffprobe(self):
        destino = self.tmp / "tono.mp3"
        subprocess.run([_ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                        "-ac", "1", str(destino)], check=True, timeout=60)
        segundos = ga.medir_duracion(destino)
        self.assertIsNotNone(segundos)
        self.assertAlmostEqual(segundos, 3.0, delta=0.2)
        self.assertEqual(ga.duracion_entera(segundos), 3)

    def test_duracion_de_archivo_no_audio_es_none(self):
        self.assertIsNone(ga.medir_duracion(self.mp3))

    def test_guardar_y_sincronizar_refleja_en_el_package_y_valida(self):
        rel = ga.incorporar_mp3(self.poi, self.mp3, "es", "audio-saber-mas-es")
        entradas = [_entrada(codigo="audio-saber-mas-es", contenido_ref="cont-saber-mas", archivo_local=rel,
                             archivo=ga.ruta_ubiguia_estandar("audio-saber-mas-es"), duracion_seg=12)]
        ga.guardar_entradas(self.poi, entradas, CONTENIDOS)
        multimedia.sincronizar_multimedia(self.poi)
        paquete = adaptador_poi.leer_poi_package(self.poi)
        self.assertEqual(paquete["audios"][0]["tipo_audio"], "GENERAL")
        self.assertEqual(paquete["audios"][0]["archivo"], "/uploads/poi-audios/audio-saber-mas-es.mp3")
        self.assertEqual([p for p in validar_poi_package(paquete) if p.coleccion == "audios"], [])
        self.assertEqual(ga.estado_publicacion(entradas[0], self.poi), [])

    def test_guardar_con_error_estructural_no_escribe(self):
        with self.assertRaises(ga.ErrorGestionAudio):
            ga.guardar_entradas(self.poi, [_entrada(), _entrada(codigo="b")], CONTENIDOS)
        self.assertFalse((self.poi / "_research" / "audios.json").exists())

    def test_no_publicable_queda_pendiente_en_validacion(self):
        ga.guardar_entradas(self.poi, [_entrada(archivo="", duracion_seg=None)], CONTENIDOS)
        multimedia.sincronizar_multimedia(self.poi)
        campos = {p.campo for p in validar_poi_package(adaptador_poi.leer_poi_package(self.poi)) if p.coleccion == "audios"}
        self.assertIn("archivo", campos)
        self.assertIn("duracion_seg", campos)


class PruebasPantalla(_ConPOI):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def _abrir(self):
        import ui_audios
        win = ui_audios.abrir_gestor_audios(self.root, self.poi)
        self.addCleanup(lambda: win.winfo_exists() and win.destroy())
        return win

    def test_alta_guardado_y_eliminacion_con_confirmacion(self):
        win = self._abrir()
        win.audios_nuevo()
        v = win.audios_vars
        self.assertTrue(v["contenido"].get())
        self.assertEqual(v["codigo"].get(), "audio-principal-es")
        rel = ga.incorporar_mp3(self.poi, self.mp3, "es", v["codigo"].get())
        v["archivo_local"].set(rel)
        v["duracion"].set("25")
        with mock.patch("tkinter.messagebox.showinfo"):
            self.assertTrue(win.audios_guardar())
        entradas = ga.leer_entradas(self.poi)
        self.assertEqual(len(entradas), 1)
        self.assertEqual(entradas[0]["archivo"], "")  # nunca se inventa una ruta
        self.assertEqual(len(adaptador_poi.leer_poi_package(self.poi)["audios"]), 1)

        with mock.patch("tkinter.messagebox.askyesno", return_value=False):
            win.audios_eliminar()
        self.assertEqual(len(ga.leer_entradas(self.poi)), 1)
        with mock.patch("tkinter.messagebox.askyesno", return_value=True):
            win.audios_eliminar()
        self.assertEqual(ga.leer_entradas(self.poi), [])
        self.assertTrue((self.poi / rel).is_file())  # el MP3 no se borra

    def test_marcar_revisado_solo_habilitado_si_hay_pendiente(self):
        ga.guardar_entradas(self.poi, [_entrada()], CONTENIDOS)
        multimedia.sincronizar_multimedia(self.poi)
        win = self._abrir()
        self.assertEqual(str(win.audios_btn_revisado["state"]), "disabled")
        win.destroy()
        ediciones_manuales.aplicar_edicion_contenido(self.poi, "cont-principal", texto="Texto nuevo.")
        win = self._abrir()
        self.assertEqual(str(win.audios_btn_revisado["state"]), "normal")

    def test_detecta_cambios_sin_guardar_y_descarta(self):
        ga.guardar_entradas(self.poi, [_entrada()], CONTENIDOS)
        win = self._abrir()
        self.assertFalse(win.audios_hay_cambios())
        win.audios_vars["duracion"].set("99")
        self.assertTrue(win.audios_hay_cambios())
        win.audios_descartar()
        self.assertFalse(win.audios_hay_cambios())
        self.assertEqual(win.audios_vars["duracion"].get(), "30")

    def test_cancelar_al_cambiar_de_audio_conserva_las_modificaciones(self):
        ga.guardar_entradas(self.poi, [_entrada(), _entrada(codigo="audio-sm-es", contenido_ref="cont-saber-mas")],
                            CONTENIDOS)
        win = self._abrir()
        win.audios_vars["duracion"].set("99")
        with mock.patch("tkinter.messagebox.askyesnocancel", return_value=None) as pregunta:
            win.audios_tabla.selection_set("1")
            win.update()
        pregunta.assert_called_once()
        self.assertEqual(win.audios_vars["duracion"].get(), "99")
        self.assertEqual(win.audios_estado["indice"], 0)
        self.assertEqual(ga.leer_entradas(self.poi)[0]["duracion_seg"], 30)

    def test_no_sobrescribe_si_el_manifiesto_cambio_por_fuera(self):
        ga.guardar_entradas(self.poi, [_entrada()], CONTENIDOS)
        win = self._abrir()
        ga.guardar_entradas(self.poi, [_entrada(duracion_seg=77)], CONTENIDOS)  # otra ventana/proceso
        win.audios_vars["duracion"].set("10")
        with mock.patch("tkinter.messagebox.showerror") as error:
            self.assertFalse(win.audios_guardar())
        error.assert_called_once()
        self.assertEqual(ga.leer_entradas(self.poi)[0]["duracion_seg"], 77)


if __name__ == "__main__":
    unittest.main()
