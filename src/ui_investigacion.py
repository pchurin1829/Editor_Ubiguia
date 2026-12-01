"""Extensión de UI del Motor de Investigación de UBIGUIA.

Sigue exactamente el mismo patrón de extensión ya usado por
ui_chatgpt.py y status_patch.py: envuelve métodos de EditorUBIGUIA sin
modificar ui_main.py.

Etapa 5: el proveedor a usar lo decide crear_proveedor() (ver
motor_investigacion/proveedor_activo.py) — esta UI ya no instancia
ProveedorInvestigacionSimulado directamente. Sigue sin incluir
observaciones, descubrimiento, exportación ni un selector gráfico de
proveedor. Bloque D del cierre de producción agregó una pestaña de
edición manual de `titulo`/`texto` de CONTENIDO (`_agregar_pestana_
editar_contenido`) -- edición de contenidos generados por IA, nunca
del borrador narrativo legado (`POI_MASTER_BORRADOR.md` sigue siendo
de solo lectura acá).
"""
import threading
import time
import hashlib
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText

import json

import etiquetas_poi
import ventanas
from motor_investigacion import estados
from motor_investigacion import motor
from motor_investigacion.entidades.poi import adaptador as adaptador_poi
from motor_investigacion.motor import ejecutar_investigacion, promover_a_master
from motor_investigacion.poi_package import ediciones_manuales
from motor_investigacion.poi_package.validador import tiene_errores, validar_poi_package
from motor_investigacion.proveedor_activo import crear_proveedor, crear_proveedor_etapas
from motor_investigacion.ubiguia_client import ErrorClienteUbiguia, ErrorConfiguracionUbiguia, crear_cliente_desde_env

ARCHIVOS_RESEARCH = (
    "research.json",
    "POI_MASTER_BORRADOR.md",
    "fuentes.md",
    "observaciones.md",
    "historial.json",
    "poi_package.json",
)

# M7.2A2: fases visibles del pipeline turístico (sección 19: "Mostrar
# Investigando... / Creando experiencia turística... / Validando...").
FASE_INVESTIGANDO = "Investigando..."
FASE_EXPERIENCIA = "Creando experiencia turística..."
FASE_VALIDANDO = "Validando..."

# M7.2B: estado simple de la integración con UBIGUIA por ventana de
# revisión (sección 19: "No validado / Validado / Guardado / Error").
# No se persiste en disco -- se resetea cada vez que se abre la ventana.
ESTADO_UBIGUIA_NO_VALIDADO = "No validado"
ESTADO_UBIGUIA_VALIDADO = "Validado"
ESTADO_UBIGUIA_GUARDADO = "Guardado"
ESTADO_UBIGUIA_PUBLICADO = "Publicado"
ESTADO_UBIGUIA_ERROR = "Error"


def apply_investigacion_ui(EditorClass):
    if getattr(EditorClass, "_investigacion_ui_applied", False):
        return

    original_build_ui = EditorClass.build_ui
    original_update_status = EditorClass.update_status

    def build_ui(self):
        original_build_ui(self)
        main = getattr(self, "contenedor_acciones", None) or self.winfo_children()[0]
        box = ttk.LabelFrame(main, text="Motor de Investigación")
        box.pack(fill="x", pady=(8, 0))
        self.btn_investigar_poi = ttk.Button(
            box,
            text="Investigar POI",
            command=lambda: self.investigar_poi_seleccionado(),
            state="disabled",
        )
        self.btn_investigar_poi.pack(side="left", padx=5, pady=5)
        self.btn_pipeline_turistico = ttk.Button(
            box,
            text="Generar experiencia turística",
            command=lambda: self.generar_experiencia_turistica_seleccionada(),
            state="disabled",
        )
        self.btn_pipeline_turistico.pack(side="left", padx=5, pady=5)
        self.btn_revisar_investigacion = ttk.Button(
            box,
            text="Revisar investigación",
            command=lambda: self.revisar_investigacion_seleccionada(),
            state="disabled",
        )
        self.btn_revisar_investigacion.pack(side="left", padx=5, pady=5)
        self.btn_aprobar_investigacion = ttk.Button(
            box,
            text="Aprobar investigación",
            command=lambda: self.aprobar_investigacion_seleccionada(),
            state="disabled",
        )
        self.btn_aprobar_investigacion.pack(side="left", padx=5, pady=5)

    def update_status(self):
        original_update_status(self)
        nombres = self.selected_names()
        if not nombres:
            self.btn_investigar_poi.config(state="disabled")
            self.btn_pipeline_turistico.config(state="disabled")
            self.btn_revisar_investigacion.config(state="disabled")
            self.btn_aprobar_investigacion.config(state="disabled")
            return
        self.btn_investigar_poi.config(state="normal")
        self.btn_pipeline_turistico.config(state="normal")
        poi_dir = self.current_city_path() / nombres[0]
        carpeta_research = adaptador_poi.ruta_research(poi_dir)
        datos = estados.leer_estado(carpeta_research)
        estado_texto = datos["state"] if datos else "(sin investigar)"
        self.status_var.set(self.status_var.get() + f"\n\nInvestigación:\n{estado_texto}")

        tiene_investigacion = (carpeta_research / estados.NOMBRE_ARCHIVO_ESTADO).exists()
        self.btn_revisar_investigacion.config(state="normal" if tiene_investigacion else "disabled")

        puede_aprobar = datos is not None and datos.get("state") == estados.EN_REVISION
        self.btn_aprobar_investigacion.config(state="normal" if puede_aprobar else "disabled")

    def investigar_poi_seleccionado(self):
        poi_dir = self.selected_path()
        if not poi_dir:
            return

        carpeta_research = adaptador_poi.ruta_research(poi_dir)
        estado_previo = estados.leer_estado(carpeta_research)
        estado_previo_texto = estado_previo["state"] if estado_previo else "(sin investigar)"

        if estado_previo is not None:
            messagebox.showerror(
                "Investigación ya existente",
                f"'{poi_dir.name}' ya tiene una investigación en estado {estado_previo_texto}.\n\n"
                "Esta etapa del Motor de Investigación solo admite la primera investigación de un POI.",
            )
            return

        self.btn_investigar_poi.config(state="disabled")
        ventana_progreso = _abrir_ventana_progreso(self)

        resultado = {}

        def trabajar():
            inicio = time.monotonic()
            try:
                resultado["datos"] = ejecutar_investigacion(poi_dir, crear_proveedor())
            except Exception as exc:  # noqa: BLE001 — se reporta al editor, no se silencia
                resultado["error"] = exc
            resultado["duracion"] = time.monotonic() - inicio

        hilo = threading.Thread(target=trabajar, daemon=True)
        hilo.start()

        def verificar():
            if hilo.is_alive():
                self.after(150, verificar)
                return

            ventana_progreso.destroy()
            self.btn_investigar_poi.config(state="normal")

            if "error" in resultado:
                messagebox.showerror("Error en la investigación", str(resultado["error"]))
                self.update_status()
                return

            datos = resultado["datos"]
            archivos_texto = "\n".join(f"- {nombre}" for nombre in ARCHIVOS_RESEARCH)
            messagebox.showinfo(
                "Investigación completa",
                f"Estado anterior: {estado_previo_texto}\n"
                f"Estado actual: {datos['state']}\n\n"
                f"Archivos creados:\n{archivos_texto}\n\n"
                f"Tiempo de ejecución: {resultado['duracion']:.1f} s",
            )
            self.update_status()

        self.after(150, verificar)

    def generar_experiencia_turistica_seleccionada(self):
        """Corre el pipeline turístico de 3 etapas (M7.2A2) sobre el
        POI seleccionado, mostrando en qué fase está
        (Investigando.../Creando experiencia turística.../Validando...,
        sección 19 del incremento). No envía nada a UBIGUIA -- solo
        produce los artefactos locales (research_knowledge.json,
        research_experience.json, poi_package.json, etc.)."""
        poi_dir = self.selected_path()
        if not poi_dir:
            return

        carpeta_research = adaptador_poi.ruta_research(poi_dir)
        estado_previo = estados.leer_estado(carpeta_research)
        estado_previo_texto = estado_previo["state"] if estado_previo else "(sin investigar)"

        if estado_previo is not None:
            messagebox.showerror(
                "Investigación ya existente",
                f"'{poi_dir.name}' ya tiene una investigación en estado {estado_previo_texto}.\n\n"
                "El pipeline turístico solo admite la primera investigación de un POI.",
            )
            return

        self.btn_pipeline_turistico.config(state="disabled")
        fase_actual = {"texto": FASE_INVESTIGANDO}
        ventana_progreso, etiqueta_fase = _abrir_ventana_progreso_fases(self, fase_actual["texto"])

        resultado = {}

        def trabajar():
            inicio = time.monotonic()
            try:
                proveedor = crear_proveedor_etapas()
                motor.iniciar_pipeline_turistico(poi_dir, proveedor)
                motor.ejecutar_etapa1_investigacion(poi_dir, proveedor)
                fase_actual["texto"] = FASE_EXPERIENCIA
                motor.ejecutar_etapa2_experiencia(poi_dir, proveedor)
                fase_actual["texto"] = FASE_VALIDANDO
                resultado["datos"] = motor.ejecutar_etapa3_ensamblado(poi_dir)
            except Exception as exc:  # noqa: BLE001 — se reporta al editor, no se silencia
                resultado["error"] = exc
            resultado["duracion"] = time.monotonic() - inicio

        hilo = threading.Thread(target=trabajar, daemon=True)
        hilo.start()

        def verificar():
            if hilo.is_alive():
                if etiqueta_fase.winfo_exists():
                    etiqueta_fase.config(text=fase_actual["texto"])
                self.after(150, verificar)
                return

            ventana_progreso.destroy()
            self.btn_pipeline_turistico.config(state="normal")

            if "error" in resultado:
                messagebox.showerror("Error en el pipeline turístico", str(resultado["error"]))
                self.update_status()
                return

            datos = resultado["datos"]
            paquete = adaptador_poi.leer_poi_package(poi_dir)
            problemas = validar_poi_package(paquete) if paquete else []
            errores = sum(1 for p in problemas if p.nivel == "ERROR")
            advertencias = sum(1 for p in problemas if p.nivel == "ADVERTENCIA")
            messagebox.showinfo(
                "Pipeline turístico completo",
                f"Estado anterior: {estado_previo_texto}\n"
                f"Estado actual: {datos['state']}\n\n"
                f"Validación local: {errores} error(es), {advertencias} advertencia(s)\n\n"
                f"Tiempo de ejecución: {resultado['duracion']:.1f} s",
            )
            self.update_status()

        self.after(150, verificar)

    def revisar_investigacion_seleccionada(self):
        poi_dir = self.selected_path()
        if not poi_dir:
            return

        carpeta_research = adaptador_poi.ruta_research(poi_dir)
        if not (carpeta_research / estados.NOMBRE_ARCHIVO_ESTADO).exists():
            messagebox.showwarning(
                "Sin investigación",
                f"'{poi_dir.name}' todavía no tiene ninguna investigación para revisar.",
            )
            return

        # VIS-09: una sola ventana de revisión por POI (si ya está
        # abierta, se trae al frente en vez de abrir otra con datos viejos).
        if not hasattr(self, "ventanas_abiertas"):
            self.ventanas_abiertas = {}
        self.ventana_revision = ventanas.abrir_unica(
            self.ventanas_abiertas, ("revision", str(poi_dir)), lambda: _abrir_ventana_revision(self, poi_dir)
        )

    def aprobar_investigacion_seleccionada(self):
        poi_dir = self.selected_path()
        if not poi_dir:
            return

        carpeta_research = adaptador_poi.ruta_research(poi_dir)
        datos = estados.leer_estado(carpeta_research)

        if datos is None:
            messagebox.showerror("Sin investigación", f"'{poi_dir.name}' no tiene research.json.")
            return
        if not adaptador_poi.ruta_borrador_master(poi_dir).exists():
            messagebox.showerror("Falta el borrador", f"'{poi_dir.name}' no tiene POI_MASTER_BORRADOR.md.")
            return
        if datos.get("state") != estados.EN_REVISION:
            messagebox.showerror(
                "Estado incorrecto",
                f"'{poi_dir.name}' está en estado {datos.get('state')}; solo se puede aprobar desde "
                f"{estados.EN_REVISION}.",
            )
            return

        continuar = messagebox.askyesno(
            "Confirmar aprobación",
            "Se reemplazará el contenido actual de POI_MASTER.md por el borrador aprobado.\n\n"
            "La versión anterior quedará respaldada.\n\n"
            "¿Desea continuar?",
        )
        if not continuar:
            return

        try:
            _datos_actualizados, nombre_backup = promover_a_master(poi_dir, actor="editor")
        except Exception as exc:  # noqa: BLE001 — se informa al editor, no se silencia
            messagebox.showerror("Error al aprobar", str(exc))
            self.update_status()
            return

        messagebox.showinfo(
            "Aprobación completa",
            "Investigación aprobada correctamente.\n\n"
            f"Backup generado:\n{nombre_backup}\n\n"
            "POI_MASTER actualizado.",
        )
        self.update_status()

    EditorClass.build_ui = build_ui
    EditorClass.update_status = update_status
    EditorClass.investigar_poi_seleccionado = investigar_poi_seleccionado
    EditorClass.generar_experiencia_turistica_seleccionada = generar_experiencia_turistica_seleccionada
    EditorClass.revisar_investigacion_seleccionada = revisar_investigacion_seleccionada
    EditorClass.aprobar_investigacion_seleccionada = aprobar_investigacion_seleccionada
    EditorClass._investigacion_ui_applied = True


