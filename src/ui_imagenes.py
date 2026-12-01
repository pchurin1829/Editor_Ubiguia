"""Pantalla "Imágenes POI v1.0" (Bloque B del cierre de producción;
VIS-09/13/14/15 del cierre visual).

Gestiona `_research/imagenes.json` (incorporar imagen local,
previsualizar, asociar a una entidad, metadata, eliminar asociación) y
lo refleja en `poi_package.json` (`multimedia.sincronizar_multimedia`).
Nunca borra archivos físicos ni inventa URLs: una imagen sin URL remota
queda incorporada pero no publicable (UBIGUIA solo admite REMOTE_URL).
"""
import hashlib
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import etiquetas_poi
import ventanas
from motor_investigacion.entidades.poi import adaptador as adaptador_poi
from motor_investigacion.poi_package import imagenes as imagenes_package
from motor_investigacion.poi_package import multimedia

try:
    from PIL import Image, ImageTk
    PIL_DISPONIBLE = True
except ImportError:  # la gestión funciona igual, sin previsualización
    PIL_DISPONIBLE = False

CARPETA_IMAGENES = "imagenes"
PREVIEW_MAX = (520, 300)


def copiar_imagen_local(origen: Path, carpeta_imagenes: Path) -> Path:
    """Copia `origen` a la carpeta `imagenes/` del POI sin sobrescribir
    nunca un archivo distinto (agrega sufijo) y reutilizando uno
    idéntico."""
    def _sha256(p: Path) -> str:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for bloque in iter(lambda: f.read(65536), b""):
                h.update(bloque)
        return h.hexdigest()

    carpeta_imagenes.mkdir(parents=True, exist_ok=True)
    nombre_base = "".join(c for c in origen.stem if c.isalnum() or c in "._- ") or "imagen"
    sufijo = origen.suffix.lower()
    destino, contador = carpeta_imagenes / f"{nombre_base}{sufijo}", 1
    while destino.exists() and _sha256(destino) != _sha256(origen):
        contador += 1
        destino = carpeta_imagenes / f"{nombre_base}_{contador}{sufijo}"
    if not destino.exists():
        shutil.copy2(origen, destino)
    return destino


def referencias_dependientes(paquete: dict | None, codigo_imagen: str) -> list[str]:
    """Zonas de imagen (y juegos que usan esas zonas) que dependen de la
    imagen `codigo_imagen`. Si hay alguna, la asociación no se elimina
    (nunca en cascada)."""
    if not paquete or not codigo_imagen:
        return []
    zonas = [z.get("codigo") for z in paquete.get("zonas_imagen") or [] if z.get("imagen_ref") == codigo_imagen]
    deps = [f"Zona de imagen '{z}'" for z in zonas]
    for juego in paquete.get("juegos_observacion") or []:
        if set(juego.get("zonas_imagen_ref") or []) & set(zonas):
            deps.append(f"Juego de observación '{juego.get('codigo')}'")
    return deps


def codigo_nuevo(entidad_ref: str, existentes: set[str]) -> str:
    n = 1
    while f"img-{entidad_ref}-{n:02d}" in existentes:
        n += 1
    return f"img-{entidad_ref}-{n:02d}"


