"""Pantalla "Audios POI v1.0" (Tarea 4 del plan de cierre de producción).

Gestiona `_research/audios.json` y lo refleja en `poi_package.json`
(`multimedia.sincronizar_multimedia`). Lógica y reglas en
`motor_investigacion.poi_package.gestion_audios`; acá solo la interfaz.
No genera audios ni llama a ningún servicio externo.
"""
import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import etiquetas_poi
import ventanas
from motor_investigacion.entidades.poi import adaptador as adaptador_poi
from motor_investigacion.poi_package import ediciones_manuales, gestion_audios, multimedia
from motor_investigacion.poi_package import audios as audios_package

ORIGENES = {"HUMANO": "Grabación humana", "EDITOR_TTS": "TTS del Editor", "IA_TTS": "TTS por IA"}
TIPOS = {"GENERAL": "GENERAL — narración principal del contenido", "COMPLEMENTARIO": "COMPLEMENTARIO — audio adicional"}


def abrir_gestor_audios(parent, poi_dir: Path):
    poi_dir = Path(poi_dir)
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    if paquete is None or not paquete.get("contenidos"):
        messagebox.showwarning(
            "Audios POI v1.0",
            "Este POI todavía no tiene contenidos en poi_package.json: los audios se asocian a contenidos.",
            parent=parent,
        )
        return None

    win = tk.Toplevel(parent)
    win.title(f"Audios POI v1.0 — {poi_dir.name}")

    nombres = etiquetas_poi.nombres_por_codigo(paquete)
    contenidos = paquete["contenidos"]
    codigos_contenido = {c["codigo"] for c in contenidos}
    etiqueta_por_codigo = {c["codigo"]: etiquetas_poi.etiqueta_contenido(c, nombres) for c in contenidos}
    codigo_por_etiqueta = {v: k for k, v in etiqueta_por_codigo.items()}
    idioma_por_nombre = {n: c for c, n in etiquetas_poi.IDIOMAS}

    estado = {
        "entradas": gestion_audios.leer_entradas(poi_dir),
        "indice": None,          # índice en entradas (None = audio nuevo sin guardar o nada)
        "nuevo": False,
        "base": None,            # snapshot del formulario al cargar (detección de cambios)
        "huella": ventanas.huella_archivo(audios_package.ruta_manifiesto(poi_dir)),
    }

    paned = ttk.PanedWindow(win, orient="horizontal")
    paned.pack(fill="both", expand=True, padx=8, pady=8)

    # --- Izquierda: lista -------------------------------------------------
    izquierda = ttk.Frame(paned)
    paned.add(izquierda, weight=2)
    ttk.Label(izquierda, text="Audios asociados:").pack(anchor="w")
    columnas = ("contenido", "idioma", "tipo", "estado")
    tabla = ttk.Treeview(izquierda, columns=columnas, show="headings", selectmode="browse", height=18)
    for col, texto, ancho in (("contenido", "Contenido", 240), ("idioma", "Idioma", 62),
                              ("tipo", "Tipo", 96), ("estado", "Estado", 120)):
        tabla.heading(col, text=texto)
        tabla.column(col, width=ancho, anchor="w", stretch=(col == "contenido"))
    barra_tabla = ttk.Scrollbar(izquierda, orient="vertical", command=tabla.yview)
    tabla.configure(yscrollcommand=barra_tabla.set)
    tabla.pack(side="left", fill="both", expand=True)
    barra_tabla.pack(side="left", fill="y")

    # --- Derecha: formulario desplazable ----------------------------------
    derecha = ttk.Frame(paned)
    paned.add(derecha, weight=3)
    marco = ventanas.MarcoDesplazable(derecha)
    marco.pack(fill="both", expand=True)
    form = ttk.Frame(marco.interior, padding=(8, 0))
    form.pack(fill="both", expand=True)
    form.columnconfigure(1, weight=1)

    v = {
        "contenido": tk.StringVar(), "idioma": tk.StringVar(), "tipo": tk.StringVar(value="GENERAL"),
        "orden": tk.StringVar(value="0"), "codigo": tk.StringVar(), "archivo_local": tk.StringVar(),
        "duracion": tk.StringVar(), "origen": tk.StringVar(), "archivo": tk.StringVar(),
    }
    fila = 0

    def _fila(etiqueta, widget, **grid):
        nonlocal fila
        ttk.Label(form, text=etiqueta).grid(row=fila, column=0, sticky="nw", pady=3, padx=(0, 8))
        widget.grid(row=fila, column=1, sticky="ew", pady=3, **grid)
        fila += 1
        return widget

    combo_contenido = _fila("Contenido:", ttk.Combobox(
        form, textvariable=v["contenido"], state="readonly", values=[etiqueta_por_codigo[c["codigo"]] for c in contenidos]))
    combo_idioma = _fila("Idioma:", ttk.Combobox(
        form, textvariable=v["idioma"], state="readonly", values=[n for _, n in etiquetas_poi.IDIOMAS], width=14),
    )
    marco_tipo = ttk.Frame(form)
    for valor, texto in TIPOS.items():
        ttk.Radiobutton(marco_tipo, text=texto, value=valor, variable=v["tipo"],
                        command=lambda: _al_cambiar_tipo()).pack(anchor="w")
    _fila("Tipo de audio:", marco_tipo)
    spin_orden = _fila("Orden:", ttk.Spinbox(form, from_=0, to=99, textvariable=v["orden"], width=6), )
    entry_codigo = _fila("Código:", ttk.Entry(form, textvariable=v["codigo"]))

    marco_mp3 = ttk.Frame(form)
    ttk.Label(marco_mp3, textvariable=v["archivo_local"], foreground="#333", wraplength=380).pack(anchor="w")
    botones_mp3 = ttk.Frame(marco_mp3)
    botones_mp3.pack(anchor="w", pady=(2, 0))
    ttk.Button(botones_mp3, text="Elegir MP3 e incorporar…", command=lambda: elegir_mp3()).pack(side="left")
    btn_reproducir = ttk.Button(botones_mp3, text="Reproducir / abrir", command=lambda: reproducir())
    btn_reproducir.pack(side="left", padx=4)
    _fila("MP3 local:", marco_mp3)

    marco_dur = ttk.Frame(form)
    ttk.Entry(marco_dur, textvariable=v["duracion"], width=8).pack(side="left")
    ttk.Label(marco_dur, text="segundos").pack(side="left", padx=(4, 8))
    ttk.Button(marco_dur, text="Medir duración real", command=lambda: medir()).pack(side="left")
    _fila("Duración:", marco_dur)
    duracion_info = tk.StringVar()
    ttk.Label(form, textvariable=duracion_info, foreground="#555", wraplength=420).grid(
        row=fila, column=1, sticky="w")
    fila += 1

    _fila("Origen:", ttk.Combobox(form, textvariable=v["origen"], state="readonly", values=list(ORIGENES.values()), width=22))

    marco_ruta = ttk.Frame(form)
    ttk.Entry(marco_ruta, textvariable=v["archivo"]).pack(fill="x")
    ttk.Button(marco_ruta, text="Usar ruta estándar de UBIGUIA (/uploads/poi-audios/<código>.mp3)",
               command=lambda: usar_ruta_estandar()).pack(anchor="w", pady=(2, 0))
    _fila("Ruta en UBIGUIA:", marco_ruta)
    ttk.Label(
        form, foreground="#555", wraplength=440, justify="left",
        text="Vacía = audio incorporado pero todavía no publicable. La ruta estándar es donde la entrega "
             "instala el MP3 en el servidor de UBIGUIA. Nunca se completa sola.",
    ).grid(row=fila, column=1, sticky="w")
    fila += 1

    estado_var = tk.StringVar()
    ttk.Label(form, textvariable=estado_var, foreground="#a00", wraplength=440, justify="left").grid(
        row=fila, column=0, columnspan=2, sticky="w", pady=(8, 0))
    fila += 1
    btn_revisado = ttk.Button(form, text="Marcar audio como revisado", command=lambda: marcar_revisado())
    btn_revisado.grid(row=fila, column=0, columnspan=2, sticky="w", pady=(4, 0))
    fila += 1

    # Botones fuera del área desplazable: siempre visibles.
    botones = ventanas.botonera(derecha, [
        [("Guardar cambios", lambda: guardar()), ("Guardar y cerrar", lambda: guardar(cerrar=True)),
         ("Descartar cambios", lambda: descartar())],
        [("Nuevo audio", lambda: nuevo()), ("Eliminar asociación…", lambda: eliminar()), ("Cerrar", lambda: cerrar())],
    ])
    botones.pack(side="bottom", anchor="w", padx=8, pady=(8, 0), before=marco)
    btn_eliminar = botones.botones["Eliminar asociación…"]
    ventanas.ajustar_texto_al_ancho(form, [w for w in form.grid_slaves() if isinstance(w, ttk.Label)
                                           and str(w.cget("wraplength")) not in ("", "0")], margen=160)
    ventanas.ubicar_separador(paned, win, 0.42)

    # --- Lógica -----------------------------------------------------------
    def _snapshot():
        return {k: var.get() for k, var in v.items()}

    def _hay_cambios():
        if estado["nuevo"]:
            return True  # un audio nuevo todavía no guardado
        return estado["base"] is not None and _snapshot() != estado["base"]

    def _pendientes():
        return set(ediciones_manuales.audios_posiblemente_desactualizados(poi_dir))

    def _estado_texto(e):
        faltan = gestion_audios.estado_publicacion(e, poi_dir)
        marca = "⚠ revisar · " if e.get("codigo") in _pendientes() else ""
        return marca + ("publicable" if not faltan else "falta " + ", ".join(faltan))

    def _refrescar_tabla(seleccionar=None):
        tabla.delete(*tabla.get_children())
        for i, e in enumerate(estado["entradas"]):
            tabla.insert("", "end", iid=str(i), values=(
                etiqueta_por_codigo.get(e.get("contenido_ref"), e.get("contenido_ref", "")),
                etiquetas_poi.NOMBRE_IDIOMA.get(e.get("idioma"), e.get("idioma", "")),
                e.get("tipo_audio", ""), _estado_texto(e),
            ))
        if seleccionar is not None and 0 <= seleccionar < len(estado["entradas"]):
            tabla.selection_set(str(seleccionar))
            tabla.see(str(seleccionar))

    def _al_cambiar_tipo():
        if v["tipo"].get() == "GENERAL":
            v["orden"].set("0")
            spin_orden.config(state="disabled")
        else:
            spin_orden.config(state="normal")

    def _actualizar_controles():
        hay = estado["indice"] is not None or estado["nuevo"]
        codigo = v["codigo"].get()
        btn_eliminar.config(state="normal" if estado["indice"] is not None else "disabled")
        btn_revisado.config(state="normal" if codigo and codigo in _pendientes() else "disabled")
        local = v["archivo_local"].get()
        btn_reproducir.config(state="normal" if hay and (poi_dir / local).is_file() and local else "disabled")
        entry_codigo.config(state="normal" if estado["nuevo"] else "readonly")

    def _cargar(e: dict | None):
        e = e or {}
        v["contenido"].set(etiqueta_por_codigo.get(e.get("contenido_ref"), ""))
        v["idioma"].set(etiquetas_poi.NOMBRE_IDIOMA.get(e.get("idioma", "es"), ""))
        v["tipo"].set(e.get("tipo_audio") or "GENERAL")
        v["orden"].set(str(e.get("orden", 0)))
        v["codigo"].set(e.get("codigo", ""))
        v["archivo_local"].set(e.get("archivo_local") or "")
        v["duracion"].set("" if e.get("duracion_seg") in (None, "") else str(e.get("duracion_seg")))
        v["origen"].set(ORIGENES.get(e.get("origen") or "HUMANO", "Grabación humana"))
        v["archivo"].set(e.get("archivo") or "")
        duracion_info.set("")
        _al_cambiar_tipo()
        faltan = gestion_audios.estado_publicacion(e, poi_dir) if e else []
        avisos = []
        if e.get("codigo") in _pendientes():
            avisos.append("⚠ Pendiente de revisión: el texto de su contenido cambió después de grabarlo.")
        if e and faltan:
            avisos.append("Todavía no publicable: falta " + ", ".join(faltan) + ".")
        estado_var.set("\n".join(avisos))
        estado["base"] = _snapshot()
        _actualizar_controles()

    def _confirmar_descartar() -> bool:
        if not _hay_cambios():
            return True
        r = messagebox.askyesnocancel(
            "Cambios sin guardar", "El audio actual tiene cambios sin guardar.\n\n¿Guardarlos antes de continuar?",
            parent=win,
        )
        if r is None:
            return False
        if r:
            return guardar(silencioso=True)
        return True

    def _al_seleccionar(_event=None):
        sel = tabla.selection()
        if not sel:
            return
        indice = int(sel[0])
        if indice == estado["indice"] and not estado["nuevo"]:
            return
        if not _confirmar_descartar():
            if estado["indice"] is not None:
                tabla.selection_set(str(estado["indice"]))
            else:
                tabla.selection_remove(*tabla.selection())
            return
        estado.update(indice=indice, nuevo=False)
        _cargar(estado["entradas"][indice])

    tabla.bind("<<TreeviewSelect>>", _al_seleccionar)

    def nuevo():
        if not _confirmar_descartar():
            return
        tabla.selection_remove(*tabla.selection())
        estado.update(indice=None, nuevo=True)
        _cargar({"idioma": "es", "tipo_audio": "GENERAL", "orden": 0, "origen": "HUMANO",
                 "contenido_ref": contenidos[0]["codigo"]})
        estado["base"] = None  # un audio nuevo siempre cuenta como cambio pendiente
        _sugerir_codigo()

    def _sugerir_codigo(*_):
        if not estado["nuevo"]:
            return
        contenido = codigo_por_etiqueta.get(v["contenido"].get())
        idioma = idioma_por_nombre.get(v["idioma"].get())
        if not contenido or not idioma:
            return
        existentes = {e.get("codigo") for e in estado["entradas"]}
        try:
            orden = int(v["orden"].get() or 0)
        except ValueError:
            orden = 0
        v["codigo"].set(gestion_audios.codigo_sugerido(contenido, idioma, v["tipo"].get(), orden, existentes))

    for clave in ("contenido", "idioma", "tipo", "orden"):
        v[clave].trace_add("write", _sugerir_codigo)

    def _entrada_desde_formulario() -> dict | None:
        contenido = codigo_por_etiqueta.get(v["contenido"].get())
        idioma = idioma_por_nombre.get(v["idioma"].get())
        if not contenido or not idioma:
            messagebox.showwarning("Atención", "Elegí el contenido y el idioma del audio.", parent=win)
            return None
        try:
            orden = int(v["orden"].get() or 0)
        except ValueError:
            messagebox.showwarning("Atención", "El orden debe ser un número entero.", parent=win)
            return None
        texto_dur = v["duracion"].get().strip()
        try:
            duracion = int(texto_dur) if texto_dur else None
        except ValueError:
            messagebox.showwarning("Atención", "La duración debe ser un número entero de segundos.", parent=win)
            return None
        origen = next((k for k, t in ORIGENES.items() if t == v["origen"].get()), "HUMANO")
        base = estado["entradas"][estado["indice"]] if estado["indice"] is not None else {}
        entrada = dict(base)
        entrada.update({
            "codigo": v["codigo"].get().strip(), "contenido_ref": contenido, "idioma": idioma,
            "tipo_audio": v["tipo"].get(), "orden": 0 if v["tipo"].get() == "GENERAL" else orden,
            "duracion_seg": duracion, "archivo_local": v["archivo_local"].get().strip(),
            "archivo": v["archivo"].get().strip(), "mime": "audio/mpeg", "origen": origen,
        })
        return entrada

    def guardar(cerrar=False, silencioso=False) -> bool:
        if estado["indice"] is None and not estado["nuevo"]:
            if cerrar:
                win.destroy()
            return True
        entrada = _entrada_desde_formulario()
        if entrada is None:
            return False
        ruta = audios_package.ruta_manifiesto(poi_dir)
        if ventanas.huella_archivo(ruta) != estado["huella"]:
            messagebox.showerror(
                "Datos desactualizados",
                "audios.json cambió desde que se abrió esta ventana (otra ventana u otro proceso).\n\n"
                "No se guardó nada para no sobrescribir esos cambios. Cerrá y volvé a abrir la ventana.",
                parent=win,
            )
            return False
        entradas = [dict(e) for e in estado["entradas"]]
        if estado["indice"] is None:
            entradas.append(entrada)
            indice = len(entradas) - 1
        else:
            entradas[estado["indice"]] = entrada
            indice = estado["indice"]
        try:
            gestion_audios.guardar_entradas(poi_dir, entradas, codigos_contenido)
            multimedia.sincronizar_multimedia(poi_dir)
        except gestion_audios.ErrorGestionAudio as exc:
            messagebox.showerror("No se guardó", str(exc), parent=win)
            return False
        estado.update(entradas=entradas, indice=indice, nuevo=False, huella=ventanas.huella_archivo(ruta))
        _refrescar_tabla(seleccionar=indice)
        _cargar(entradas[indice])
        _refrescar_editor()
        if cerrar:
            win.destroy()
        elif not silencioso:
            faltan = gestion_audios.estado_publicacion(entrada, poi_dir)
            detalle = "" if not faltan else "\n\nTodavía no es publicable: falta " + ", ".join(faltan) + "."
            messagebox.showinfo("Audios POI v1.0", "Cambios guardados." + detalle, parent=win)
        return True

    def descartar():
        if estado["nuevo"]:
            estado.update(nuevo=False, indice=None)
            _cargar(None)
            estado["base"] = _snapshot()
            return
        if estado["indice"] is not None:
            _cargar(estado["entradas"][estado["indice"]])

    def eliminar():
        if estado["indice"] is None:
            return
        e = estado["entradas"][estado["indice"]]
        descripcion = (
            f"{e.get('codigo')}\n{etiqueta_por_codigo.get(e.get('contenido_ref'), e.get('contenido_ref'))}\n"
            f"Idioma: {etiquetas_poi.NOMBRE_IDIOMA.get(e.get('idioma'), e.get('idioma'))} · {e.get('tipo_audio')}"
        )
        if not messagebox.askyesno(
            "Eliminar asociación",
            f"¿Quitar este audio del POI?\n\n{descripcion}\n\n"
            "Solo se elimina la asociación. El archivo MP3 NO se borra del disco.",
            icon="warning", default="no", parent=win,
        ):
            return
        ruta = audios_package.ruta_manifiesto(poi_dir)
        if ventanas.huella_archivo(ruta) != estado["huella"]:
            messagebox.showerror("Datos desactualizados", "audios.json cambió; volvé a abrir la ventana.", parent=win)
            return
        entradas = [x for i, x in enumerate(estado["entradas"]) if i != estado["indice"]]
        gestion_audios.escribir_entradas(poi_dir, entradas)
        ediciones_manuales.marcar_audio_revisado(poi_dir, e.get("codigo", ""))
        multimedia.sincronizar_multimedia(poi_dir)
        estado.update(entradas=entradas, indice=None, nuevo=False, huella=ventanas.huella_archivo(ruta))
        _refrescar_tabla()
        _cargar(None)
        _refrescar_editor()

    def elegir_mp3():
        idioma = idioma_por_nombre.get(v["idioma"].get())
        if not idioma or not v["codigo"].get().strip():
            messagebox.showwarning("Atención", "Elegí primero contenido e idioma (define la carpeta y el nombre).", parent=win)
            return
        origen = filedialog.askopenfilename(parent=win, title="Elegir MP3", filetypes=[("MP3", "*.mp3")])
        if not origen:
            return
        try:
            rel = gestion_audios.incorporar_mp3(poi_dir, Path(origen), idioma, v["codigo"].get().strip())
        except gestion_audios.ErrorGestionAudio as exc:
            messagebox.showerror("MP3", str(exc), parent=win)
            return
        v["archivo_local"].set(rel)
        medir(automatico=True)
        _actualizar_controles()

    def medir(automatico=False):
        local = v["archivo_local"].get()
        if not local:
            if not automatico:
                messagebox.showinfo("Duración", "Primero incorporá un MP3.", parent=win)
            return
        segundos = gestion_audios.medir_duracion(poi_dir / local)
        if segundos is None:
            duracion_info.set("No se pudo medir la duración (ffprobe no disponible o el archivo no es un MP3 legible). "
                              "Cargala a mano.")
            return
        real = gestion_audios.duracion_entera(segundos)
        declarada = v["duracion"].get().strip()
        if declarada and declarada != str(real):
            duracion_info.set(f"Duración real: {segundos:.1f} s. La declarada era {declarada} s; se reemplazó por {real}.")
        else:
            duracion_info.set(f"Duración real verificada: {segundos:.1f} s.")
        v["duracion"].set(str(real))

    def reproducir():
        local = v["archivo_local"].get()
        ruta = poi_dir / local
        if not local or not ruta.is_file():
            return
        try:
            os.startfile(str(ruta))  # reproductor predeterminado de Windows
        except OSError as exc:
            messagebox.showerror("Reproducir", f"No se pudo abrir el archivo: {exc}", parent=win)

    def usar_ruta_estandar():
        codigo = v["codigo"].get().strip()
        if not codigo:
            return
        v["archivo"].set(gestion_audios.ruta_ubiguia_estandar(codigo))

    def marcar_revisado():
        codigo = v["codigo"].get()
        if not codigo or codigo not in _pendientes():
            return
        if not messagebox.askyesno(
            "Marcar como revisado",
            f"¿Confirmás que el audio '{codigo}' ya corresponde al texto actual de su contenido?",
            parent=win,
        ):
            return
        ediciones_manuales.marcar_audio_revisado(poi_dir, codigo)
        _refrescar_tabla(seleccionar=estado["indice"])
        if estado["indice"] is not None:
            _cargar(estado["entradas"][estado["indice"]])
        _refrescar_editor()

    def _refrescar_editor():
        if hasattr(parent, "update_status"):
            try:
                parent.update_status()
            except tk.TclError:
                pass

    def cerrar():
        if _confirmar_descartar():
            win.destroy()

    win.protocol("WM_DELETE_WINDOW", cerrar)

    _refrescar_tabla(seleccionar=0 if estado["entradas"] else None)
    if estado["entradas"]:
        estado["indice"] = 0
        _cargar(estado["entradas"][0])
    else:
        _cargar(None)

    # Expuestos para pruebas automatizadas.
    win.audios_vars = v
    win.audios_estado = estado
    win.audios_tabla = tabla
    win.audios_guardar = guardar
    win.audios_nuevo = nuevo
    win.audios_eliminar = eliminar
    win.audios_descartar = descartar
    win.audios_hay_cambios = _hay_cambios
    win.audios_btn_revisado = btn_revisado

    ventanas.preparar_ventana(win, parent, 1080, 640)
    return win