def _abrir_ventana_progreso(parent):
    ventana = tk.Toplevel(parent)
    ventana.title("Motor de Investigación")
    ventana.resizable(False, False)
    ventana.transient(parent)
    ttk.Label(ventana, text="Investigando...", padding=24).pack()
    ventana.protocol("WM_DELETE_WINDOW", lambda: None)
    ventana.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - ventana.winfo_width()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - ventana.winfo_height()) // 2
    ventana.geometry(f"+{x}+{y}")
    return ventana


def _abrir_ventana_progreso_fases(parent, texto_inicial: str):
    """Igual que `_abrir_ventana_progreso()`, pero con una etiqueta que
    el llamador puede actualizar (`.config(text=...)`) para reflejar en
    qué fase del pipeline turístico está (M7.2A2 sección 19). Devuelve
    `(ventana, etiqueta)`."""
    ventana = tk.Toplevel(parent)
    ventana.title("Pipeline turístico")
    ventana.resizable(False, False)
    ventana.transient(parent)
    etiqueta = ttk.Label(ventana, text=texto_inicial, padding=24)
    etiqueta.pack()
    ventana.protocol("WM_DELETE_WINDOW", lambda: None)
    ventana.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - ventana.winfo_width()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - ventana.winfo_height()) // 2
    ventana.geometry(f"+{x}+{y}")
    return ventana, etiqueta


def _abrir_ventana_revision(parent, poi_dir):
    """Ventana con el resultado completo de una investigación. La
    mayoría de las pestañas son de solo lectura; "Editar contenido"
    (Bloque D) permite corregir título/texto de un CONTENIDO sin
    volver a investigar. No modal: no usa transient()+grab_set(), así
    que no bloquea la interacción con el resto del Editor mientras está
    abierta.

    Guarda los widgets clave y los datos de cada pestaña como atributos
    de la ventana (notebook, resumen_datos, texto_borrador,
    texto_fuentes, tabla_historial) para que puedan inspeccionarse
    directamente, tanto desde pruebas automatizadas como desde una
    futura extensión de esta misma ventana."""
    carpeta_research = adaptador_poi.ruta_research(poi_dir)

    ventana = tk.Toplevel(parent)
    ventana.title("Investigación del POI")

    notebook = ttk.Notebook(ventana)
    notebook.pack(fill="both", expand=True, padx=10, pady=10)
    ventana.notebook = notebook

    ventana.resumen_datos = _agregar_pestana_resumen(notebook, carpeta_research)
    ventana.texto_borrador = _agregar_pestana_solo_lectura(
        notebook, "Borrador", adaptador_poi.ruta_borrador_master(poi_dir)
    )
    ventana.texto_fuentes = _agregar_pestana_solo_lectura(notebook, "Fuentes", adaptador_poi.ruta_fuentes(poi_dir))
    ventana.texto_poi_package = _agregar_pestana_poi_package(notebook, poi_dir)
    ventana.tabla_validacion = _agregar_pestana_validacion(notebook, poi_dir)
    _agregar_pestana_editar_contenido(notebook, poi_dir, ventana)
    _agregar_pestana_editar_entidades(notebook, poi_dir, ventana)
    ventana.tabla_historial = _agregar_pestana_historial(notebook, carpeta_research)

    _agregar_barra_ubiguia(parent, ventana, poi_dir)

    def _cerrar():
        pendientes = [n for n, f in getattr(ventana, "comprobadores_cambios", []) if f()]
        if pendientes and not messagebox.askyesno(
            "Cambios sin guardar",
            "Hay cambios sin guardar en: " + ", ".join(pendientes) + ".\n\n¿Cerrar igual y descartarlos?",
            icon="warning", default="no", parent=ventana,
        ):
            return
        ventana.destroy()

    ventana.protocol("WM_DELETE_WINDOW", _cerrar)
    ventana.cerrar_con_confirmacion = _cerrar
    ventanas.preparar_ventana(ventana, parent, 1000, 680)
    return ventana


