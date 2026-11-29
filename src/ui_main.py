from pathlib import Path
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from tkinter.scrolledtext import ScrolledText

from config import load_config, save_config, project_root
from filesystem import list_dirs, open_folder
from poi_manager import list_pois, next_poi_number, create_poi, city_path, find_master_file, ensure_poi_structure, get_poi_padre_codigo, set_poi_padre_codigo, get_poi_geodata, set_poi_geodata, get_poi_destino_ref, set_poi_destino_ref
from validator import validate_text
from repair import repair_city
from zip_export import export_pois
from constants import APP_NAME, APP_VERSION, POI_MASTER_FILE, SHARED_IMAGES_FOLDER, SHARED_VIDEOS_FOLDER, AUDIO_FOLDER
from motor_investigacion.ubiguia_client import ErrorClienteUbiguia, ErrorConfiguracionUbiguia, crear_cliente_desde_env
from motor_investigacion.entidades.poi import adaptador as adaptador_poi
from motor_investigacion.poi_package import imagenes as imagenes_package

try:
    # Opcional: solo se usa para la previsualización en el gestor de
    # imágenes POI v1.0 (Bloque B del cierre de producción). Si no
    # está instalado, el gestor sigue funcionando -- simplemente sin
    # previsualización, nunca se bloquea por esto.
    from PIL import Image, ImageTk
    _PIL_DISPONIBLE = True
except ImportError:
    _PIL_DISPONIBLE = False

def poi_title(folder_name: str) -> str:
    return folder_name.split("-", 1)[1].strip() if "-" in folder_name else folder_name

def count_files(folder: Path, extensions=None) -> int:
    if not folder.exists():
        return 0
    files = [p for p in folder.rglob("*") if p.is_file()]
    if extensions:
        extensions = {e.lower() for e in extensions}
        files = [p for p in files if p.suffix.lower() in extensions]
    return len(files)

