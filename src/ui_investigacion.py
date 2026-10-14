"""Extensión de UI del Motor de Investigación de UBIGUIA.

Sigue exactamente el mismo patrón de extensión ya usado por
ui_chatgpt.py y status_patch.py: envuelve métodos de EditorUBIGUIA sin
modificar ui_main.py.

Etapa 5: el proveedor a usar lo decide crear_proveedor() (ver
motor_investigacion/proveedor_activo.py) — esta UI ya no instancia
ProveedorInvestigacionSimulado directamente. Sigue sin incluir
observaciones, edición del borrador, descubrimiento, exportación ni un
selector gráfico de proveedor.
"""
import threading
import time
import hashlib
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText

import json

from motor_investigacion import estados
from motor_investigacion import motor
from motor_investigacion.entidades.poi import adaptador as adaptador_poi
from motor_investigacion.motor import ejecutar_investigacion, promover_a_master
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
        main = self.winfo_children()[0]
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

        self.ventana_revision = _abrir_ventana_revision(self, poi_dir)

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
    """Ventana de solo lectura con el resultado completo de una
    investigación. No modal: no usa transient()+grab_set(), así que no
    bloquea la interacción con el resto del Editor mientras está
    abierta.

    Guarda los widgets clave y los datos de cada pestaña como atributos
    de la ventana (notebook, resumen_datos, texto_borrador,
    texto_fuentes, tabla_historial) para que puedan inspeccionarse
    directamente, tanto desde pruebas automatizadas como desde una
    futura extensión de esta misma ventana."""
    carpeta_research = adaptador_poi.ruta_research(poi_dir)

    ventana = tk.Toplevel(parent)
    ventana.title("Investigación del POI")
    ventana.geometry("760x560")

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
    ventana.tabla_historial = _agregar_pestana_historial(notebook, carpeta_research)

    _agregar_barra_ubiguia(parent, ventana, poi_dir)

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


def _agregar_pestana_poi_package(notebook, poi_dir):
    """Pestaña de solo lectura con `poi_package.json` formateado
    (M7.2A sección 19: "ver resultado ... abrir/revisar package").
    Devuelve el widget de texto para inspección directa (mismo patrón
    que `_agregar_pestana_solo_lectura`)."""
    pestana = ttk.Frame(notebook)
    notebook.add(pestana, text="POI_PACKAGE")

    texto = ScrolledText(pestana, wrap="word", font=("Consolas", 9))
    texto.pack(fill="both", expand=True, padx=8, pady=8)

    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None:
        contenido = "(Esta investigación todavía no produjo poi_package.json.)"
    else:
        contenido = json.dumps(paquete, ensure_ascii=False, indent=2)

    texto.insert("1.0", contenido)
    texto.config(state="disabled")
    return texto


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

    problemas = validar_poi_package(paquete)

    columnas = ("nivel", "coleccion", "codigo", "campo", "mensaje")
    encabezados = {
        "nivel": "Nivel", "coleccion": "Colección", "codigo": "Código", "campo": "Campo", "mensaje": "Mensaje",
    }
    anchos = {"nivel": 90, "coleccion": 100, "codigo": 160, "campo": 120, "mensaje": 340}

    tabla = ttk.Treeview(pestana, columns=columnas, show="headings")
    for columna in columnas:
        tabla.heading(columna, text=encabezados[columna])
        tabla.column(columna, width=anchos[columna], anchor="w")

    if not problemas:
        tabla.insert("", "end", values=("OK", "", "", "", "Sin errores ni advertencias detectados localmente."))
    for problema in problemas:
        tabla.insert("", "end", values=(
            problema.nivel, problema.coleccion, problema.codigo or "", problema.campo, problema.mensaje,
        ))

    scroll = ttk.Scrollbar(pestana, orient="vertical", command=tabla.yview)
    tabla.configure(yscrollcommand=scroll.set)
    tabla.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
    scroll.pack(side="right", fill="y", pady=8)
    return tabla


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