def _agregar_barra_ubiguia(parent, ventana, poi_dir):
    """M7.2B: acciones "Validar en UBIGUIA" / "Guardar en UBIGUIA" +
    estado simple (sección 19). `parent` es el Editor (para `.after()`
    en el polling del hilo de trabajo, mismo patrón que
    `investigar_poi_seleccionado()`).

    OCT-3C: agrega la acción "Publicar en UBIGUIA", separada de Validar
    y Guardar. Solo se habilita tras un guardado exitoso del POI
    correspondiente (con el `poi_codigo` confirmado por el backend) y se
    invalida si el paquete cambia o se cambia de investigación."""
    barra = ttk.Frame(ventana)
    barra.pack(fill="x", padx=10, pady=(0, 10))

    ttk.Label(barra, text="UBIGUIA:").pack(side="left")
    ventana.estado_ubiguia_var = tk.StringVar(value=ESTADO_UBIGUIA_NO_VALIDADO)
    ttk.Label(barra, textvariable=ventana.estado_ubiguia_var).pack(side="left", padx=(4, 16))

    # OCT-3C: habilitación de publicación. Solo tras guardado exitoso;
    # se invalida si el paquete cambia o cambia la investigación.
    ventana.poi_codigo_guardado = None
    ventana.huella_package_guardado = None
    ventana.poi_dir_guardado = None
    ventana.publicacion_en_curso = False

    ventana.btn_validar_ubiguia = ttk.Button(
        barra, text="Validar en UBIGUIA", command=lambda: _validar_en_ubiguia(parent, ventana, poi_dir)
    )
    ventana.btn_validar_ubiguia.pack(side="left", padx=4)
    ventana.btn_guardar_ubiguia = ttk.Button(
        barra, text="Guardar en UBIGUIA", command=lambda: _guardar_en_ubiguia(parent, ventana, poi_dir)
    )
    ventana.btn_guardar_ubiguia.pack(side="left", padx=4)
    ventana.btn_publicar_ubiguia = ttk.Button(
        barra, text="Publicar en UBIGUIA", command=lambda: _publicar_en_ubiguia(parent, ventana, poi_dir),
        state="disabled",
    )
    ventana.btn_publicar_ubiguia.pack(side="left", padx=4)


def _huella_paquete(paquete: dict) -> str:
    """Huella estable del package guardado (OCT-3C): permite detectar si
    el paquete se modificó después del guardado, en cuyo caso la
    habilitación para publicar queda invalidada."""
    return hashlib.sha256(json.dumps(paquete, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _invalidar_publicacion(ventana) -> None:
    """Limpia el guardado que habilitaba a publicar y deshabilita el
    botón (OCT-3C). No toca el estado UBIGUIA visible."""
    ventana.poi_codigo_guardado = None
    ventana.huella_package_guardado = None
    ventana.poi_dir_guardado = None
    if hasattr(ventana, "btn_publicar_ubiguia"):
        ventana.btn_publicar_ubiguia.config(state="disabled")


def _refrescar_boton_publicar(ventana, poi_dir) -> None:
    """Reconcilia el botón Publicar con el paquete actual (OCT-3C):
    si hay publicación en curso, sin código guardado, con otra
    investigación, sin package o con package modificado desde el
    guardado, la publicación queda deshabilitada (invalidando el
    guardado previo cuando el contenido ya no corresponde)."""
    if not hasattr(ventana, "btn_publicar_ubiguia"):
        return
    if getattr(ventana, "publicacion_en_curso", False):
        ventana.btn_publicar_ubiguia.config(state="disabled")
        return
    if not getattr(ventana, "poi_codigo_guardado", None):
        ventana.btn_publicar_ubiguia.config(state="disabled")
        return
    if getattr(ventana, "poi_dir_guardado", None) is not None and ventana.poi_dir_guardado != poi_dir:
        _invalidar_publicacion(ventana)
        return
    paquete_actual = adaptador_poi.leer_poi_package(poi_dir)
    if paquete_actual is None:
        _invalidar_publicacion(ventana)
        return
    if _huella_paquete(paquete_actual) != getattr(ventana, "huella_package_guardado", None):
        _invalidar_publicacion(ventana)
        return
    ventana.btn_publicar_ubiguia.config(state="normal")


def _texto_confirmacion_publicacion(codigo: str) -> str:
    return (
        f"POI: {codigo}\n\n"
        "Esta acción publica TODO el árbol del POI en UBIGUIA "
        "(obras, elementos, subelementos, contenidos turísticos, juegos "
        "y determinados SABER_MAS relacionados), incluso otros contenidos "
        "en borrador que puedan existir en UBIGUIA para este POI.\n\n"
        "¿Publicar en UBIGUIA?"
    )


def _formatear_resultado_publicacion(resultado) -> str:
    if resultado.ya_estaba_publicado:
        encabezado = f"El POI '{resultado.poi_codigo}' ya estaba publicado (no hubo cambios)."
    else:
        encabezado = f"POI '{resultado.poi_codigo}' publicado correctamente."
    if resultado.entidades_publicadas_por_tipo:
        detalle_tipos = ", ".join(f"{tipo}: {cantidad}" for tipo, cantidad in sorted(resultado.entidades_publicadas_por_tipo.items()))
    else:
        detalle_tipos = "(sin detalle por tipo)"
    return (
        f"{encabezado}\n\n"
        f"Entidades publicadas: {detalle_tipos}\n"
        f"Contenidos publicados: {resultado.contenidos_publicados}\n"
        f"Juegos publicados: {resultado.juegos_publicados}"
    )


def _formatear_errores_legibles(errores) -> str:
    if not errores:
        return "(UBIGUIA no envió detalle de errores.)"
    lineas = []
    for error in errores:
        lineas.append(f"- {error.mensaje_legible()}\n  (código técnico: {error.code}, ruta: {error.path})")
    return "\n".join(lineas)


def _resumen_para_confirmacion(paquete: dict) -> str:
    """Sección 8 del incremento: resumen simple, sin IDs de PostgreSQL,
    antes de pedir confirmación humana para guardar."""
    principal = sum(1 for c in paquete.get("contenidos", []) if c.get("tipo") == "PRINCIPAL")
    saber_mas = sum(1 for c in paquete.get("contenidos", []) if c.get("tipo") == "SABER_MAS")
    juegos = len(paquete.get("juegos_observacion", []))
    fuentes = len(paquete.get("fuentes", []))
    afirmaciones = len(paquete.get("afirmaciones", []))
    return (
        f"POI:\n{paquete['poi']['nombre']}\n\n"
        f"Contenido:\n{principal} Principal\n{saber_mas} Saber Más\n{juegos} juegos\n\n"
        f"Conocimiento:\n{fuentes} fuentes\n{afirmaciones} afirmaciones"
    )


def _leer_package_o_avisar(poi_dir) -> dict | None:
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        messagebox.showwarning("Sin POI_PACKAGE", "Esta investigación todavía no produjo poi_package.json.")
    return paquete


def _bloqueado_por_validacion_local(ventana, paquete: dict) -> bool:
    """Sección 6: si hay errores de validación LOCAL, no se llama a
    UBIGUIA -- ni para validar ni para guardar."""
    problemas = validar_poi_package(paquete)
    if not tiene_errores(problemas):
        return False
    ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_ERROR)
    detalle = "\n".join(f"- {p.mensaje}" for p in problemas if p.nivel == "ERROR")
    messagebox.showerror(
        "Errores de validación local",
        f"Hay errores de validación local -- no se llamó a UBIGUIA:\n\n{detalle}",
    )
    return True


def _validar_en_ubiguia(parent, ventana, poi_dir):
    paquete = _leer_package_o_avisar(poi_dir)
    if paquete is None:
        return
    if _bloqueado_por_validacion_local(ventana, paquete):
        return

    ventana.btn_validar_ubiguia.config(state="disabled")
    ventana.btn_guardar_ubiguia.config(state="disabled")
    if hasattr(ventana, "btn_publicar_ubiguia"):
        ventana.btn_publicar_ubiguia.config(state="disabled")
    ventana_progreso, _ = _abrir_ventana_progreso_fases(parent, "Validando en UBIGUIA...")

    resultado = {}

    def trabajar():
        try:
            cliente = crear_cliente_desde_env()
            resultado["datos"] = cliente.validar_poi_package(paquete)
        except (ErrorConfiguracionUbiguia, ErrorClienteUbiguia) as exc:
            resultado["error"] = exc

    hilo = threading.Thread(target=trabajar, daemon=True)
    hilo.start()

    def verificar():
        if hilo.is_alive():
            parent.after(150, verificar)
            return

        ventana_progreso.destroy()
        ventana.btn_validar_ubiguia.config(state="normal")
        ventana.btn_guardar_ubiguia.config(state="normal")
        _refrescar_boton_publicar(ventana, poi_dir)

        if "error" in resultado:
            ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_ERROR)
            messagebox.showerror("Error al validar en UBIGUIA", str(resultado["error"]))
            return

        datos = resultado["datos"]
        if not datos.success:
            ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_ERROR)
            messagebox.showerror("UBIGUIA rechazó el package", _formatear_errores_legibles(datos.errors))
            return

        ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_VALIDADO)
        messagebox.showinfo(
            "Validación OK",
            "UBIGUIA validó el package correctamente (no se persistió nada -- es una prueba).\n\n"
            f"Se crearían: {datos.created}\nSe actualizarían: {datos.updated}\nSe reutilizarían: {datos.reused}",
        )

    parent.after(150, verificar)


