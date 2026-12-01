"""Pruebas de la edición manual de contenidos (Bloque D del cierre de
producción, `motor_investigacion.poi_package.ediciones_manuales`).

Ejecutar con:  python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from motor_investigacion.entidades.poi import adaptador as adaptador_poi  # noqa: E402
from motor_investigacion.poi_package import ediciones_manuales as em  # noqa: E402


def _paquete_base() -> dict:
    return {
        "schema_version": "1.0",
        "package": {"source_type": "EDITOR", "actor": "test", "generated_at": None},
        "poi": {"codigo": "poi-test", "tipo": "PARQUE", "nombre": "POI de prueba"},
        "obras": [], "elementos": [], "subelementos": [], "personas": [],
        "historias": [], "acontecimientos": [], "simbolos": [], "relaciones": [],
        "fuentes": [], "evidencias": [], "afirmaciones": [], "discrepancias": [],
        "contenidos": [
            {
                "codigo": "cont-principal", "entidad_ref": "poi-test", "tipo": "PRINCIPAL",
                "titulo": None, "texto": {"es": "Texto principal original."}, "orden": 0,
                "afirmaciones_ref": [],
            },
            {
                "codigo": "cont-saber-mas", "entidad_ref": "poi-test", "tipo": "SABER_MAS",
                "titulo": {"es": "Título original"}, "texto": {"es": "Texto saber más original."},
                "orden": 1, "afirmaciones_ref": [],
            },
        ],
        "imagenes": [], "zonas_imagen": [], "juegos_observacion": [],
        "audios": [{
            "codigo": "audio-saber-mas-es", "contenido_ref": "cont-saber-mas", "idioma": "es",
            "tipo_audio": "GENERAL", "orden": 0, "archivo": "/uploads/poi-audios/x.mp3",
            "duracion_seg": 30, "mime": "audio/mpeg", "origen": "HUMANO",
        }],
    }


class _Base(unittest.TestCase):
    def _poi_con_package(self, tmp, paquete=None) -> Path:
        poi_dir = Path(tmp) / "POI"
        poi_dir.mkdir()
        adaptador_poi.escribir_poi_package(poi_dir, paquete or _paquete_base())
        return poi_dir


class PruebasListarContenidosEditables(_Base):
    def test_sin_poi_package_devuelve_lista_vacia(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = Path(tmp) / "POI"
            poi_dir.mkdir()
            self.assertEqual(em.listar_contenidos_editables(poi_dir), [])

    def test_lista_contenidos_con_su_audio_asociado(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            contenidos = em.listar_contenidos_editables(poi_dir)

        por_codigo = {c["codigo"]: c for c in contenidos}
        self.assertEqual(por_codigo["cont-principal"]["audios"], [])
        self.assertEqual(por_codigo["cont-saber-mas"]["audios"], ["audio-saber-mas-es"])
        self.assertEqual(por_codigo["cont-saber-mas"]["titulo"], "Título original")
        self.assertEqual(por_codigo["cont-principal"]["texto"], "Texto principal original.")


class PruebasAplicarEdicionContenido(_Base):
    def test_edita_solo_texto_no_toca_titulo(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", texto="Texto corregido.")
            paquete = adaptador_poi.leer_poi_package(poi_dir)

        contenido = next(c for c in paquete["contenidos"] if c["codigo"] == "cont-saber-mas")
        self.assertEqual(contenido["texto"], {"es": "Texto corregido."})
        self.assertEqual(contenido["titulo"], {"es": "Título original"})

    def test_edita_solo_titulo_no_toca_texto(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", titulo="Título nuevo")
            paquete = adaptador_poi.leer_poi_package(poi_dir)

        contenido = next(c for c in paquete["contenidos"] if c["codigo"] == "cont-saber-mas")
        self.assertEqual(contenido["titulo"], {"es": "Título nuevo"})
        self.assertEqual(contenido["texto"], {"es": "Texto saber más original."})

    def test_titulo_vacio_lo_deja_en_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", titulo="")
            paquete = adaptador_poi.leer_poi_package(poi_dir)
        contenido = next(c for c in paquete["contenidos"] if c["codigo"] == "cont-saber-mas")
        self.assertIsNone(contenido["titulo"])

    def test_texto_vacio_es_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            with self.assertRaises(em.ErrorEdicionManual):
                em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", texto="   ")

    def test_codigo_inexistente_es_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            with self.assertRaises(em.ErrorEdicionManual):
                em.aplicar_edicion_contenido(poi_dir, "no-existe", texto="x")

    def test_no_toca_otras_colecciones_ni_referencias(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            antes = adaptador_poi.leer_poi_package(poi_dir)
            em.aplicar_edicion_contenido(poi_dir, "cont-principal", texto="Nuevo texto principal.")
            despues = adaptador_poi.leer_poi_package(poi_dir)

        for clave in ("poi", "obras", "elementos", "personas", "fuentes", "audios", "afirmaciones"):
            self.assertEqual(antes[clave], despues[clave])


def _paquete_con_errores_multimedia() -> dict:
    """Package con los dos errores preexistentes del POI de prueba
    visual: imagen sin REMOTE_URL y audio sin URL servible."""
    paquete = _paquete_base()
    paquete["obras"] = [{"codigo": "obra-1", "nombre": "Obra original"}]
    paquete["imagenes"] = [{
        "codigo": "img-rota", "entidad_ref": "poi-test",
        "asset": {"kind": "REMOTE_URL", "url": ""},
        "descripcion": {"es": "x"}, "alt": {"es": "x"}, "autor": "a", "derechos": "d",
        "fuente_ref": None, "orden": 1,
    }]
    paquete["audios"][0]["archivo"] = "ESPAÑOL/audio-local.mp3"
    return paquete


class PruebasErroresPreexistentes(_Base):
    """Corrección: una edición local válida no debe quedar bloqueada
    por errores preexistentes ajenos (multimedia sin URL); sí debe
    rechazarse si introduce errores nuevos."""

    def _errores(self, paquete):
        from motor_investigacion.poi_package.validador import NIVEL_ERROR, validar_poi_package
        return [p for p in validar_poi_package(paquete) if p.nivel == NIVEL_ERROR]

    def test_fixture_tiene_errores_multimedia_preexistentes(self):
        errores = self._errores(_paquete_con_errores_multimedia())
        colecciones = {p.coleccion for p in errores}
        self.assertIn("imagenes", colecciones)
        self.assertIn("audios", colecciones)

    def test_guarda_texto_persiste_y_marca_audio_pendiente(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_errores_multimedia())
            resultado = em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", texto="Texto editado localmente.")
            paquete = adaptador_poi.leer_poi_package(poi_dir)
            avisos = em.audios_posiblemente_desactualizados(poi_dir)

        contenido = next(c for c in paquete["contenidos"] if c["codigo"] == "cont-saber-mas")
        self.assertEqual(contenido["texto"], {"es": "Texto editado localmente."})
        self.assertEqual(resultado["audios_afectados"], ["audio-saber-mas-es"])
        self.assertEqual(avisos, ["audio-saber-mas-es"])
        self.assertEqual(len(resultado["errores_pendientes"]), len(self._errores(paquete)))
        self.assertTrue(resultado["errores_pendientes"])

    def test_errores_multimedia_siguen_en_validacion_integral(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_errores_multimedia())
            em.aplicar_edicion_contenido(poi_dir, "cont-principal", texto="Otro texto.")
            paquete = adaptador_poi.leer_poi_package(poi_dir)
        colecciones = {p.coleccion for p in self._errores(paquete)}
        self.assertIn("imagenes", colecciones)
        self.assertIn("audios", colecciones)
        # Nunca se inventa una URL.
        self.assertEqual(paquete["imagenes"][0]["asset"]["url"], "")
        self.assertEqual(paquete["audios"][0]["archivo"], "ESPAÑOL/audio-local.mp3")

    def test_edicion_entidad_con_errores_preexistentes(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_errores_multimedia())
            resultado = em.aplicar_edicion_entidad(poi_dir, "obras", "obra-1", nombre="Obra renombrada")
            paquete = adaptador_poi.leer_poi_package(poi_dir)
        self.assertEqual(paquete["obras"][0]["nombre"], "Obra renombrada")
        self.assertTrue(resultado["errores_pendientes"])

    def _validador_que_agrega_error_tras_editar(self, campo_editado):
        """Simula una edición que introduce un error estructural nuevo:
        el validador real, más un ERROR extra si el package ya contiene
        el valor editado."""
        from unittest import mock
        from motor_investigacion.poi_package.validador import (
            NIVEL_ERROR, ProblemaPaquete, validar_poi_package,
        )

        def falso(paquete, *a, **k):
            problemas = validar_poi_package(paquete, *a, **k)
            if campo_editado in json.dumps(paquete, ensure_ascii=False):
                problemas.append(ProblemaPaquete(NIVEL_ERROR, "contenidos", "x", "entidad_ref", "referencia rota."))
            return problemas

        return mock.patch.object(em, "validar_poi_package", side_effect=falso)

    def test_rechaza_contenido_que_introduce_error_nuevo_sin_escribir(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_errores_multimedia())
            antes = adaptador_poi.leer_poi_package(poi_dir)
            with self._validador_que_agrega_error_tras_editar("VALOR-ROTO"):
                with self.assertRaises(em.ErrorEdicionManual) as ctx:
                    em.aplicar_edicion_contenido(poi_dir, "cont-principal", texto="VALOR-ROTO")
            despues = adaptador_poi.leer_poi_package(poi_dir)
            avisos = em.audios_posiblemente_desactualizados(poi_dir)
        self.assertIn("referencia rota", str(ctx.exception))
        self.assertNotIn("imagenes", str(ctx.exception))  # solo informa lo nuevo
        self.assertEqual(antes, despues)
        self.assertEqual(avisos, [])

    def test_rechaza_entidad_que_introduce_error_nuevo_sin_escribir(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_errores_multimedia())
            antes = adaptador_poi.leer_poi_package(poi_dir)
            with self._validador_que_agrega_error_tras_editar("NOMBRE-ROTO"):
                with self.assertRaises(em.ErrorEdicionManual):
                    em.aplicar_edicion_entidad(poi_dir, "obras", "obra-1", nombre="NOMBRE-ROTO")
            despues = adaptador_poi.leer_poi_package(poi_dir)
        self.assertEqual(antes, despues)

    def test_exportacion_sigue_bloqueada_por_errores(self):
        """Las operaciones finales no usan la validación incremental:
        el package editado sigue teniendo errores bloqueantes."""
        from motor_investigacion.poi_package.validador import tiene_errores, validar_poi_package
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_errores_multimedia())
            em.aplicar_edicion_contenido(poi_dir, "cont-principal", texto="Texto.")
            paquete = adaptador_poi.leer_poi_package(poi_dir)
        self.assertTrue(tiene_errores(validar_poi_package(paquete)))


class PruebasAvisosAudio(_Base):
    def test_editar_texto_con_audio_asociado_marca_aviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            resultado = em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", texto="Texto nuevo, distinto.")
            avisos = em.audios_posiblemente_desactualizados(poi_dir)

        self.assertEqual(resultado["audios_afectados"], ["audio-saber-mas-es"])
        self.assertEqual(avisos, ["audio-saber-mas-es"])

    def test_editar_solo_titulo_no_marca_aviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            resultado = em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", titulo="Otro título")
            avisos = em.audios_posiblemente_desactualizados(poi_dir)

        self.assertEqual(resultado["audios_afectados"], [])
        self.assertEqual(avisos, [])

    def test_editar_texto_igual_al_actual_no_marca_aviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            resultado = em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", texto="Texto saber más original.")
            avisos = em.audios_posiblemente_desactualizados(poi_dir)

        self.assertEqual(resultado["audios_afectados"], [])
        self.assertEqual(avisos, [])

    def test_editar_contenido_sin_audio_no_marca_nada(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            resultado = em.aplicar_edicion_contenido(poi_dir, "cont-principal", texto="Texto principal nuevo.")
            avisos = em.audios_posiblemente_desactualizados(poi_dir)

        self.assertEqual(resultado["audios_afectados"], [])
        self.assertEqual(avisos, [])

    def test_marcar_audio_revisado_limpia_el_aviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", texto="Texto nuevo, distinto.")
            em.marcar_audio_revisado(poi_dir, "audio-saber-mas-es")
            avisos = em.audios_posiblemente_desactualizados(poi_dir)

        self.assertEqual(avisos, [])

    def test_listar_contenidos_editables_refleja_el_aviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp)
            em.aplicar_edicion_contenido(poi_dir, "cont-saber-mas", texto="Texto nuevo, distinto.")
            contenidos = em.listar_contenidos_editables(poi_dir)

        por_codigo = {c["codigo"]: c for c in contenidos}
        self.assertTrue(por_codigo["cont-saber-mas"]["tiene_aviso_audio"])
        self.assertFalse(por_codigo["cont-principal"]["tiene_aviso_audio"])


def _paquete_con_entidades() -> dict:
    paquete = _paquete_base()
    paquete["obras"] = [{"codigo": "obra-test", "poi_ref": "poi-test", "tipo": "MONUMENTO", "nombre": "Obra original"}]
    paquete["elementos"] = [{
        "codigo": "elemento-test", "obra_ref": "obra-test", "tipo": "ESCULTURA",
        "nombre": "Elemento original", "observable": True,
    }]
    paquete["personas"] = [{
        "codigo": "persona-test", "nombre": "Persona Original",
        "nombre_alternativo": "", "resumen_identificacion": "Resumen original.",
    }]
    return paquete


class PruebasListarEntidadesEditables(_Base):
    def test_coleccion_no_editable_devuelve_lista_vacia(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            self.assertEqual(em.listar_entidades_editables(poi_dir, "fuentes"), [])

    def test_lista_obras_con_sus_campos_editables(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            resultado = em.listar_entidades_editables(poi_dir, "obras")
        self.assertEqual(resultado, [{"codigo": "obra-test", "nombre": "Obra original"}])

    def test_lista_personas_con_sus_campos_editables(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            resultado = em.listar_entidades_editables(poi_dir, "personas")
        self.assertEqual(resultado, [{
            "codigo": "persona-test", "nombre": "Persona Original",
            "nombre_alternativo": "", "resumen_identificacion": "Resumen original.",
        }])


class PruebasAplicarEdicionEntidad(_Base):
    def test_edita_nombre_de_obra(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            em.aplicar_edicion_entidad(poi_dir, "obras", "obra-test", nombre="Obra corregida")
            paquete = adaptador_poi.leer_poi_package(poi_dir)
        self.assertEqual(paquete["obras"][0]["nombre"], "Obra corregida")

    def test_edita_observable_de_elemento(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            em.aplicar_edicion_entidad(poi_dir, "elementos", "elemento-test", observable=False)
            paquete = adaptador_poi.leer_poi_package(poi_dir)
        self.assertFalse(paquete["elementos"][0]["observable"])
        self.assertEqual(paquete["elementos"][0]["nombre"], "Elemento original")  # no tocado

    def test_edita_varios_campos_de_persona_a_la_vez(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            em.aplicar_edicion_entidad(
                poi_dir, "personas", "persona-test",
                nombre_alternativo="Alias", resumen_identificacion="Resumen corregido.",
            )
            paquete = adaptador_poi.leer_poi_package(poi_dir)
        persona = paquete["personas"][0]
        self.assertEqual(persona["nombre_alternativo"], "Alias")
        self.assertEqual(persona["resumen_identificacion"], "Resumen corregido.")
        self.assertEqual(persona["nombre"], "Persona Original")  # no tocado

    def test_nombre_vacio_es_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            with self.assertRaises(em.ErrorEdicionManual):
                em.aplicar_edicion_entidad(poi_dir, "obras", "obra-test", nombre="   ")

    def test_campo_no_editable_es_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            with self.assertRaises(em.ErrorEdicionManual):
                em.aplicar_edicion_entidad(poi_dir, "obras", "obra-test", poi_ref="otro-poi")

    def test_coleccion_no_editable_es_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            with self.assertRaises(em.ErrorEdicionManual):
                em.aplicar_edicion_entidad(poi_dir, "relaciones", "x", nombre="y")

    def test_codigo_inexistente_es_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            with self.assertRaises(em.ErrorEdicionManual):
                em.aplicar_edicion_entidad(poi_dir, "obras", "no-existe", nombre="y")

    def test_no_toca_codigo_ni_referencias(self):
        with tempfile.TemporaryDirectory() as tmp:
            poi_dir = self._poi_con_package(tmp, _paquete_con_entidades())
            antes = adaptador_poi.leer_poi_package(poi_dir)
            em.aplicar_edicion_entidad(poi_dir, "elementos", "elemento-test", nombre="Nuevo nombre")
            despues = adaptador_poi.leer_poi_package(poi_dir)
        self.assertEqual(despues["elementos"][0]["codigo"], antes["elementos"][0]["codigo"])
        self.assertEqual(despues["elementos"][0]["obra_ref"], antes["elementos"][0]["obra_ref"])
        self.assertEqual(antes["obras"], despues["obras"])
        self.assertEqual(antes["contenidos"], despues["contenidos"])


if __name__ == "__main__":
    unittest.main()