def nonempty_text(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        content = path.read_text(encoding="utf-8", errors="replace").strip()
    except Exception:
        return False
    meaningful = [line.strip() for line in content.splitlines() if line.strip() and not line.strip().startswith("#")]
    return any(len(line) > 10 for line in meaningful)

class EditorUBIGUIA(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry(f"{self.cfg.get('window_width',1180)}x{self.cfg.get('window_height',760)}")

        self.country_var = tk.StringVar(value=self.cfg.get("last_country", "ARGENTINA"))
        self.province_var = tk.StringVar(value=self.cfg.get("last_province", "BUENOS AIRES"))
        self.city_var = tk.StringVar(value=self.cfg.get("last_city", "LA PLATA"))
        self.status_var = tk.StringVar(value="Seleccione un POI para ver su estado.")

        self.build_ui()
        self.ensure_root()
        self.refresh_all()

    def build_ui(self):
        main = ttk.Frame(self, padding=12)
        main.pack(fill="both", expand=True)

        box = ttk.LabelFrame(main, text="Proyecto")
        box.pack(fill="x")
        self.root_label = ttk.Label(box, text="Carpeta TURISMO:")
        self.root_label.pack(side="left", padx=8, pady=8)
        ttk.Button(box, text="Cambiar", command=self.change_root).pack(side="right", padx=8)

        selectors = ttk.Frame(main)
        selectors.pack(fill="x", pady=10)

        ttk.Label(selectors, text="País").grid(row=0, column=0, sticky="w")
        self.country_cb = ttk.Combobox(selectors, textvariable=self.country_var, width=30, state="readonly")
        self.country_cb.grid(row=1, column=0, padx=(0,10))
        self.country_cb.bind("<<ComboboxSelected>>", lambda e: self.on_country())

        ttk.Label(selectors, text="Provincia").grid(row=0, column=1, sticky="w")
        self.province_cb = ttk.Combobox(selectors, textvariable=self.province_var, width=30, state="readonly")
        self.province_cb.grid(row=1, column=1, padx=(0,10))
        self.province_cb.bind("<<ComboboxSelected>>", lambda e: self.on_province())

        ttk.Label(selectors, text="Ciudad").grid(row=0, column=2, sticky="w")
        self.city_cb = ttk.Combobox(selectors, textvariable=self.city_var, width=30, state="readonly")
        self.city_cb.grid(row=1, column=2)
        self.city_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_pois())

        center = ttk.Frame(main)
        center.pack(fill="both", expand=True)

        pois_box = ttk.LabelFrame(center, text="POIs")
        pois_box.pack(side="left", fill="both", expand=True)

        self.poi_list = tk.Listbox(pois_box, selectmode=tk.EXTENDED)
        self.poi_list.pack(side="left", fill="both", expand=True, padx=8, pady=8)
        self.poi_list.bind("<Double-Button-1>", lambda e: self.edit_master())
        self.poi_list.bind("<<ListboxSelect>>", lambda e: self.update_status())

        scroll = ttk.Scrollbar(pois_box, orient="vertical", command=self.poi_list.yview)
        scroll.pack(side="right", fill="y")
        self.poi_list.configure(yscrollcommand=scroll.set)

        status_box = ttk.LabelFrame(center, text="Estado del POI", width=290)
        status_box.pack(side="right", fill="y", padx=(10,0))
        status_box.pack_propagate(False)

        self.status_label = ttk.Label(
            status_box,
            textvariable=self.status_var,
            justify="left",
            anchor="nw",
            padding=10
        )
        self.status_label.pack(fill="both", expand=True)

        actions = ttk.Frame(main)
        actions.pack(fill="x", pady=(10,0))

        group_poi = ttk.LabelFrame(actions, text="POI")
        group_poi.pack(side="left", padx=(0,6))
        ttk.Button(group_poi, text="Nuevo", command=self.new_poi).pack(side="left", padx=3, pady=4)
        ttk.Button(group_poi, text="Editar MASTER", command=self.edit_master).pack(side="left", padx=3, pady=4)
        ttk.Button(group_poi, text="POI padre", command=self.edit_poi_padre_codigo).pack(side="left", padx=3, pady=4)
        ttk.Button(group_poi, text="Ubicación", command=self.edit_geodata_destino).pack(side="left", padx=3, pady=4)
        ttk.Button(group_poi, text="Validar", command=self.validate_selected).pack(side="left", padx=3, pady=4)

        group_content = ttk.LabelFrame(actions, text="Contenido")
        group_content.pack(side="left", padx=6)
        ttk.Button(group_content, text="Texto ES", command=lambda:self.edit_text("ESPAÑOL")).pack(side="left", padx=3, pady=4)
        ttk.Button(group_content, text="Texto EN", command=lambda:self.edit_text("INGLES")).pack(side="left", padx=3, pady=4)
        ttk.Button(group_content, text="Texto PT", command=lambda:self.edit_text("PORTUGUES")).pack(side="left", padx=3, pady=4)
        ttk.Button(group_content, text="Imágenes", command=self.open_images).pack(side="left", padx=3, pady=4)
        ttk.Button(group_content, text="Imágenes POI v1.0", command=self.manage_poi_images).pack(side="left", padx=3, pady=4)
        ttk.Button(group_content, text="Videos", command=self.open_videos).pack(side="left", padx=3, pady=4)
        ttk.Button(group_content, text="Audio ES", command=lambda:self.open_audio("ESPAÑOL")).pack(side="left", padx=3, pady=4)
        ttk.Button(group_content, text="Audio EN", command=lambda:self.open_audio("INGLES")).pack(side="left", padx=3, pady=4)
        ttk.Button(group_content, text="Audio PT", command=lambda:self.open_audio("PORTUGUES")).pack(side="left", padx=3, pady=4)

        group_export = ttk.LabelFrame(actions, text="Exportar")
        group_export.pack(side="left", padx=6)
        ttk.Button(group_export, text="Generar ZIP", command=self.export_selected).pack(side="left", padx=3, pady=4)
        ttk.Button(group_export, text="Abrir carpeta", command=self.open_selected_folder).pack(side="left", padx=3, pady=4)

        group_maint = ttk.LabelFrame(actions, text="Mantenimiento")
        group_maint.pack(side="right", padx=(6,0))
        ttk.Button(group_maint, text="Actualizar", command=self.refresh_all).pack(side="left", padx=3, pady=4)
        ttk.Button(group_maint, text="Reparar ciudad", command=self.repair_current_city).pack(side="left", padx=3, pady=4)
        ttk.Button(group_maint, text="Salir", command=self.destroy).pack(side="left", padx=3, pady=4)

    def turismo_root(self):
        return self.cfg.get("turismo_root", "")

    def ensure_root(self):
        if not self.turismo_root() or not Path(self.turismo_root()).exists():
            messagebox.showinfo("Configuración", "Seleccione la carpeta TURISMO.")
            self.change_root()

    def change_root(self):
        selected = filedialog.askdirectory(title="Seleccione la carpeta TURISMO")
        if selected:
            self.cfg["turismo_root"] = selected
            save_config(self.cfg)
            self.refresh_all()

    def refresh_all(self):
        root = self.turismo_root()
        self.root_label.config(text=f"Carpeta TURISMO: {root}")
        countries = list_dirs(Path(root)) if root else []
        self.country_cb["values"] = countries
        if countries and self.country_var.get() not in countries:
            self.country_var.set(countries[0])
        self.refresh_provinces()
        self.refresh_pois()

    def refresh_provinces(self):
        provinces = list_dirs(Path(self.turismo_root()) / self.country_var.get())
        self.province_cb["values"] = provinces
        if provinces and self.province_var.get() not in provinces:
            self.province_var.set(provinces[0])
        self.refresh_cities()

    def refresh_cities(self):
        cities = list_dirs(Path(self.turismo_root()) / self.country_var.get() / self.province_var.get())
        self.city_cb["values"] = cities
        if cities and self.city_var.get() not in cities:
            self.city_var.set(cities[0])

    def refresh_pois(self):
        self.poi_list.delete(0, tk.END)
        for name in list_pois(self.turismo_root(), self.country_var.get(), self.province_var.get(), self.city_var.get()):
            self.poi_list.insert(tk.END, name)

        self.cfg["last_country"] = self.country_var.get()
        self.cfg["last_province"] = self.province_var.get()
        self.cfg["last_city"] = self.city_var.get()
        save_config(self.cfg)
        self.status_var.set("Seleccione un POI para ver su estado.")

    def on_country(self):
        self.refresh_provinces()
        self.refresh_pois()

    def on_province(self):
        self.refresh_cities()
        self.refresh_pois()

    def current_city_path(self):
        return city_path(self.turismo_root(), self.country_var.get(), self.province_var.get(), self.city_var.get())

    def selected_names(self):
        return [self.poi_list.get(i) for i in self.poi_list.curselection()]

    def selected_path(self):
        names = self.selected_names()
        if not names:
            messagebox.showwarning("Atención", "Seleccione un POI.")
            return None
        path = self.current_city_path() / names[0]
        ensure_poi_structure(path)
        return path

    def selected_paths(self):
        paths = [self.current_city_path() / n for n in self.selected_names()]
        for path in paths:
            ensure_poi_structure(path)
        return paths

    def update_status(self):
        names = self.selected_names()
        if not names:
            self.status_var.set("Seleccione un POI para ver su estado.")
            return

        path = self.current_city_path() / names[0]
        ensure_poi_structure(path)

        master_ok = nonempty_text(path / POI_MASTER_FILE)
        es_ok = nonempty_text(path / "ESPAÑOL" / "texto.md")
        en_ok = nonempty_text(path / "INGLES" / "texto.md")
        pt_ok = nonempty_text(path / "PORTUGUES" / "texto.md")

        images = count_files(path / SHARED_IMAGES_FOLDER, {".jpg", ".jpeg", ".jtif", ".png", ".webp"})
        audio_es = count_files(path / "ESPAÑOL" / AUDIO_FOLDER, {".mp3", ".wav", ".m4a"})
        audio_en = count_files(path / "INGLES" / AUDIO_FOLDER, {".mp3", ".wav", ".m4a"})
        audio_pt = count_files(path / "PORTUGUES" / AUDIO_FOLDER, {".mp3", ".wav", ".m4a"})

        mark = lambda ok: "✓" if ok else "✗"
        geodata = get_poi_geodata(path)
        destino_ref = get_poi_destino_ref(path)
        ubicacion = f"{geodata[0]:.6f}, {geodata[1]:.6f}" if geodata else "sin coordenadas"

        self.status_var.set(
            f"{path.name}\n\n"
            f"{mark(master_ok)} POI MASTER\n"
            f"{mark(es_ok)} Texto ES\n"
            f"{mark(en_ok)} Texto EN\n"
            f"{mark(pt_ok)} Texto PT\n\n"
            f"{mark(geodata is not None)} Ubicación: {ubicacion}\n"
            f"{mark(bool(destino_ref))} Destino: {destino_ref or '(sin destino)'}\n\n"
            f"Imágenes: {images}\n"
            f"{mark(audio_es > 0)} Audio ES\n"
            f"{mark(audio_en > 0)} Audio EN\n"
            f"{mark(audio_pt > 0)} Audio PT"
        )

    def ask_optional_text(self, title, prompt, initial=""):
        win = tk.Toplevel(self)
        win.title(title)
        win.resizable(False, False)
        win.transient(self)

        ttk.Label(win, text=prompt).pack(padx=12, pady=(12, 6))
        var = tk.StringVar(value=initial)
        entry = ttk.Entry(win, textvariable=var, width=40)
        entry.pack(padx=12, pady=(0, 6), fill="x")

        result = {"value": None}

        def on_ok(event=None):
            result["value"] = var.get()
            win.destroy()

        def on_cancel(event=None):
            result["value"] = None
            win.destroy()

        btns = ttk.Frame(win)
        btns.pack(pady=(0, 12))
        ttk.Button(btns, text="OK", command=on_ok).pack(side="left", padx=4)
        ttk.Button(btns, text="Cancelar", command=on_cancel).pack(side="left", padx=4)

        win.bind("<Return>", on_ok)
        win.bind("<Escape>", on_cancel)
        win.protocol("WM_DELETE_WINDOW", on_cancel)

        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{x}+{y}")

        win.grab_set()
        win.lift()
        win.focus_force()
        entry.focus_set()
        entry.select_range(0, tk.END)

        self.wait_window(win)
        return result["value"]

    def ask_poi_padre(self, title, valor_inicial=""):
        """M7.4B: selector de identidad del POI padre -- "POI nuevo"
        vs "Contenido dentro de un POI existente" (con desplegable
        poblado EN VIVO desde UBIGUIA, `UbiguiaApiClient.listar_pois()`).
        Devuelve el `codigo` elegido (`""` si es un POI nuevo), o
        `None` si el usuario cancela. La consulta a UBIGUIA corre en un
        hilo de fondo (mismo patrón que `ui_investigacion.py`) para no
        congelar la ventana."""
        win = tk.Toplevel(self)
        win.title(title)
        win.resizable(False, False)
        win.transient(self)

        tipo_var = tk.StringVar(value="existente" if valor_inicial else "nuevo")
        codigo_var = tk.StringVar(value=valor_inicial)
        pois_por_nombre = {}  # nombre mostrado -> codigo

        frame = ttk.Frame(win, padding=12)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Tipo de investigación:").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Radiobutton(
            frame, text="POI nuevo", variable=tipo_var, value="nuevo", command=lambda: _actualizar_estado(),
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=(12, 0))
        ttk.Radiobutton(
            frame, text="Contenido dentro de un POI existente", variable=tipo_var, value="existente",
            command=lambda: _actualizar_estado(),
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=(12, 0))

        ttk.Label(frame, text="POI padre:").grid(row=3, column=0, sticky="w", pady=(10, 0))
        combo = ttk.Combobox(frame, state="disabled", width=40)
        combo.grid(row=3, column=1, pady=(10, 0), sticky="w")

        ttk.Label(frame, text="Código:").grid(row=4, column=0, sticky="w")
        ttk.Label(frame, textvariable=codigo_var, foreground="#555").grid(row=4, column=1, sticky="w")

        estado_var = tk.StringVar(value="")
        ttk.Label(frame, textvariable=estado_var, foreground="#a00", wraplength=320).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(4, 0),
        )

        cargados = {"listo": False}

        def _on_combo_select(event=None):
            codigo_var.set(pois_por_nombre.get(combo.get(), ""))

        combo.bind("<<ComboboxSelected>>", _on_combo_select)

        def _cargar_pois():
            estado_var.set("Cargando POIs de UBIGUIA...")
            resultado = {}

            def trabajar():
                try:
                    cliente = crear_cliente_desde_env()
                    resultado["pois"] = cliente.listar_pois()
                except (ErrorConfiguracionUbiguia, ErrorClienteUbiguia) as exc:
                    resultado["error"] = exc

            hilo = threading.Thread(target=trabajar, daemon=True)
            hilo.start()

            def verificar():
                if hilo.is_alive():
                    win.after(150, verificar)
                    return
                cargados["listo"] = True
                if "error" in resultado:
                    estado_var.set(f"No se pudo consultar UBIGUIA: {resultado['error']}")
                    return
                pois_por_nombre.clear()
                for p in resultado["pois"]:
                    pois_por_nombre[p.nombre] = p.codigo
                combo["values"] = sorted(pois_por_nombre.keys())
                combo.config(state="readonly")
                estado_var.set("" if pois_por_nombre else "UBIGUIA no tiene ningún POI cargado todavía.")
                # Preseleccionar si el codigo ya conocido coincide con algún POI recién cargado.
                for nombre, codigo in pois_por_nombre.items():
                    if codigo == codigo_var.get():
                        combo.set(nombre)
                        break

            win.after(150, verificar)

        def _actualizar_estado():
            if tipo_var.get() == "existente":
                if not cargados["listo"]:
                    _cargar_pois()
                else:
                    combo.config(state="readonly")
            else:
                combo.config(state="disabled")
                combo.set("")
                codigo_var.set("")

        if tipo_var.get() == "existente":
            _cargar_pois()

        result = {"value": None}

        def on_ok(event=None):
            if tipo_var.get() == "nuevo":
                result["value"] = ""
            else:
                if not codigo_var.get():
                    messagebox.showwarning("Atención", "Elegí un POI padre de la lista, o marcá 'POI nuevo'.")
                    return
                result["value"] = codigo_var.get()
            win.destroy()

        def on_cancel(event=None):
            result["value"] = None
            win.destroy()

        btns = ttk.Frame(frame)
        btns.grid(row=6, column=0, columnspan=2, pady=(12, 0))
        ttk.Button(btns, text="OK", command=on_ok).pack(side="left", padx=4)
        ttk.Button(btns, text="Cancelar", command=on_cancel).pack(side="left", padx=4)

        win.bind("<Escape>", on_cancel)
        win.protocol("WM_DELETE_WINDOW", on_cancel)

        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{x}+{y}")

        win.grab_set()
        win.lift()
        win.focus_force()

        self.wait_window(win)
        return result["value"]

    def ask_geodata_destino(self, title, lat_inicial=None, lng_inicial=None, destino_inicial=""):
        """Sección 1 del plan de cierre de producción: editor de
        `poi.geodata` (latitud/longitud) + `poi.destino_ref`, mismo
        patrón de ventana que `ask_poi_padre()` (M7.4B/M7.5) -- combo
        de destino poblado EN VIVO desde UBIGUIA
        (`UbiguiaApiClient.listar_ciudades()`), consulta en un hilo de
        fondo para no congelar la ventana.

        Devuelve `{"lat": float|None, "lng": float|None, "destino_ref": str}`
        (`lat`/`lng` ambos `None` si se deja vacío -- nunca se completa
        con 0.0), o `None` si el usuario cancela."""
        win = tk.Toplevel(self)
        win.title(title)
        win.resizable(False, False)
        win.transient(self)

        frame = ttk.Frame(win, padding=12)
        frame.pack(fill="both", expand=True)

        lat_var = tk.StringVar(value="" if lat_inicial is None else str(lat_inicial))
        lng_var = tk.StringVar(value="" if lng_inicial is None else str(lng_inicial))
        destino_var = tk.StringVar(value=destino_inicial)
        destinos_por_nombre = {}  # nombre mostrado -> codigo

        ttk.Label(frame, text="Latitud (-90 a 90):").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=lat_var, width=20).grid(row=0, column=1, sticky="w", pady=2)
        ttk.Label(frame, text="Longitud (-180 a 180):").grid(row=1, column=0, sticky="w")
        ttk.Entry(frame, textvariable=lng_var, width=20).grid(row=1, column=1, sticky="w", pady=2)
        ttk.Label(frame, text="(dejar ambas vacías = sin coordenadas)", foreground="#666").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(0, 8),
        )

        ttk.Label(frame, text="Destino (ciudad):").grid(row=3, column=0, sticky="w")
        combo = ttk.Combobox(frame, state="disabled", width=30)
        combo.grid(row=3, column=1, sticky="w")

        ttk.Label(frame, text="Código:").grid(row=4, column=0, sticky="w")
        ttk.Label(frame, textvariable=destino_var, foreground="#555").grid(row=4, column=1, sticky="w")

        estado_var = tk.StringVar(value="")
        ttk.Label(frame, textvariable=estado_var, foreground="#a00", wraplength=320).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(4, 0),
        )

        def _on_combo_select(event=None):
            destino_var.set(destinos_por_nombre.get(combo.get(), ""))

        combo.bind("<<ComboboxSelected>>", _on_combo_select)

        def _limpiar_destino():
            combo.set("")
            destino_var.set("")

        def _cargar_ciudades():
            estado_var.set("Cargando ciudades de UBIGUIA...")
            resultado = {}

            def trabajar():
                try:
                    cliente = crear_cliente_desde_env()
                    resultado["ciudades"] = cliente.listar_ciudades()
                except (ErrorConfiguracionUbiguia, ErrorClienteUbiguia) as exc:
                    resultado["error"] = exc

            hilo = threading.Thread(target=trabajar, daemon=True)
            hilo.start()

            def verificar():
                if hilo.is_alive():
                    win.after(150, verificar)
                    return
                if "error" in resultado:
                    estado_var.set(f"No se pudo consultar UBIGUIA: {resultado['error']}")
                    return
                destinos_por_nombre.clear()
                for c in resultado["ciudades"]:
                    destinos_por_nombre[c.nombre] = c.codigo
                combo["values"] = sorted(destinos_por_nombre.keys())
                combo.config(state="readonly")
                estado_var.set("" if destinos_por_nombre else "UBIGUIA no tiene ninguna ciudad cargada todavía.")
                for nombre, codigo in destinos_por_nombre.items():
                    if codigo == destino_var.get():
                        combo.set(nombre)
                        break

            win.after(150, verificar)

        _cargar_ciudades()

        result = {"value": None}

        def on_ok(event=None):
            lat_txt, lng_txt = lat_var.get().strip(), lng_var.get().strip()
            if not lat_txt and not lng_txt:
                lat, lng = None, None
            elif not lat_txt or not lng_txt:
                messagebox.showwarning("Atención", "Completá latitud Y longitud juntas, o dejá ambas vacías.")
                return
            else:
                try:
                    lat, lng = float(lat_txt), float(lng_txt)
                except ValueError:
                    messagebox.showwarning("Atención", "Latitud y longitud deben ser números.")
                    return
                if not (-90 <= lat <= 90):
                    messagebox.showwarning("Atención", "La latitud debe estar entre -90 y 90.")
                    return
                if not (-180 <= lng <= 180):
                    messagebox.showwarning("Atención", "La longitud debe estar entre -180 y 180.")
                    return
            result["value"] = {"lat": lat, "lng": lng, "destino_ref": destino_var.get().strip()}
            win.destroy()

        def on_cancel(event=None):
            result["value"] = None
            win.destroy()

        btns = ttk.Frame(frame)
        btns.grid(row=6, column=0, columnspan=2, pady=(12, 0))
        ttk.Button(btns, text="Sin destino", command=_limpiar_destino).pack(side="left", padx=4)
        ttk.Button(btns, text="OK", command=on_ok).pack(side="left", padx=4)
        ttk.Button(btns, text="Cancelar", command=on_cancel).pack(side="left", padx=4)

        win.bind("<Escape>", on_cancel)
        win.protocol("WM_DELETE_WINDOW", on_cancel)

        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{x}+{y}")

        win.grab_set()
        win.lift()
        win.focus_force()

        self.wait_window(win)
        return result["value"]

    def edit_geodata_destino(self):
        """Sección 1 del plan de cierre de producción: botón "Ubicación"
        -- edita/persiste `lat`/`lng`/`destino_ref` de `poi.json` del
        POI seleccionado. No toca ningún otro campo."""
        path = self.selected_path()
        if not path:
            return
        actual = get_poi_geodata(path)
        lat_inicial, lng_inicial = actual if actual else (None, None)
        destino_inicial = get_poi_destino_ref(path)
        valor = self.ask_geodata_destino("Ubicación del POI", lat_inicial, lng_inicial, destino_inicial)
        if valor is None:
            return
        set_poi_geodata(path, valor["lat"], valor["lng"])
        set_poi_destino_ref(path, valor["destino_ref"])
        self.update_status()
        messagebox.showinfo("Listo", "Ubicación actualizada correctamente.")

    def select_poi_in_list(self, name):
        items = self.poi_list.get(0, tk.END)
        if name not in items:
            return
        idx = items.index(name)
        self.poi_list.selection_clear(0, tk.END)
        self.poi_list.selection_set(idx)
        self.poi_list.activate(idx)
        self.poi_list.see(idx)

    def new_poi(self):
        number = next_poi_number(list_pois(self.turismo_root(), self.country_var.get(), self.province_var.get(), self.city_var.get()))
        name = simpledialog.askstring("Nuevo POI", f"Número sugerido: {number}\n\nNombre:", parent=self)
        if not name:
            return
        category = self.ask_optional_text("Nuevo POI", "Categoría (opcional):")
        if category is None:
            return
        # M7.4B: "POI nuevo" -> poi_padre_codigo vacío (comportamiento de
        # siempre). "Contenido dentro de un POI existente" -> esta
        # carpeta en realidad representa una OBRA/ELEMENTO dentro de un
        # POI que YA EXISTE en UBIGUIA -- el Research Agent lo reutiliza
        # en vez de inventar un codigo nuevo. El selector consulta
        # UBIGUIA en vivo (UbiguiaApiClient.listar_pois()), sin que el
        # editor tenga que conocer el codigo de antemano.
        poi_padre_codigo = self.ask_poi_padre("Nuevo POI")
        if poi_padre_codigo is None:
            return
        try:
            created_name = f"{number}-{name.strip()}"
            create_poi(self.turismo_root(), self.country_var.get(), self.province_var.get(), self.city_var.get(), number, name, category, poi_padre_codigo)
            self.refresh_pois()
            self.select_poi_in_list(created_name)
            self.update_status()
            messagebox.showinfo("Listo", "POI creado correctamente.")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def edit_poi_padre_codigo(self):
        """M7.4B: permite corregir/informar `poi_padre_codigo` en un POI
        ya existente (por ejemplo, uno creado antes de este incremento,
        o donde no se conocía el POI padre al momento de crearlo)."""
        path = self.selected_path()
        if not path:
            return
        actual = get_poi_padre_codigo(path)
        valor = self.ask_poi_padre("Código del POI padre", valor_inicial=actual)
        if valor is None:
            return
        set_poi_padre_codigo(path, valor)
        self.update_status()
        messagebox.showinfo("Listo", "Código del POI padre actualizado correctamente." if valor.strip() else "Código del POI padre limpiado.")

    def edit_file(self, file_path: Path, title: str):
        file_path.parent.mkdir(parents=True, exist_ok=True)
        if not file_path.exists():
            file_path.write_text("", encoding="utf-8")

        content = file_path.read_text(encoding="utf-8", errors="replace")
        win = tk.Toplevel(self)
        win.title(title)
        win.geometry("900x650")

        text = ScrolledText(win, wrap="word", font=("Arial", 11))
        text.pack(fill="both", expand=True, padx=10, pady=10)
        text.insert("1.0", content)

        def save():
            file_path.write_text(text.get("1.0", "end-1c"), encoding="utf-8")
            self.update_status()
            messagebox.showinfo("Guardado", "Archivo guardado correctamente.")
            win.destroy()

        bar = ttk.Frame(win)
        bar.pack(fill="x", padx=10, pady=8)
        ttk.Button(bar, text="Guardar", command=save).pack(side="right", padx=4)
        ttk.Button(bar, text="Cancelar", command=win.destroy).pack(side="right", padx=4)

    def edit_master(self):
        path = self.selected_path()
        if not path:
            return
        master = find_master_file(path) or (path / POI_MASTER_FILE)
        if not master.exists():
            master.write_text(f"# POI MASTER\n\n# {poi_title(path.name)}\n", encoding="utf-8")
        self.edit_file(master, f"MASTER - {path.name}")

    def edit_text(self, lang):
        path = self.selected_path()
        if path:
            self.edit_file(path / lang / "texto.md", f"Texto {lang} - {path.name}")

    def open_images(self):
        path = self.selected_path()
        if path:
            folder = path / SHARED_IMAGES_FOLDER
            folder.mkdir(parents=True, exist_ok=True)
            open_folder(folder)

    def _codigos_entidad_del_poi_package(self, path: Path) -> list[str]:
        """Códigos de entidad conocidos (poi/obras/elementos/
        subelementos/personas/simbolos/relaciones) del
        `poi_package.json` ya ensamblado de este POI, para poblar el
        combo de `entidad_ref` del gestor de imágenes. `[]` si todavía
        no hay ningún `poi_package.json` (POI nuevo, sin investigar)."""
        paquete = adaptador_poi.leer_poi_package(path)
        if not paquete:
            return []
        codigos = [paquete["poi"]["codigo"]] if paquete.get("poi", {}).get("codigo") else []
        for coleccion in ("obras", "elementos", "subelementos", "personas", "simbolos", "relaciones"):
            codigos += [o["codigo"] for o in paquete.get(coleccion, []) if o.get("codigo")]
        return codigos

    def _copiar_imagen_local(self, origen: Path, carpeta_imagenes: Path) -> Path:
        """Copia `origen` dentro de `carpeta_imagenes` (la carpeta
        `imagenes/` ya existente del POI -- mismo almacenamiento que
        usa el botón "Imágenes" legado). Nunca sobrescribe un destino
        con contenido distinto: si el nombre ya existe con otro
        contenido, agrega un sufijo numérico. Si el nombre ya existe
        con el MISMO contenido, reutiliza el archivo existente (no
        duplica)."""
        import hashlib
        import shutil

        def _sha256(p: Path) -> str:
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for bloque in iter(lambda: f.read(65536), b""):
                    h.update(bloque)
            return h.hexdigest()

        carpeta_imagenes.mkdir(parents=True, exist_ok=True)
        nombre_base = "".join(c for c in origen.stem if c.isalnum() or c in "._- ") or "imagen"
        sufijo = origen.suffix.lower()
        destino = carpeta_imagenes / f"{nombre_base}{sufijo}"
        contador = 1
        while destino.exists() and _sha256(destino) != _sha256(origen):
            contador += 1
            destino = carpeta_imagenes / f"{nombre_base}_{contador}{sufijo}"
        if not destino.exists():
            shutil.copy2(origen, destino)
        return destino

    def manage_poi_images(self):
        """Bloque B del cierre de producción (sección 1.4/4 del plan
        de cierre): gestión mínima completa de `imagenes[]` -- incorporar
        una imagen local, previsualizarla, asociarla a una entidad,
        editar su metadata (autor/derechos/fuente/orden), eliminar la
        asociación (nunca el archivo físico) y persistir en
        `_research/imagenes.json` (lo mismo que exporta
        `imagenes.cargar_imagenes()` al `poi_package.json`)."""
        path = self.selected_path()
        if not path:
            return
        if not _PIL_DISPONIBLE:
            messagebox.showwarning(
                "Atención",
                "El paquete Pillow no está instalado -- el gestor funciona igual, "
                "pero sin previsualización de la imagen seleccionada.",
            )

        win = tk.Toplevel(self)
        win.title(f"Imágenes POI v1.0 — {path.name}")
        win.geometry("760x520")
        win.transient(self)

        entradas = imagenes_package.leer_entradas_crudas(path)
        codigos_entidad = self._codigos_entidad_del_poi_package(path)
        preview_img = {"ref": None}  # evita que el GC se lleve la imagen de Tk

        izquierda = ttk.Frame(win, padding=8)
        izquierda.pack(side="left", fill="y")
        ttk.Label(izquierda, text="Imágenes asociadas:").pack(anchor="w")
        lista = tk.Listbox(izquierda, width=34, height=20, exportselection=False)
        lista.pack(fill="y", expand=True)

        derecha = ttk.Frame(win, padding=8)
        derecha.pack(side="left", fill="both", expand=True)

        preview_label = ttk.Label(derecha, text="(sin previsualización)", anchor="center")
        preview_label.pack(fill="x", pady=(0, 8))

        form = ttk.Frame(derecha)
        form.pack(fill="x")

        entidad_var = tk.StringVar()
        descripcion_var = tk.StringVar()
        alt_var = tk.StringVar()
        autor_var = tk.StringVar()
        derechos_var = tk.StringVar()
        fuente_var = tk.StringVar()
        url_var = tk.StringVar()
        orden_var = tk.StringVar()
        archivo_local_var = tk.StringVar(value="(ninguno -- solo URL remota)")

        ttk.Label(form, text="Entidad (entidad_ref):").grid(row=0, column=0, sticky="w")
        combo_entidad = ttk.Combobox(form, textvariable=entidad_var, values=codigos_entidad, width=40)
        combo_entidad.grid(row=0, column=1, sticky="w", pady=2)

        ttk.Label(form, text="Descripción:").grid(row=1, column=0, sticky="w")
        ttk.Entry(form, textvariable=descripcion_var, width=50).grid(row=1, column=1, sticky="w", pady=2)

        ttk.Label(form, text="Texto alternativo:").grid(row=2, column=0, sticky="w")
        ttk.Entry(form, textvariable=alt_var, width=50).grid(row=2, column=1, sticky="w", pady=2)

        ttk.Label(form, text="Autor:").grid(row=3, column=0, sticky="w")
        ttk.Entry(form, textvariable=autor_var, width=50).grid(row=3, column=1, sticky="w", pady=2)

        ttk.Label(form, text="Derechos / licencia:").grid(row=4, column=0, sticky="w")
        ttk.Entry(form, textvariable=derechos_var, width=50).grid(row=4, column=1, sticky="w", pady=2)

        ttk.Label(form, text="Fuente (fuente_ref, opcional):").grid(row=5, column=0, sticky="w")
        ttk.Entry(form, textvariable=fuente_var, width=50).grid(row=5, column=1, sticky="w", pady=2)

        ttk.Label(form, text="URL remota (publicable):").grid(row=6, column=0, sticky="w")
        ttk.Entry(form, textvariable=url_var, width=50).grid(row=6, column=1, sticky="w", pady=2)

        ttk.Label(form, text="Orden:").grid(row=7, column=0, sticky="w")
        ttk.Entry(form, textvariable=orden_var, width=10).grid(row=7, column=1, sticky="w", pady=2)

        ttk.Label(form, text="Archivo local incorporado:").grid(row=8, column=0, sticky="w")
        ttk.Label(form, textvariable=archivo_local_var, foreground="#555").grid(row=8, column=1, sticky="w")

        ttk.Label(
            derecha,
            text="Sin URL remota, la imagen queda incorporada al proyecto pero NO es publicable todavía "
                 "(Validar lo marcará como error hasta que tenga un REMOTE_URL real).",
            foreground="#a00", wraplength=420, justify="left",
        ).pack(anchor="w", pady=(8, 0))

        def _refrescar_lista(seleccionar: int | None = None):
            lista.delete(0, tk.END)
            for e in entradas:
                lista.insert(tk.END, f"{e.get('codigo') or '(sin código)'} — {e.get('entidad_ref') or '(sin entidad)'}")
            if seleccionar is not None and 0 <= seleccionar < len(entradas):
                lista.selection_set(seleccionar)
                lista.activate(seleccionar)
                _cargar_formulario(seleccionar)

        def _mostrar_preview(archivo_local: str):
            if not archivo_local or not _PIL_DISPONIBLE:
                preview_label.configure(image="", text="(sin previsualización)")
                preview_img["ref"] = None
                return
            ruta = path / archivo_local
            if not ruta.is_file():
                preview_label.configure(image="", text="(archivo local no encontrado)")
                preview_img["ref"] = None
                return
            try:
                with Image.open(ruta) as im:
                    im = im.copy()
                im.thumbnail((360, 240))
                tkimg = ImageTk.PhotoImage(im)
            except Exception:
                preview_label.configure(image="", text="(no se pudo abrir la imagen)")
                preview_img["ref"] = None
                return
            preview_img["ref"] = tkimg  # mantener referencia viva
            preview_label.configure(image=tkimg, text="")

        def _cargar_formulario(indice: int):
            e = entradas[indice]
            entidad_var.set(e.get("entidad_ref", ""))
            descripcion_var.set(e.get("descripcion", ""))
            alt_var.set(e.get("alt", ""))
            autor_var.set(e.get("autor", ""))
            derechos_var.set(e.get("derechos", ""))
            fuente_var.set(e.get("fuente_ref", ""))
            url_var.set(e.get("url", ""))
            orden_var.set(str(e.get("orden", indice + 1)))
            archivo_local_var.set(e.get("archivo_local") or "(ninguno -- solo URL remota)")
            _mostrar_preview(e.get("archivo_local", ""))

        def _on_select(event=None):
            seleccion = lista.curselection()
            if seleccion:
                _cargar_formulario(seleccion[0])

        lista.bind("<<ListboxSelect>>", _on_select)

        def _indice_seleccionado() -> int | None:
            seleccion = lista.curselection()
            return seleccion[0] if seleccion else None

        def agregar_imagen_local():
            origen = filedialog.askopenfilename(
                title="Elegir imagen",
                filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.webp"), ("Todos los archivos", "*.*")],
            )
            if not origen:
                return
            origen = Path(origen)
            destino = self._copiar_imagen_local(origen, path / SHARED_IMAGES_FOLDER)
            archivo_local = destino.relative_to(path).as_posix()
            nueva = {
                "codigo": "", "entidad_ref": codigos_entidad[0] if codigos_entidad else "",
                "archivo_local": archivo_local, "url": "",
                "descripcion": "", "alt": "", "autor": "", "derechos": "", "fuente_ref": "",
                "orden": len(entradas) + 1,
            }
            entradas.append(nueva)
            imagenes_package.escribir_entradas(path, entradas)
            _refrescar_lista(seleccionar=len(entradas) - 1)

        def guardar_cambios():
            indice = _indice_seleccionado()
            if indice is None:
                messagebox.showwarning("Atención", "Seleccioná una imagen de la lista.")
                return
            if not entidad_var.get().strip():
                messagebox.showwarning("Atención", "La entidad asociada (entidad_ref) es obligatoria.")
                return
            try:
                orden = int(orden_var.get())
            except ValueError:
                messagebox.showwarning("Atención", "'Orden' debe ser un número entero.")
                return
            e = entradas[indice]
            e["entidad_ref"] = entidad_var.get().strip()
            e["descripcion"] = descripcion_var.get().strip()
            e["alt"] = alt_var.get().strip()
            e["autor"] = autor_var.get().strip()
            e["derechos"] = derechos_var.get().strip()
            e["fuente_ref"] = fuente_var.get().strip()
            e["url"] = url_var.get().strip()
            e["orden"] = orden
            if not (e.get("codigo") or "").strip():
                e["codigo"] = f"img-{e['entidad_ref']}-{indice + 1:02d}"
            imagenes_package.escribir_entradas(path, entradas)
            _refrescar_lista(seleccionar=indice)
            messagebox.showinfo("Listo", "Cambios guardados correctamente.")

        def eliminar_asociacion():
            indice = _indice_seleccionado()
            if indice is None:
                messagebox.showwarning("Atención", "Seleccioná una imagen de la lista.")
                return
            if not messagebox.askyesno(
                "Confirmar",
                "¿Eliminar esta asociación? El archivo local (si lo hay) NO se borra del disco.",
            ):
                return
            del entradas[indice]
            imagenes_package.escribir_entradas(path, entradas)
            preview_label.configure(image="", text="(sin previsualización)")
            preview_img["ref"] = None
            _refrescar_lista()

        botones = ttk.Frame(derecha)
        botones.pack(fill="x", pady=(16, 0))
        ttk.Button(botones, text="Agregar imagen local...", command=agregar_imagen_local).pack(side="left", padx=3)
        ttk.Button(botones, text="Guardar cambios", command=guardar_cambios).pack(side="left", padx=3)
        ttk.Button(botones, text="Eliminar asociación", command=eliminar_asociacion).pack(side="left", padx=3)
        ttk.Button(botones, text="Cerrar", command=win.destroy).pack(side="right", padx=3)

        _refrescar_lista(seleccionar=0 if entradas else None)

    def open_videos(self):
        path = self.selected_path()
        if path:
            folder = path / SHARED_VIDEOS_FOLDER
            folder.mkdir(parents=True, exist_ok=True)
            open_folder(folder)

    def open_audio(self, lang):
        path = self.selected_path()
        if path:
            folder = path / lang / AUDIO_FOLDER
            folder.mkdir(parents=True, exist_ok=True)
            open_folder(folder)

    def open_selected_folder(self):
        path = self.selected_path()
        if path:
            open_folder(path)

    def validate_selected(self):
        path = self.selected_path()
        if path:
            messagebox.showinfo("Validación", validate_text(path))

    def repair_current_city(self):
        city = self.current_city_path()
        if messagebox.askyesno("Confirmar", f"Reparar estructura de:\n{city}?"):
            report = repair_city(city)
            messagebox.showinfo("Reparación", "\n".join(report[:80]))
            self.refresh_all()

    def export_selected(self):
        paths = self.selected_paths()
        if not paths:
            messagebox.showwarning("Atención", "Seleccione uno o más POIs.")
            return

        zip_path = export_pois(
            project_root() / "export",
            Path(self.turismo_root()),
            self.country_var.get(),
            self.province_var.get(),
            self.city_var.get(),
            paths
        )

        images = sum(count_files(p / SHARED_IMAGES_FOLDER, {".jpg", ".jpeg", ".png",".jtif", ".webp"}) for p in paths)
        audios = sum(
            count_files(p / lang / AUDIO_FOLDER, {".mp3", ".wav", ".m4a"})
            for p in paths for lang in ["ESPAÑOL", "INGLES", "PORTUGUES"]
        )

        messagebox.showinfo(
            "Exportación correcta",
            f"{zip_path.name}\n\n"
            f"POIs: {len(paths)}\n"
            f"Imágenes: {images}\n"
            f"Audios: {audios}\n\n"
            f"Ubicación:\n{zip_path.parent}"
        )
        open_folder(project_root() / "export")