def _guardar_en_ubiguia(parent, ventana, poi_dir):
    paquete = _leer_package_o_avisar(poi_dir)
    if paquete is None:
        return
    if _bloqueado_por_validacion_local(ventana, paquete):
        return

    continuar = messagebox.askyesno(
        "Confirmar guardado en UBIGUIA", _resumen_para_confirmacion(paquete) + "\n\n¿Guardar en UBIGUIA?"
    )
    if not continuar:
        return

    ventana.btn_validar_ubiguia.config(state="disabled")
    ventana.btn_guardar_ubiguia.config(state="disabled")
    if hasattr(ventana, "btn_publicar_ubiguia"):
        ventana.btn_publicar_ubiguia.config(state="disabled")
    ventana_progreso, _ = _abrir_ventana_progreso_fases(parent, "Guardando en UBIGUIA...")

    resultado = {}

    def trabajar():
        try:
            cliente = crear_cliente_desde_env()
            # Sección 7: validación remota antes del guardado real.
            validacion = cliente.validar_poi_package(paquete)
            if not validacion.success:
                resultado["rechazado"] = validacion
                return
            resultado["datos"] = cliente.guardar_poi_package(paquete)
        except (ErrorConfiguracionUbiguia, ErrorClienteUbiguia) as exc:
            resultado["error"] = exc

    hilo = threading.Thread(target=trabajar, daemon=True)
    hilo.start()

    def verificar():
        if hilo.is_alive():
            parent.after(150, verificar)
            return

        ventana_progreso.destroy()
        ventana.btn_validar_ubiguia.config(state="normal")
        ventana.btn_guardar_ubiguia.config(state="normal")

        if "error" in resultado:
            ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_ERROR)
            _refrescar_boton_publicar(ventana, poi_dir)
            messagebox.showerror("Error al guardar en UBIGUIA", str(resultado["error"]))
            return

        if "rechazado" in resultado:
            ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_ERROR)
            _refrescar_boton_publicar(ventana, poi_dir)
            messagebox.showerror("UBIGUIA rechazó el package", _formatear_errores_legibles(resultado["rechazado"].errors))
            return

        datos = resultado["datos"]
        if not datos.success:
            ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_ERROR)
            _refrescar_boton_publicar(ventana, poi_dir)
            messagebox.showerror("UBIGUIA rechazó el package", _formatear_errores_legibles(datos.errors))
            return

        ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_GUARDADO)
        # OCT-3C: habilitar Publicar solo con el poi_codigo confirmado
        # por el backend y la huella del package recién guardado. Sin
        # código confirmado no hay publicación posible.
        if datos.poi_codigo:
            ventana.poi_codigo_guardado = datos.poi_codigo
            ventana.huella_package_guardado = _huella_paquete(paquete)
            ventana.poi_dir_guardado = poi_dir
            if hasattr(ventana, "btn_publicar_ubiguia"):
                ventana.btn_publicar_ubiguia.config(state="normal")
        else:
            _invalidar_publicacion(ventana)
        messagebox.showinfo(
            "Guardado correctamente",
            f"Creados: {datos.created}\nActualizados: {datos.updated}\nReutilizados: {datos.reused}\n\n"
            "El contenido queda en estados editoriales seguros -- esto NO publica nada en la App.",
        )

    parent.after(150, verificar)


def _publicar_en_ubiguia(parent, ventana, poi_dir):
    """OCT-3C: acción "Publicar en UBIGUIA", separada de Validar y
    Guardar. Solo tras un guardado exitoso (usa el `poi_codigo`
    confirmado por el backend, nunca uno supuesto). Pide confirmación
    explícita advirtiendo que afecta a todo el árbol del POI, corre en
    segundo plano e impide el doble envío. Nunca se llama
    automáticamente desde validar/guardar/investigar."""
    if getattr(ventana, "publicacion_en_curso", False):
        return

    codigo = getattr(ventana, "poi_codigo_guardado", None)
    if not codigo:
        messagebox.showwarning(
            "Sin guardado previo",
            "Primero guarde el POI en UBIGUIA.\n\nLa publicación solo se habilita después de un guardado exitoso.",
        )
        return

    if getattr(ventana, "poi_dir_guardado", None) is not None and ventana.poi_dir_guardado != poi_dir:
        _invalidar_publicacion(ventana)
        messagebox.showwarning(
            "Investigación cambiada",
            "Cambió la investigación después del guardado.\n\nVuelva a guardar antes de publicar.",
        )
        return

    paquete_actual = _leer_package_o_avisar(poi_dir)
    if paquete_actual is None:
        return
    if _huella_paquete(paquete_actual) != getattr(ventana, "huella_package_guardado", None):
        _invalidar_publicacion(ventana)
        messagebox.showwarning(
            "Paquete modificado",
            "El paquete cambió después del guardado.\n\nVuelva a guardar antes de publicar.",
        )
        return

    continuar = messagebox.askyesno("Confirmar publicación en UBIGUIA", _texto_confirmacion_publicacion(codigo))
    if not continuar:
        return

    codigo_confirmado = codigo
    ventana.publicacion_en_curso = True
    ventana.btn_validar_ubiguia.config(state="disabled")
    ventana.btn_guardar_ubiguia.config(state="disabled")
    ventana.btn_publicar_ubiguia.config(state="disabled")
    ventana_progreso, _ = _abrir_ventana_progreso_fases(parent, "Publicando en UBIGUIA...")

    resultado = {}

    def trabajar():
        try:
            cliente = crear_cliente_desde_env()
            resultado["datos"] = cliente.publicar_poi(codigo_confirmado)
        except (ErrorConfiguracionUbiguia, ErrorClienteUbiguia) as exc:
            resultado["error"] = exc

    hilo = threading.Thread(target=trabajar, daemon=True)
    hilo.start()

    def verificar():
        if hilo.is_alive():
            parent.after(150, verificar)
            return

        ventana_progreso.destroy()
        ventana.publicacion_en_curso = False
        ventana.btn_validar_ubiguia.config(state="normal")
        ventana.btn_guardar_ubiguia.config(state="normal")
        _refrescar_boton_publicar(ventana, poi_dir)

        if "error" in resultado:
            ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_ERROR)
            messagebox.showerror("Error al publicar en UBIGUIA", str(resultado["error"]))
            return

        datos = resultado["datos"]
        ventana.estado_ubiguia_var.set(ESTADO_UBIGUIA_PUBLICADO)
        messagebox.showinfo("Publicación completa", _formatear_resultado_publicacion(datos))

    parent.after(150, verificar)


def _agregar_pestana_resumen(notebook, carpeta_research):
    pestana = ttk.Frame(notebook, padding=16)
    notebook.add(pestana, text="Resumen")

    datos = estados.leer_estado(carpeta_research)
    if datos is None:
        ttk.Label(pestana, text=f"No se pudo leer {estados.NOMBRE_ARCHIVO_ESTADO}.").pack(anchor="w")
        return None

    filas = (
        ("Estado actual", datos.get("state", "")),
        ("Fecha de creación", datos.get("created_at", "")),
        ("Última actualización", datos.get("updated_at", "")),
        ("Proveedor utilizado", datos.get("provider", "")),
        ("Modelo", datos.get("model", "")),
        ("Cantidad de fuentes", str(len(datos.get("sources") or []))),
        ("Cantidad de contradicciones", str(len(datos.get("contradictions_detected") or []))),
    )
    for fila, (etiqueta, valor) in enumerate(filas):
        ttk.Label(pestana, text=f"{etiqueta}:", font=("Arial", 10, "bold")).grid(
            row=fila, column=0, sticky="w", padx=(0, 16), pady=4
        )
        ttk.Label(pestana, text=valor).grid(row=fila, column=1, sticky="w", pady=4)

    return datos


def _agregar_pestana_solo_lectura(notebook, titulo, ruta):
    pestana = ttk.Frame(notebook)
    notebook.add(pestana, text=titulo)

    texto = ScrolledText(pestana, wrap="word", font=("Arial", 10))
    texto.pack(fill="both", expand=True, padx=8, pady=8)

    if ruta.exists():
        contenido = ruta.read_text(encoding="utf-8")
    else:
        contenido = f"(No se encontró {ruta.name}.)"

    texto.insert("1.0", contenido)
    texto.config(state="disabled")
    return texto


def _refrescar_texto_poi_package(texto, poi_dir):
    """Repuebla el widget de solo lectura con el `poi_package.json`
    actual -- usado tanto al abrir la ventana como después de guardar
    una edición manual (Bloque D) para que esta pestaña no quede
    mostrando una versión vieja."""
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    contenido = (
        "(Esta investigación todavía no produjo poi_package.json.)"
        if paquete is None else json.dumps(paquete, ensure_ascii=False, indent=2)
    )
    texto.config(state="normal")
    texto.delete("1.0", "end")
    texto.insert("1.0", contenido)
    texto.config(state="disabled")


def _agregar_pestana_poi_package(notebook, poi_dir):
    """Pestaña de solo lectura con `poi_package.json` formateado
    (M7.2A sección 19: "ver resultado ... abrir/revisar package").
    Devuelve el widget de texto para inspección directa (mismo patrón
    que `_agregar_pestana_solo_lectura`)."""
    pestana = ttk.Frame(notebook)
    notebook.add(pestana, text="POI_PACKAGE")

    texto = ScrolledText(pestana, wrap="word", font=("Consolas", 9))
    texto.pack(fill="both", expand=True, padx=8, pady=8)
    _refrescar_texto_poi_package(texto, poi_dir)
    return texto