def abrir_gestor_imagenes(parent, poi_dir: Path):
    poi_dir = Path(poi_dir)
    paquete = adaptador_poi.leer_poi_package(poi_dir)
    entidades = etiquetas_poi.entidades(paquete)
    codigo_por_etiqueta = {e["etiqueta"]: e["codigo"] for e in entidades}
    etiqueta_por_codigo = {e["codigo"]: e["etiqueta"] for e in entidades}
    fuentes = [(f.get("codigo"), etiquetas_poi.recortar(f.get("titulo") or f.get("codigo") or "", 60))
               for f in (paquete or {}).get("fuentes") or [] if f.get("codigo")]
    fuente_por_etiqueta = {"(sin fuente)": ""} | {t: c for c, t in fuentes}
    etiqueta_por_fuente = {c: t for t, c in fuente_por_etiqueta.items()}

    win = tk.Toplevel(parent)
    win.title(f"Imágenes POI v1.0 — {poi_dir.name}")
    ruta_manifiesto = imagenes_package.ruta_manifiesto(poi_dir)
    estado = {
        "entradas": imagenes_package.leer_entradas_crudas(poi_dir),
        "indice": None, "base": None, "huella": ventanas.huella_archivo(ruta_manifiesto),
        "preview": None,
    }

    paned = ttk.PanedWindow(win, orient="horizontal")
    paned.pack(fill="both", expand=True, padx=8, pady=8)

    izquierda = ttk.Frame(paned)
    paned.add(izquierda, weight=2)
    ttk.Label(izquierda, text="Imágenes asociadas:").pack(anchor="w")
    tabla = ttk.Treeview(izquierda, columns=("imagen", "entidad", "estado"), show="headings",
                         selectmode="browse", height=18)
    for col, texto, ancho in (("imagen", "Imagen", 220), ("entidad", "Entidad", 200), ("estado", "Estado", 130)):
        tabla.heading(col, text=texto)
        tabla.column(col, width=ancho, anchor="w", stretch=(col != "estado"))
    barra = ttk.Scrollbar(izquierda, orient="vertical", command=tabla.yview)
    tabla.configure(yscrollcommand=barra.set)
    tabla.pack(side="left", fill="both", expand=True)
    barra.pack(side="left", fill="y")

    derecha = ttk.Frame(paned)
    paned.add(derecha, weight=3)
    marco = ventanas.MarcoDesplazable(derecha)
    marco.pack(fill="both", expand=True)
    cuerpo = ttk.Frame(marco.interior, padding=(8, 0))
    cuerpo.pack(fill="both", expand=True)

    preview = ttk.Label(cuerpo, text="(sin previsualización)", anchor="center")
    preview.pack(fill="x", pady=(0, 6))

    form = ttk.Frame(cuerpo)
    form.pack(fill="x")
    form.columnconfigure(1, weight=1)
    v = {k: tk.StringVar() for k in ("entidad", "descripcion", "alt", "autor", "derechos", "fuente", "url", "orden")}
    archivo_var, codigo_var = tk.StringVar(), tk.StringVar()

    filas = (
        ("Entidad asociada:", ttk.Combobox(form, textvariable=v["entidad"], state="readonly",
                                           values=[e["etiqueta"] for e in entidades])),
        ("Descripción:", ttk.Entry(form, textvariable=v["descripcion"])),
        ("Texto alternativo:", ttk.Entry(form, textvariable=v["alt"])),
        ("Autor:", ttk.Entry(form, textvariable=v["autor"])),
        ("Derechos / licencia:", ttk.Entry(form, textvariable=v["derechos"])),
        ("Fuente (opcional):", ttk.Combobox(form, textvariable=v["fuente"], state="readonly",
                                            values=list(fuente_por_etiqueta))),
        ("URL remota (publicable):", ttk.Entry(form, textvariable=v["url"])),
        ("Orden:", ttk.Spinbox(form, from_=1, to=999, textvariable=v["orden"], width=6)),
        ("Archivo local:", ttk.Label(form, textvariable=archivo_var, foreground="#333")),
        ("Código interno:", ttk.Label(form, textvariable=codigo_var, foreground="#777")),
    )
    for i, (texto, widget) in enumerate(filas):
        ttk.Label(form, text=texto).grid(row=i, column=0, sticky="w", pady=3, padx=(0, 8))
        widget.grid(row=i, column=1, sticky="ew" if not isinstance(widget, ttk.Spinbox) else "w", pady=3)

    aviso_var = tk.StringVar()
    lbl_aviso = ttk.Label(cuerpo, textvariable=aviso_var, foreground="#a00", wraplength=420, justify="left")
    lbl_aviso.pack(anchor="w", pady=(8, 0))
    lbl_nota = ttk.Label(
        cuerpo, foreground="#555", wraplength=420, justify="left",
        text="Sin URL remota, la imagen queda incorporada al proyecto pero NO es publicable: UBIGUIA solo "
             "admite imágenes por URL (REMOTE_URL). La URL nunca se completa sola.",
    )
    lbl_nota.pack(anchor="w", pady=(4, 0))

    # Botones fuera del área desplazable: siempre visibles (VIS-14).
    botones = ventanas.botonera(derecha, [
        [("Guardar cambios", lambda: guardar()), ("Guardar y cerrar", lambda: guardar(cerrar=True)),
         ("Descartar cambios", lambda: descartar())],
        [("Agregar imagen local…", lambda: agregar()), ("Eliminar asociación…", lambda: eliminar()),
         ("Cerrar", lambda: cerrar())],
    ])
    botones.pack(side="bottom", anchor="w", padx=8, pady=(8, 0), before=marco)
    btn_guardar = botones.botones["Guardar cambios"]
    btn_guardar_cerrar = botones.botones["Guardar y cerrar"]
    btn_descartar = botones.botones["Descartar cambios"]
    btn_eliminar = botones.botones["Eliminar asociación…"]
    ventanas.ajustar_texto_al_ancho(cuerpo, [lbl_aviso, lbl_nota])
    ventanas.ubicar_separador(paned, win, 0.42)

    def _al_redimensionar(_event=None):
        # La previsualización se adapta al ancho del panel (con demora
        # para no recalcular en cada píxel del arrastre).
        if estado.get("_pendiente"):
            win.after_cancel(estado["_pendiente"])
        estado["_pendiente"] = win.after(250, lambda: estado["indice"] is not None and _mostrar_preview(
            estado["entradas"][estado["indice"]].get("archivo_local", "")))

    derecha.bind("<Configure>", _al_redimensionar, add="+")
    derecha.bind("<Destroy>", lambda _e: estado.get("_pendiente") and ventanas._cancelar(win, estado["_pendiente"]), add="+")

    def _snapshot():
        return {k: var.get() for k, var in v.items()}

    def _hay_cambios():
        return estado["indice"] is not None and estado["base"] is not None and _snapshot() != estado["base"]

    def _estado_entrada(e):
        if not (e.get("url") or "").strip():
            return "sin URL remota"
        if not (e.get("derechos") or "").strip():
            return "sin derechos"
        return "publicable"

    def _refrescar_tabla(seleccionar=None):
        tabla.delete(*tabla.get_children())
        for i, e in enumerate(estado["entradas"]):
            nombre = e.get("descripcion") or Path(e.get("archivo_local") or "").name or e.get("url") or e.get("codigo") or "(sin datos)"
            tabla.insert("", "end", iid=str(i), values=(
                etiquetas_poi.recortar(nombre, 45),
                etiqueta_por_codigo.get(e.get("entidad_ref"), e.get("entidad_ref") or "(sin entidad)"),
                _estado_entrada(e),
            ))
        if seleccionar is not None and 0 <= seleccionar < len(estado["entradas"]):
            tabla.selection_set(str(seleccionar))
            tabla.see(str(seleccionar))

    def _mostrar_preview(archivo_local):
        estado["preview"] = None
        if not archivo_local:
            preview.configure(image="", text="(sin archivo local: solo URL remota)")
            return
        if not PIL_DISPONIBLE:
            preview.configure(image="", text="(Pillow no instalado: sin previsualización)")
            return
        ruta = poi_dir / archivo_local
        if not ruta.is_file():
            preview.configure(image="", text="(archivo local no encontrado)")
            return
        try:
            ancho = max(160, min(PREVIEW_MAX[0], derecha.winfo_width() - 60))
            with Image.open(ruta) as im:
                im = im.copy()
            im.thumbnail((ancho, PREVIEW_MAX[1]))
            estado["preview"] = ImageTk.PhotoImage(im)
            preview.configure(image=estado["preview"], text="")
        except Exception:  # noqa: BLE001 - archivo no legible como imagen
            preview.configure(image="", text="(no se pudo abrir la imagen)")

    def _actualizar_controles():
        hay = estado["indice"] is not None
        for b in (btn_guardar, btn_guardar_cerrar, btn_descartar, btn_eliminar):
            b.config(state="normal" if hay else "disabled")

    def _cargar(indice):
        estado["indice"] = indice
        if indice is None:
            for var in v.values():
                var.set("")
            archivo_var.set("")
            codigo_var.set("")
            aviso_var.set("")
            _mostrar_preview("")
            preview.configure(text="(seleccioná o agregá una imagen)")
            estado["base"] = None
            _actualizar_controles()
            return
        e = estado["entradas"][indice]
        v["entidad"].set(etiqueta_por_codigo.get(e.get("entidad_ref"), e.get("entidad_ref") or ""))
        v["descripcion"].set(e.get("descripcion", ""))
        v["alt"].set(e.get("alt", ""))
        v["autor"].set(e.get("autor", ""))
        v["derechos"].set(e.get("derechos", ""))
        v["fuente"].set(etiqueta_por_fuente.get(e.get("fuente_ref") or "", e.get("fuente_ref") or "(sin fuente)"))
        v["url"].set(e.get("url", ""))
        v["orden"].set(str(e.get("orden", indice + 1)))
        archivo_var.set(e.get("archivo_local") or "(ninguno — solo URL remota)")
        codigo_var.set(e.get("codigo") or "(se genera al guardar)")
        aviso_var.set("" if _estado_entrada(e) == "publicable" else f"Estado: {_estado_entrada(e)}.")
        _mostrar_preview(e.get("archivo_local", ""))
        estado["base"] = _snapshot()
        _actualizar_controles()

    def _confirmar_descartar() -> bool:
        if not _hay_cambios():
            return True
        r = messagebox.askyesnocancel(
            "Cambios sin guardar", "La imagen actual tiene cambios sin guardar.\n\n¿Guardarlos antes de continuar?",
            parent=win,
        )
        if r is None:
            return False
        return guardar(silencioso=True) if r else True

    def _al_seleccionar(_event=None):
        sel = tabla.selection()
        if not sel or int(sel[0]) == estado["indice"]:
            return
        if not _confirmar_descartar():
            tabla.selection_set(str(estado["indice"])) if estado["indice"] is not None else tabla.selection_remove(*sel)
            return
        _cargar(int(sel[0]))

    tabla.bind("<<TreeviewSelect>>", _al_seleccionar)

    def _manifiesto_vigente() -> bool:
        if ventanas.huella_archivo(ruta_manifiesto) == estado["huella"]:
            return True
        messagebox.showerror(
            "Datos desactualizados",
            "imagenes.json cambió desde que se abrió esta ventana (otra ventana u otro proceso).\n\n"
            "No se guardó nada para no sobrescribir esos cambios. Cerrá y volvé a abrir la ventana.",
            parent=win,
        )
        return False

    def _persistir(entradas):
        imagenes_package.escribir_entradas(poi_dir, entradas)
        estado["entradas"] = entradas
        estado["huella"] = ventanas.huella_archivo(ruta_manifiesto)
        if adaptador_poi.leer_poi_package(poi_dir) is not None:
            multimedia.sincronizar_multimedia(poi_dir)
        if hasattr(parent, "update_status"):
            parent.update_status()

    def agregar():
        if not _confirmar_descartar() or not _manifiesto_vigente():
            return
        origen = filedialog.askopenfilename(
            parent=win, title="Elegir imagen",
            filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.webp"), ("Todos los archivos", "*.*")],
        )
        if not origen:
            return
        destino = copiar_imagen_local(Path(origen), poi_dir / CARPETA_IMAGENES)
        entidad = (paquete or {}).get("poi", {}).get("codigo") or (entidades[0]["codigo"] if entidades else "")
        entradas = estado["entradas"] + [{
            "codigo": "", "entidad_ref": entidad, "archivo_local": destino.relative_to(poi_dir).as_posix(),
            "url": "", "descripcion": "", "alt": "", "autor": "", "derechos": "", "fuente_ref": "",
            "orden": len(estado["entradas"]) + 1,
        }]
        _persistir(entradas)
        _refrescar_tabla(seleccionar=len(entradas) - 1)
        _cargar(len(entradas) - 1)

    def guardar(cerrar=False, silencioso=False) -> bool:
        indice = estado["indice"]
        if indice is None:
            if cerrar:
                win.destroy()
            return True
        entidad = codigo_por_etiqueta.get(v["entidad"].get(), v["entidad"].get().strip())
        if not entidad:
            messagebox.showwarning("Atención", "La entidad asociada es obligatoria.", parent=win)
            return False
        try:
            orden = int(v["orden"].get())
        except ValueError:
            messagebox.showwarning("Atención", "'Orden' debe ser un número entero.", parent=win)
            return False
        url = v["url"].get().strip()
        if url and not url.startswith(("http://", "https://")):
            messagebox.showwarning("Atención", "La URL remota debe empezar con http:// o https://.", parent=win)
            return False
        if not _manifiesto_vigente():
            return False
        entradas = [dict(x) for x in estado["entradas"]]
        e = entradas[indice]
        e.update({
            "entidad_ref": entidad, "descripcion": v["descripcion"].get().strip(), "alt": v["alt"].get().strip(),
            "autor": v["autor"].get().strip(), "derechos": v["derechos"].get().strip(),
            # Una fuente_ref que no está en la lista (p. ej. reutilización de
            # una fuente ya existente en UBIGUIA) se conserva tal cual: nunca
            # se borra en silencio.
            "fuente_ref": fuente_por_etiqueta.get(v["fuente"].get(), v["fuente"].get().strip()), "url": url, "orden": orden,
        })
        if not (e.get("codigo") or "").strip():
            e["codigo"] = codigo_nuevo(entidad, {x.get("codigo") for x in entradas})
        _persistir(entradas)
        _refrescar_tabla(seleccionar=indice)
        _cargar(indice)
        if cerrar:
            win.destroy()
        elif not silencioso:
            estado_txt = _estado_entrada(e)
            messagebox.showinfo(
                "Imágenes POI v1.0",
                "Cambios guardados." + ("" if estado_txt == "publicable" else f"\n\nTodavía no publicable: {estado_txt}."),
                parent=win,
            )
        return True

    def descartar():
        if estado["indice"] is not None:
            _cargar(estado["indice"])

    def eliminar():
        indice = estado["indice"]
        if indice is None:
            return
        e = estado["entradas"][indice]
        deps = referencias_dependientes(adaptador_poi.leer_poi_package(poi_dir), e.get("codigo", ""))
        if deps:
            messagebox.showerror(
                "No se puede eliminar",
                "Esta imagen tiene referencias dependientes y no se elimina en cascada:\n\n- "
                + "\n- ".join(deps) + "\n\nQuitá primero esas referencias.",
                parent=win,
            )
            return
        nombre = e.get("descripcion") or e.get("archivo_local") or e.get("url") or "(sin descripción)"
        if not messagebox.askyesno(
            "Eliminar asociación",
            f"¿Quitar esta imagen del POI?\n\nImagen: {nombre}\nCódigo: {e.get('codigo') or '(sin código)'}\n"
            f"Entidad: {etiqueta_por_codigo.get(e.get('entidad_ref'), e.get('entidad_ref'))}\n\n"
            "Solo se elimina la ASOCIACIÓN. El archivo de imagen NO se borra del disco.",
            icon="warning", default="no", parent=win,
        ):
            return
        if not _manifiesto_vigente():
            return
        _persistir([x for i, x in enumerate(estado["entradas"]) if i != indice])
        _refrescar_tabla()
        _cargar(None)

    def cerrar():
        if _confirmar_descartar():
            win.destroy()

    win.protocol("WM_DELETE_WINDOW", cerrar)
    _refrescar_tabla(seleccionar=0 if estado["entradas"] else None)
    _cargar(0 if estado["entradas"] else None)

    # Expuestos para pruebas automatizadas.
    win.imagenes_vars = v
    win.imagenes_estado = estado
    win.imagenes_tabla = tabla
    win.imagenes_guardar = guardar
    win.imagenes_eliminar = eliminar
    win.imagenes_hay_cambios = _hay_cambios

    ventanas.preparar_ventana(win, parent, 1020, 640)
    return win