def _refrescar_tabla_validacion(tabla, poi_dir):
    """Repuebla la tabla de validación con el resultado actual --
    mismo motivo que `_refrescar_texto_poi_package`."""
    if tabla is None:
        return
    for fila in tabla.get_children():
        tabla.delete(fila)
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        return
    problemas = validar_poi_package(paquete)
    if not problemas:
        tabla.insert("", "end", values=("OK", "", "", "", "Sin errores ni advertencias detectados localmente."))
    for problema in problemas:
        tabla.insert("", "end", values=(
            problema.nivel, problema.coleccion, problema.codigo or "", problema.campo, problema.mensaje,
        ))


def _agregar_pestana_validacion(notebook, poi_dir):
    """Pestaña de solo lectura con los problemas detectados por la
    validación local básica (M7.2A sección 17). Nunca bloquea nada
    desde acá -- es puramente informativa para la revisión humana."""
    pestana = ttk.Frame(notebook)
    notebook.add(pestana, text="Validación")

    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        ttk.Label(pestana, text="(Esta investigación todavía no produjo poi_package.json.)", padding=16).pack(
            anchor="w"
        )
        return None

    columnas = ("nivel", "coleccion", "codigo", "campo", "mensaje")
    encabezados = {
        "nivel": "Nivel", "coleccion": "Colección", "codigo": "Código", "campo": "Campo", "mensaje": "Mensaje",
    }
    anchos = {"nivel": 90, "coleccion": 100, "codigo": 160, "campo": 120, "mensaje": 340}

    tabla = ttk.Treeview(pestana, columns=columnas, show="headings")
    for columna in columnas:
        tabla.heading(columna, text=encabezados[columna])
        tabla.column(columna, width=anchos[columna], anchor="w")

    scroll = ttk.Scrollbar(pestana, orient="vertical", command=tabla.yview)
    tabla.configure(yscrollcommand=scroll.set)
    tabla.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
    scroll.pack(side="right", fill="y", pady=8)

    _refrescar_tabla_validacion(tabla, poi_dir)
    return tabla


def _mensaje_guardado(resultado: dict, idioma: str) -> tuple[str, bool]:
    """VIS-11: confirmación breve. Devuelve (texto, es_advertencia). El
    detalle técnico completo queda en la pestaña "Validación"."""
    lineas = ["Cambios guardados."]
    afectados = resultado.get("audios_afectados") or []
    if afectados:
        nombre = etiquetas_poi.NOMBRE_IDIOMA.get(idioma, idioma)
        lineas.append(
            f"Audio pendiente de revisión ({nombre}): {', '.join(afectados)}. El texto cambió después de "
            "grabarlo; no se borró ni se regeneró nada."
        )
    pendientes = resultado.get("errores_pendientes") or []
    if pendientes:
        lineas.append(
            f"El POI tiene {len(pendientes)} error(es) pendiente(s) ajenos a esta edición "
            "(no impiden guardar). Detalle en la pestaña «Validación»."
        )
    return "\n\n".join(lineas), bool(afectados)


def _registrar_cambios_pendientes(ventana, nombre: str, funcion) -> None:
    """Cada pestaña editable registra cómo saber si tiene cambios sin
    guardar, para avisar al cerrar la ventana (VIS-09)."""
    if not hasattr(ventana, "comprobadores_cambios"):
        ventana.comprobadores_cambios = []
    ventana.comprobadores_cambios.append((nombre, funcion))


def _agregar_pestana_editar_contenido(notebook, poi_dir, ventana):
    """Edición manual de título/texto de los CONTENIDO por idioma
    (Bloque D; VIS-04/05/06/11/13). Nunca toca otras colecciones ni
    referencias ni traduce automáticamente. Tras guardar refresca las
    pestañas "POI_PACKAGE" y "Validación"."""
    pestana = ttk.Frame(notebook, padding=8)
    notebook.add(pestana, text="Editar contenido")

    contenidos = ediciones_manuales.listar_contenidos_editables(poi_dir)
    if not contenidos:
        mensaje = (
            "(Esta investigación todavía no produjo poi_package.json.)"
            if adaptador_poi.leer_poi_package(poi_dir) is None
            else "(Este poi_package.json todavía no tiene ningún CONTENIDO para editar.)"
        )
        ttk.Label(pestana, text=mensaje).pack(anchor="w")
        return

    nombres = etiquetas_poi.nombres_por_codigo(adaptador_poi.leer_poi_package(poi_dir))
    paned = ttk.PanedWindow(pestana, orient="horizontal")
    paned.pack(fill="both", expand=True)

    izquierda = ttk.Frame(paned)
    paned.add(izquierda, weight=2)
    ttk.Label(izquierda, text="Contenidos (⚠ = audio pendiente de revisión):").pack(anchor="w")
    lista = tk.Listbox(izquierda, exportselection=False, activestyle="none")
    barra_lista = ttk.Scrollbar(izquierda, orient="vertical", command=lista.yview)
    lista.configure(yscrollcommand=barra_lista.set)
    lista.pack(side="left", fill="both", expand=True)
    barra_lista.pack(side="left", fill="y")

    derecha = ttk.Frame(paned, padding=(12, 0, 0, 0))
    paned.add(derecha, weight=3)

    idioma_var = tk.StringVar(value="es")
    fila_idioma = ttk.Frame(derecha)
    fila_idioma.pack(anchor="w", fill="x")
    ttk.Label(fila_idioma, text="Idioma:").pack(side="left")
    for codigo_idioma, nombre_idioma in etiquetas_poi.IDIOMAS:
        ttk.Radiobutton(fila_idioma, text=nombre_idioma, value=codigo_idioma, variable=idioma_var,
                        command=lambda: _cambiar_idioma()).pack(side="left", padx=(8, 0))

    info_var = tk.StringVar()
    ttk.Label(derecha, textvariable=info_var, foreground="#555").pack(anchor="w", pady=(6, 0))

    ttk.Label(derecha, text="Título (opcional):").pack(anchor="w", pady=(8, 0))
    titulo_var = tk.StringVar()
    ttk.Entry(derecha, textvariable=titulo_var).pack(fill="x")

    ttk.Label(derecha, text="Texto:").pack(anchor="w", pady=(8, 0))
    # Botones y avisos se anclan abajo antes del texto: el campo de
    # texto se achica, los botones nunca quedan ocultos (VIS-13).
    botones = ttk.Frame(derecha)
    botones.pack(side="bottom", fill="x", pady=(8, 0))
    aviso_var = tk.StringVar()
    lbl_aviso = ttk.Label(derecha, textvariable=aviso_var, foreground="#a00", justify="left")
    lbl_aviso.pack(side="bottom", anchor="w", pady=(8, 0))
    ventanas.ajustar_texto_al_ancho(derecha, [lbl_aviso])
    texto_widget = ScrolledText(derecha, wrap="word", height=10, font=("Arial", 10), undo=True)
    texto_widget.pack(fill="both", expand=True)

    estado = {"contenidos": contenidos, "codigo_actual": None, "base": None}

    def _texto_de(c: dict) -> str:
        pendiente = any(c.get("audios_pendientes_por_idioma", {}).values()) or c["tiene_aviso_audio"]
        idiomas = " ".join(i.upper() for i in ediciones_manuales.IDIOMAS_CONTENIDO if (c["textos"].get(i) or "").strip())
        etiqueta = etiquetas_poi.etiqueta_contenido(
            {"titulo": c["titulos"] or None, "texto": c["textos"], "tipo": c["tipo"], "entidad_ref": c["entidad_ref"]},
            nombres,
        )
        return f"{'⚠ ' if pendiente else ''}{etiqueta}  [{idiomas}]"

    def _actual() -> dict | None:
        return next((x for x in estado["contenidos"] if x["codigo"] == estado["codigo_actual"]), None)

    def _snapshot():
        return (titulo_var.get(), texto_widget.get("1.0", "end-1c"))

    def hay_cambios() -> bool:
        return estado["base"] is not None and _snapshot() != estado["base"]

    def _refrescar_lista(seleccionar_codigo: str | None = None):
        lista.delete(0, tk.END)
        for c in estado["contenidos"]:
            lista.insert(tk.END, _texto_de(c))
        if seleccionar_codigo:
            for indice, c in enumerate(estado["contenidos"]):
                if c["codigo"] == seleccionar_codigo:
                    lista.selection_clear(0, tk.END)
                    lista.selection_set(indice)
                    lista.activate(indice)
                    _cargar(indice)
                    break

    def _actualizar_aviso_y_botones(c: dict):
        idioma = estado["idioma_cargado"]
        nombre_idioma = etiquetas_poi.NOMBRE_IDIOMA[idioma]
        audios = c["audios_por_idioma"].get(idioma, [])
        pendientes = c["audios_pendientes_por_idioma"].get(idioma, [])
        if pendientes:
            aviso_var.set(f"⚠ Audio en {nombre_idioma} pendiente de revisión ({', '.join(pendientes)}): el texto cambió "
                          "después de grabarlo. Nunca se borra ni se regenera automáticamente.")
        elif audios:
            aviso_var.set(f"Audio en {nombre_idioma}: {', '.join(audios)}. Si editás este texto, quedará pendiente de revisión.")
        elif idioma != "es" and not (c["textos"].get(idioma) or "").strip():
            aviso_var.set(f"Sin texto en {nombre_idioma} todavía. El Editor no traduce automáticamente.")
        else:
            aviso_var.set("")
        ventana.btn_marcar_audio_revisado.config(state="normal" if pendientes else "disabled")

    def _cargar(indice: int):
        c = estado["contenidos"][indice]
        estado["codigo_actual"] = c["codigo"]
        idioma = estado["idioma_cargado"]
        tipo = etiquetas_poi.TIPO_CONTENIDO.get(c["tipo"], c["tipo"])
        info_var.set(f"{tipo} — {nombres.get(c['entidad_ref'], c['entidad_ref'])}   (código: {c['codigo']})")
        titulo_var.set(c["titulos"].get(idioma, ""))
        texto_widget.delete("1.0", "end")
        texto_widget.insert("1.0", c["textos"].get(idioma, ""))
        texto_widget.edit_reset()
        estado["base"] = _snapshot()
        _actualizar_aviso_y_botones(c)

    def _confirmar_descartar() -> bool:
        if not hay_cambios():
            return True
        r = messagebox.askyesnocancel(
            "Cambios sin guardar", "El contenido actual tiene cambios sin guardar.\n\n¿Guardarlos antes de continuar?",
            parent=ventana,
        )
        if r is None:
            return False
        return guardar() if r else True

    def seleccionar_por_codigo(codigo: str):
        """Selecciona y carga un contenido por `codigo` -- expuesto en
        `ventana.seleccionar_contenido_editar` para pruebas
        automatizadas (evita depender de `event_generate`, que no
        dispara `<<ListboxSelect>>` de forma confiable en una ventana
        `withdraw()`eada sin mainloop corriendo)."""
        for indice, c in enumerate(estado["contenidos"]):
            if c["codigo"] == codigo:
                lista.selection_clear(0, tk.END)
                lista.selection_set(indice)
                lista.activate(indice)
                _cargar(indice)
                return
        raise ValueError(f"No existe ningún contenido con codigo={codigo!r} en la lista.")

    def _marcar_en_lista(codigo: str):
        """Vuelve a resaltar `codigo` en la lista SIN recargar el
        formulario (conserva las modificaciones pendientes)."""
        for indice, c in enumerate(estado["contenidos"]):
            if c["codigo"] == codigo:
                lista.selection_clear(0, tk.END)
                lista.selection_set(indice)
                lista.activate(indice)
                return

    def _on_select(event=None):
        seleccion = lista.curselection()
        if not seleccion or estado["contenidos"][seleccion[0]]["codigo"] == estado["codigo_actual"]:
            return
        destino = estado["contenidos"][seleccion[0]]["codigo"]
        if not _confirmar_descartar():  # Cancelar o fallo al guardar: se queda en el contenido actual
            _marcar_en_lista(estado["codigo_actual"])
            return
        seleccionar_por_codigo(destino)

    lista.bind("<<ListboxSelect>>", _on_select)

    def _cambiar_idioma():
        """El radiobutton ya cambió `idioma_var` al idioma SOLICITADO; el
        formulario sigue perteneciendo a `estado["idioma_cargado"]`. Los
        cambios pendientes se guardan (Sí) solo en el idioma cargado."""
        solicitado = idioma_var.get()
        origen = estado["idioma_cargado"]
        if solicitado == origen:
            return
        idioma_var.set(origen)  # mientras se decide, el selector refleja lo cargado
        if not _confirmar_descartar():  # Cancelar o fallo al guardar
            return
        estado["idioma_cargado"] = solicitado
        idioma_var.set(solicitado)
        c = _actual()
        if c is not None:
            _cargar(estado["contenidos"].index(c))

    def guardar() -> bool:
        if estado["codigo_actual"] is None:
            messagebox.showwarning("Atención", "Seleccioná un contenido de la lista.", parent=ventana)
            return False
        # Siempre el idioma CARGADO en el formulario, nunca el valor actual del
        # selector (al hacer clic, el radiobutton ya cambió al idioma pedido).
        idioma = estado["idioma_cargado"]
        nuevo_texto = texto_widget.get("1.0", "end-1c")
        if not nuevo_texto.strip():
            if idioma == "es":
                messagebox.showwarning("Atención", "El texto en español no puede quedar vacío.", parent=ventana)
                return False
            c = _actual()
            if (c["textos"].get(idioma) or "").strip() and not messagebox.askyesno(
                "Eliminar traducción",
                f"¿Eliminar el texto en {etiquetas_poi.NOMBRE_IDIOMA[idioma]} de este contenido? "
                "Los demás idiomas no se modifican.",
                parent=ventana,
            ):
                return False
        try:
            resultado = ediciones_manuales.aplicar_edicion_contenido(
                poi_dir, estado["codigo_actual"], titulo=titulo_var.get(), texto=nuevo_texto, idioma=idioma,
            )
        except ediciones_manuales.ErrorEdicionManual as exc:
            messagebox.showerror("No se guardó", str(exc), parent=ventana)
            return False

        estado["contenidos"] = ediciones_manuales.listar_contenidos_editables(poi_dir)
        _refrescar_lista(seleccionar_codigo=estado["codigo_actual"])
        _refrescar_texto_poi_package(ventana.texto_poi_package, poi_dir)
        _refrescar_tabla_validacion(ventana.tabla_validacion, poi_dir)
        texto, advertencia = _mensaje_guardado(resultado, idioma)
        (messagebox.showwarning if advertencia else messagebox.showinfo)(
            "Guardado — revisar audio" if advertencia else "Listo", texto, parent=ventana)
        return True

    def descartar():
        c = _actual()
        if c is not None and hay_cambios():
            _cargar(estado["contenidos"].index(c))

    def marcar_audio_revisado():
        c = _actual()
        if c is None:
            return
        pendientes = c["audios_pendientes_por_idioma"].get(estado["idioma_cargado"], [])
        if not pendientes:
            return
        for codigo_audio in pendientes:
            ediciones_manuales.marcar_audio_revisado(poi_dir, codigo_audio)
        estado["contenidos"] = ediciones_manuales.listar_contenidos_editables(poi_dir)
        _refrescar_lista(seleccionar_codigo=estado["codigo_actual"])

    ventana.btn_guardar_contenido = ttk.Button(botones, text="Guardar cambios", command=guardar)
    ventana.btn_guardar_contenido.pack(side="left", padx=(0, 6))
    ttk.Button(botones, text="Descartar cambios", command=descartar).pack(side="left", padx=(0, 6))
    ventana.btn_marcar_audio_revisado = ttk.Button(
        botones, text="Marcar audio como revisado", command=marcar_audio_revisado
    )
    ventana.btn_marcar_audio_revisado.pack(side="left")

    # Expuestos para pruebas automatizadas (mismo criterio que
    # `ventana.texto_poi_package`/`ventana.tabla_validacion`).
    ventana.lista_editar_contenido = lista
    ventana.titulo_editar_contenido_var = titulo_var
    ventana.texto_editar_contenido = texto_widget
    ventana.seleccionar_contenido_editar = seleccionar_por_codigo
    ventana.idioma_editar_contenido_var = idioma_var
    ventana.cambiar_idioma_editar_contenido = lambda i: (idioma_var.set(i), _cambiar_idioma())
    ventana.al_seleccionar_contenido = _on_select  # simula el clic del usuario en la lista
    ventana.descartar_editar_contenido = descartar
    ventana.hay_cambios_editar_contenido = hay_cambios
    _registrar_cambios_pendientes(ventana, "Editar contenido", hay_cambios)
    ventanas.ubicar_separador(paned, ventana, 0.38)

    estado["idioma_cargado"] = "es"
    _refrescar_lista(seleccionar_codigo=contenidos[0]["codigo"])


_ETIQUETAS_COLECCION_ENTIDAD = {
    "obras": "Obras", "elementos": "Elementos", "subelementos": "Subelementos", "personas": "Personas",
    "simbolos": "Símbolos", "historias": "Historias", "acontecimientos": "Acontecimientos",
}
_ETIQUETAS_CAMPO = {
    "nombre": "Nombre:", "titulo": "Título:", "observable": "Observable a simple vista",
    "nombre_alternativo": "Nombre alternativo:", "resumen_identificacion": "Resumen de identificación:",
    "descripcion_general": "Descripción general:", "resumen": "Resumen:", "descripcion_breve": "Descripción breve:",
}
_CAMPOS_LARGOS = {"resumen_identificacion", "descripcion_general", "resumen", "descripcion_breve"}


def _agregar_pestana_editar_entidades(notebook, poi_dir, ventana):
    """Edición de entidades (Bloque D2; VIS-04/06/12/13): atributos de
    texto/booleanos de todas las colecciones editables, creación manual
    controlada (obras, elementos, personas, símbolos) y eliminación solo
    sin referencias. Nunca modifica códigos ni `*_ref` existentes (ver
    `ediciones_manuales`)."""
    pestana = ttk.Frame(notebook, padding=8)
    notebook.add(pestana, text="Editar entidades")

    if adaptador_poi.leer_poi_package(poi_dir) is None:
        ttk.Label(pestana, text="(Esta investigación todavía no produjo poi_package.json.)").pack(anchor="w")
        return

    def _conteos():
        return {c: len(ediciones_manuales.listar_entidades_editables(poi_dir, c)) for c in _ETIQUETAS_COLECCION_ENTIDAD}

    conteos = _conteos()
    colecciones = [c for c in _ETIQUETAS_COLECCION_ENTIDAD
                   if conteos[c] or c in ediciones_manuales.CREACION_POR_COLECCION]
    inicial = next((c for c in colecciones if conteos[c]), colecciones[0])

    arriba = ttk.Frame(pestana)
    arriba.pack(fill="x", pady=(0, 8))
    ttk.Label(arriba, text="Colección:").pack(side="left")
    coleccion_var = tk.StringVar(value=inicial)
    combo_coleccion = ttk.Combobox(arriba, state="readonly", width=28)
    combo_coleccion.pack(side="left", padx=(8, 0))

    def _etiquetas_colecciones():
        conteos.update(_conteos())
        return [f"{_ETIQUETAS_COLECCION_ENTIDAD[c]} ({conteos[c]})" for c in colecciones]

    paned = ttk.PanedWindow(pestana, orient="horizontal")
    paned.pack(fill="both", expand=True)
    izquierda = ttk.Frame(paned)
    paned.add(izquierda, weight=2)
    lista = tk.Listbox(izquierda, exportselection=False, activestyle="none")
    barra = ttk.Scrollbar(izquierda, orient="vertical", command=lista.yview)
    lista.configure(yscrollcommand=barra.set)
    lista.pack(side="left", fill="both", expand=True)
    barra.pack(side="left", fill="y")

    derecha = ttk.Frame(paned, padding=(12, 0, 0, 0))
    paned.add(derecha, weight=3)
    botones = ventanas.botonera(derecha, [
        [("Guardar cambios", lambda: guardar()), ("Descartar cambios", lambda: descartar())],
        [("Nueva entidad…", lambda: nueva()), ("Eliminar entidad…", lambda: eliminar())],
    ])
    botones.pack(side="bottom", anchor="w", pady=(8, 0))
    codigo_var = tk.StringVar()
    ttk.Label(derecha, textvariable=codigo_var, foreground="#555").pack(anchor="w")
    marco = ventanas.MarcoDesplazable(derecha)
    marco.pack(fill="both", expand=True, pady=(6, 0))

    nombre_var = tk.StringVar()
    observable_var = tk.BooleanVar()
    alternativo_var = tk.StringVar()
    estado = {"entidades": [], "codigo_actual": None, "base": None, "campos": {}}

    def _campo_nombre():
        return ediciones_manuales.CAMPO_NOMBRE.get(coleccion_var.get(), "nombre")

    def _construir_formulario():
        for hijo in marco.interior.winfo_children():
            hijo.destroy()
        estado["campos"] = {}
        for campo in ediciones_manuales.CAMPOS_EDITABLES_POR_COLECCION[coleccion_var.get()]:
            if campo == "observable":
                w = ttk.Checkbutton(marco.interior, text=_ETIQUETAS_CAMPO[campo], variable=observable_var)
                w.pack(anchor="w", pady=(8, 0))
                estado["campos"][campo] = ("bool", observable_var)
                continue
            ttk.Label(marco.interior, text=_ETIQUETAS_CAMPO.get(campo, campo)).pack(anchor="w", pady=(8, 0))
            if campo in _CAMPOS_LARGOS:
                w = ScrolledText(marco.interior, wrap="word", height=6, font=("Arial", 10), undo=True)
                w.pack(fill="x")
                estado["campos"][campo] = ("texto", w)
                if campo == "resumen_identificacion":
                    ventana.resumen_editar_entidad = w
            else:
                var = nombre_var if campo == _campo_nombre() else (alternativo_var if campo == "nombre_alternativo" else tk.StringVar())
                ttk.Entry(marco.interior, textvariable=var).pack(fill="x")
                estado["campos"][campo] = ("var", var)

    def _valores() -> dict:
        valores = {}
        for campo, (clase, w) in estado["campos"].items():
            valores[campo] = w.get("1.0", "end-1c") if clase == "texto" else w.get()
        return valores

    def hay_cambios() -> bool:
        return estado["base"] is not None and _valores() != estado["base"]

    def _cargar(indice: int):
        e = estado["entidades"][indice]
        estado["codigo_actual"] = e["codigo"]
        codigo_var.set(f"{_ETIQUETAS_COLECCION_ENTIDAD[coleccion_var.get()][:-1]} — código: {e['codigo']}")
        for campo, (clase, w) in estado["campos"].items():
            valor = e.get(campo)
            if clase == "bool":
                w.set(bool(valor))
            elif clase == "texto":
                w.delete("1.0", "end")
                w.insert("1.0", valor or "")
            else:
                w.set(valor or "")
        estado["base"] = _valores()
        botones.botones["Eliminar entidad…"].config(state="normal")

    def _sin_seleccion():
        estado.update(codigo_actual=None, base=None)
        codigo_var.set("(sin entidades en esta colección)")
        botones.botones["Eliminar entidad…"].config(state="disabled")

    def _refrescar_lista(seleccionar_codigo: str | None = None):
        estado["entidades"] = ediciones_manuales.listar_entidades_editables(poi_dir, coleccion_var.get())
        lista.delete(0, tk.END)
        for e in estado["entidades"]:
            lista.insert(tk.END, e.get(_campo_nombre()) or "(sin nombre)")
        combo_coleccion["values"] = _etiquetas_colecciones()
        combo_coleccion.current(colecciones.index(coleccion_var.get()))
        botones.botones["Nueva entidad…"].config(
            state="normal" if coleccion_var.get() in ediciones_manuales.CREACION_POR_COLECCION else "disabled")
        objetivo = next((i for i, e in enumerate(estado["entidades"]) if e["codigo"] == seleccionar_codigo), 0)
        if estado["entidades"]:
            lista.selection_clear(0, tk.END)
            lista.selection_set(objetivo)
            lista.activate(objetivo)
            _cargar(objetivo)
        else:
            _sin_seleccion()

    def _confirmar_descartar() -> bool:
        if not hay_cambios():
            return True
        r = messagebox.askyesnocancel(
            "Cambios sin guardar", "La entidad actual tiene cambios sin guardar.\n\n¿Guardarlos antes de continuar?",
            parent=ventana,
        )
        if r is None:
            return False
        return guardar() if r else True

    def seleccionar_por_codigo(codigo: str):
        """Expuesto para pruebas automatizadas (mismo motivo que
        `seleccionar_contenido_editar` en la pestaña de contenido)."""
        for indice, e in enumerate(estado["entidades"]):
            if e["codigo"] == codigo:
                lista.selection_clear(0, tk.END)
                lista.selection_set(indice)
                lista.activate(indice)
                _cargar(indice)
                return
        raise ValueError(f"No existe ningún elemento con codigo={codigo!r} en la lista actual.")

    def _on_select(event=None):
        seleccion = lista.curselection()
        if not seleccion or estado["entidades"][seleccion[0]]["codigo"] == estado["codigo_actual"]:
            return
        destino = estado["entidades"][seleccion[0]]["codigo"]
        if not _confirmar_descartar():
            # Cancelar o fallo al guardar: solo se vuelve a resaltar la
            # entidad actual; recargarla descartaría las modificaciones.
            actual = next(i for i, e in enumerate(estado["entidades"]) if e["codigo"] == estado["codigo_actual"])
            lista.selection_clear(0, tk.END)
            lista.selection_set(actual)
            lista.activate(actual)
            return
        seleccionar_por_codigo(destino)

    lista.bind("<<ListboxSelect>>", _on_select)

    def _cambiar_coleccion(nueva: str | None = None):
        nueva = nueva or colecciones[combo_coleccion.current()]
        if nueva == coleccion_var.get() and estado["campos"]:
            return
        if not _confirmar_descartar():
            combo_coleccion.current(colecciones.index(coleccion_var.get()))
            return
        coleccion_var.set(nueva)
        _construir_formulario()
        _refrescar_lista()

    combo_coleccion.bind("<<ComboboxSelected>>", lambda e: _cambiar_coleccion())

    def guardar() -> bool:
        if estado["codigo_actual"] is None:
            messagebox.showwarning("Atención", "Seleccioná un elemento de la lista.", parent=ventana)
            return False
        try:
            resultado = ediciones_manuales.aplicar_edicion_entidad(
                poi_dir, coleccion_var.get(), estado["codigo_actual"], **_valores(),
            )
        except ediciones_manuales.ErrorEdicionManual as exc:
            messagebox.showerror("No se guardó", str(exc), parent=ventana)
            return False
        _refrescar_lista(seleccionar_codigo=estado["codigo_actual"])
        _refrescar_texto_poi_package(ventana.texto_poi_package, poi_dir)
        _refrescar_tabla_validacion(ventana.tabla_validacion, poi_dir)
        texto, _ = _mensaje_guardado(resultado or {}, "es")
        messagebox.showinfo("Listo", texto, parent=ventana)
        return True

    def descartar():
        indice = next((i for i, e in enumerate(estado["entidades"]) if e["codigo"] == estado["codigo_actual"]), None)
        if indice is not None:
            _cargar(indice)

    def nueva():
        coleccion = coleccion_var.get()
        opciones = ediciones_manuales.opciones_creacion(poi_dir, coleccion)
        if opciones is None or not _confirmar_descartar():
            return
        if opciones["campo_ref"] and not opciones["referencias"]:
            messagebox.showwarning("Nueva entidad", "Primero tiene que existir la entidad a la que pertenece.", parent=ventana)
            return
        datos = _dialogo_nueva_entidad(ventana, _ETIQUETAS_COLECCION_ENTIDAD[coleccion], opciones,
                                       con_observable=(coleccion == "elementos"))
        if datos is None:
            return
        try:
            codigo = ediciones_manuales.crear_entidad(poi_dir, coleccion, **datos)
        except ediciones_manuales.ErrorEdicionManual as exc:
            messagebox.showerror("No se creó", str(exc), parent=ventana)
            return
        _refrescar_lista(seleccionar_codigo=codigo)
        _refrescar_texto_poi_package(ventana.texto_poi_package, poi_dir)
        _refrescar_tabla_validacion(ventana.tabla_validacion, poi_dir)
        messagebox.showinfo("Listo", f"Entidad creada (código: {codigo}).", parent=ventana)

    def eliminar():
        if estado["codigo_actual"] is None:
            return
        coleccion, codigo = coleccion_var.get(), estado["codigo_actual"]
        dependientes = ediciones_manuales.referencias_a(poi_dir, codigo)
        if dependientes:
            messagebox.showerror(
                "No se puede eliminar",
                "Otras partes del POI referencian esta entidad (no hay eliminación en cascada):\n\n- "
                + "\n- ".join(dependientes[:15]) + ("\n…" if len(dependientes) > 15 else ""),
                parent=ventana,
            )
            return
        nombre = nombre_var.get() or codigo
        if not messagebox.askyesno(
            "Eliminar entidad",
            f"¿Eliminar «{nombre}» ({codigo}) de este POI?\n\nNo tiene referencias. Si el POI ya fue importado "
            "en UBIGUIA, allá no se elimina (la importación solo agrega/actualiza).",
            icon="warning", default="no", parent=ventana,
        ):
            return
        try:
            ediciones_manuales.eliminar_entidad(poi_dir, coleccion, codigo)
        except ediciones_manuales.ErrorEdicionManual as exc:
            messagebox.showerror("No se eliminó", str(exc), parent=ventana)
            return
        estado["base"] = None
        _refrescar_lista()
        _refrescar_texto_poi_package(ventana.texto_poi_package, poi_dir)
        _refrescar_tabla_validacion(ventana.tabla_validacion, poi_dir)

    # Expuestos para pruebas automatizadas.
    ventana.coleccion_editar_entidad_var = coleccion_var
    ventana.lista_editar_entidad = lista
    ventana.nombre_editar_entidad_var = nombre_var
    ventana.observable_editar_entidad_var = observable_var
    ventana.alternativo_editar_entidad_var = alternativo_var
    ventana.resumen_editar_entidad = None
    ventana.seleccionar_entidad_editar = seleccionar_por_codigo
    ventana.cambiar_coleccion_editar_entidad = lambda c: _cambiar_coleccion(c)
    ventana.guardar_editar_entidad = guardar
    ventana.descartar_editar_entidad = descartar
    ventana.eliminar_editar_entidad = eliminar
    ventana.al_seleccionar_entidad = _on_select  # simula el clic del usuario en la lista
    ventana.hay_cambios_editar_entidad = hay_cambios
    ventana.campos_editar_entidad = lambda: estado["campos"]
    _registrar_cambios_pendientes(ventana, "Editar entidades", hay_cambios)
    ventanas.ubicar_separador(paned, ventana, 0.35)

    _construir_formulario()
    _refrescar_lista()


def _dialogo_nueva_entidad(ventana, nombre_coleccion: str, opciones: dict, con_observable=False) -> dict | None:
    """Datos mínimos para crear una entidad: nombre, tipo del catálogo y
    entidad a la que pertenece (cuando corresponde)."""
    win = tk.Toplevel(ventana)
    win.title(f"Nueva entidad — {nombre_coleccion}")
    marco = ttk.Frame(win, padding=12)
    marco.pack(fill="both", expand=True)
    marco.columnconfigure(1, weight=1)
    nombre_var, tipo_var, ref_var, obs_var = tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.BooleanVar()
    fila = 0
    ttk.Label(marco, text="Nombre:").grid(row=fila, column=0, sticky="w", pady=3)
    ttk.Entry(marco, textvariable=nombre_var, width=44).grid(row=fila, column=1, sticky="ew", pady=3)
    if opciones["tipos"]:
        fila += 1
        ttk.Label(marco, text="Tipo (catálogo UBIGUIA):").grid(row=fila, column=0, sticky="w", pady=3)
        ttk.Combobox(marco, textvariable=tipo_var, values=opciones["tipos"], state="readonly").grid(
            row=fila, column=1, sticky="ew", pady=3)
    refs = {f"{nombre} ({codigo})": codigo for codigo, nombre in opciones["referencias"]}
    if opciones["campo_ref"]:
        fila += 1
        ttk.Label(marco, text="Pertenece a:").grid(row=fila, column=0, sticky="w", pady=3)
        combo = ttk.Combobox(marco, textvariable=ref_var, values=list(refs), state="readonly")
        combo.grid(row=fila, column=1, sticky="ew", pady=3)
        if len(refs) == 1:
            combo.current(0)
    if con_observable:
        fila += 1
        ttk.Checkbutton(marco, text="Observable a simple vista", variable=obs_var).grid(row=fila, column=1, sticky="w")
    resultado = {"valor": None}

    def aceptar():
        datos = {"nombre": nombre_var.get().strip()}
        if opciones["tipos"]:
            datos["tipo"] = tipo_var.get()
        if opciones["campo_ref"]:
            datos["ref"] = refs.get(ref_var.get())
        if con_observable:
            datos["observable"] = obs_var.get()
        resultado["valor"] = datos
        win.destroy()

    botones = ttk.Frame(marco)
    botones.grid(row=fila + 1, column=0, columnspan=2, pady=(12, 0))
    ttk.Button(botones, text="Crear", command=aceptar).pack(side="left", padx=4)
    ttk.Button(botones, text="Cancelar", command=win.destroy).pack(side="left", padx=4)
    win.bind("<Escape>", lambda e: win.destroy())
    ventanas.preparar_ventana(win, ventana, redimensionable=False, modal=True, minimo=None)
    ventana.wait_window(win)
    return resultado["valor"]


def _agregar_pestana_historial(notebook, carpeta_research):
    pestana = ttk.Frame(notebook)
    notebook.add(pestana, text="Historial")

    columnas = ("fecha", "evento", "actor", "detalle")
    encabezados = {"fecha": "Fecha", "evento": "Evento", "actor": "Actor", "detalle": "Detalle"}
    anchos = {"fecha": 150, "evento": 120, "actor": 80, "detalle": 300}

    tabla = ttk.Treeview(pestana, columns=columnas, show="headings")
    for columna in columnas:
        tabla.heading(columna, text=encabezados[columna])
        tabla.column(columna, width=anchos[columna], anchor="w")

    for evento in estados.leer_historial(carpeta_research):
        tabla.insert(
            "",
            "end",
            values=(
                evento.get("timestamp", ""),
                evento.get("event", ""),
                evento.get("actor", ""),
                _describir_evento(evento),
            ),
        )

    scroll = ttk.Scrollbar(pestana, orient="vertical", command=tabla.yview)
    tabla.configure(yscrollcommand=scroll.set)
    tabla.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
    scroll.pack(side="right", fill="y", pady=8)
    return tabla


def _describir_evento(evento: dict) -> str:
    """Arma una descripción legible de un evento de historial.json sin
    mostrar el JSON crudo, incluyendo cualquier campo extra que traiga
    (por ejemplo, un futuro evento EXPORTED con "zip")."""
    campos_ya_mostrados = {"timestamp", "event", "actor", "from", "to", "detail"}
    partes = []

    if evento.get("event") == "STATE_CHANGE":
        partes.append(f"{evento.get('from', '?')} → {evento.get('to', '?')}")
    if evento.get("detail"):
        partes.append(str(evento["detail"]))
    for clave, valor in evento.items():
        if clave in campos_ya_mostrados:
            continue
        partes.append(f"{clave}: {valor}")

    return " — ".join(partes)
