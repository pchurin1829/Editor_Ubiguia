"""Mecanismo común de ventanas secundarias del Editor (VIS-01/03/09).

- `preparar_ventana()`: tamaño y posición de una ventana secundaria,
  centrada respecto de la ventana que la abre y siempre completa dentro
  del área de trabajo del monitor donde está esa ventana (excluye la
  barra de tareas; soporta varios monitores y coordenadas negativas).
- `instalar_ajuste_global()`: red de seguridad para cualquier
  `Toplevel` que no pase por `preparar_ventana()` (incluidas ventanas
  futuras): al mostrarse por primera vez se reubica dentro del área
  visible.
- `abrir_unica()`: una sola instancia por clave (p. ej. tipo de ventana
  + POI); si ya existe, se trae al frente.
- `MarcoDesplazable`: contenido con barra de desplazamiento vertical
  cuando no entra en el espacio disponible.
- `huella_archivo()`: detecta si un archivo cambió desde que una ventana
  lo leyó (evita sobrescribir con información desactualizada).

La geometría se calcula con `calcular_geometria()`, función pura y
probada sin interfaz.
"""
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

MARGEN = 8
# Alto/ancho aproximado de la decoración de Windows (barra de título y
# bordes) cuando todavía no se puede medir: `geometry()` fija el área
# cliente, no la ventana completa.
DECORACION_ALTO = 40
DECORACION_ANCHO = 16


def calcular_geometria(area, padre, ancho, alto, *, decoracion=(DECORACION_ANCHO, DECORACION_ALTO), margen=MARGEN):
    """`area` = (izq, arriba, der, abajo) del área de trabajo visible;
    `padre` = (x, y, ancho, alto) de la ventana que abre, o `None`.
    Devuelve `(ancho, alto, x, y)`: tamaño recortado para que la ventana
    completa (con decoración) entre en el área, centrada sobre el padre
    y desplazada lo necesario para no salir del área. La barra de
    título nunca queda fuera de pantalla (y >= arriba del área)."""
    izq, arriba, der, abajo = area
    deco_w, deco_h = decoracion
    disp_w = max(1, der - izq - 2 * margen)
    disp_h = max(1, abajo - arriba - 2 * margen)
    ancho = max(1, min(int(ancho), disp_w - deco_w))
    alto = max(1, min(int(alto), disp_h - deco_h))
    total_w, total_h = ancho + deco_w, alto + deco_h

    if padre is not None:
        px, py, pw, ph = padre
        x = px + (pw - total_w) // 2
        y = py + (ph - total_h) // 2
    else:
        x = izq + (der - izq - total_w) // 2
        y = arriba + (abajo - arriba - total_h) // 2

    x = min(max(x, izq + margen), der - margen - total_w)
    y = min(max(y, arriba + margen), abajo - margen - total_h)
    return ancho, alto, x, y


def _area_trabajo_windows(x: int, y: int):
    try:
        import ctypes
        from ctypes import wintypes

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT),
                        ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]

        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.MonitorFromPoint.restype = wintypes.HANDLE
        user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
        monitor = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # MONITOR_DEFAULTTONEAREST
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if not monitor or not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return None
        r = info.rcWork
        return (r.left, r.top, r.right, r.bottom)
    except Exception:  # noqa: BLE001 - sin Win32 disponible se usa el fallback de Tk
        return None


def area_trabajo(widget, x: int | None = None, y: int | None = None):
    """Área de trabajo del monitor que contiene el punto (x, y) -- por
    defecto, el centro de `widget`. Fallback: pantalla principal de Tk."""
    if x is None or y is None:
        x = widget.winfo_rootx() + widget.winfo_width() // 2
        y = widget.winfo_rooty() + widget.winfo_height() // 2
    if sys.platform == "win32":
        area = _area_trabajo_windows(x, y)
        if area:
            return area
    return (0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight())


def _rect_padre(padre):
    if padre is None:
        return None
    try:
        top = padre.winfo_toplevel()
        if not top.winfo_viewable():
            return None
        return (top.winfo_rootx(), top.winfo_rooty(), top.winfo_width(), top.winfo_height())
    except tk.TclError:
        return None


def preparar_ventana(win, padre=None, ancho=None, alto=None, *, minimo=(320, 160), redimensionable=True, modal=False):
    """Dimensiona y posiciona `win` (ya construida) antes de mostrarla.
    `ancho`/`alto` = tamaño deseado (si se omiten, el requerido por el
    contenido). Nunca queda más grande que el área visible ni fuera de
    ella. `modal=True` agrega `transient`+`grab_set`."""
    win.withdraw()
    win.update_idletasks()
    ancho = ancho or win.winfo_reqwidth()
    alto = alto or win.winfo_reqheight()
    rect = _rect_padre(padre)
    if rect:
        area = area_trabajo(padre, rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    else:
        area = area_trabajo(win, win.winfo_pointerx(), win.winfo_pointery())
    w, h, x, y = calcular_geometria(area, rect, ancho, alto)
    win.geometry(f"{w}x{h}+{x}+{y}")
    if minimo:
        win.minsize(min(minimo[0], w), min(minimo[1], h))
    win.resizable(redimensionable, redimensionable)
    # Solo los diálogos modales quedan "pegados" encima de su ventana
    # padre; las ventanas de trabajo no modales no deben taparla.
    if modal and padre is not None:
        try:
            win.transient(padre.winfo_toplevel())
        except tk.TclError:
            pass
    win._ubiguia_ajustada = True
    win.deiconify()
    win.lift()
    if modal:
        win.grab_set()
    try:
        win.focus_force()
    except tk.TclError:
        pass
    return win


def reajustar_al_contenido(win, padre=None) -> None:
    """Recalcula el tamaño de una ventana ya visible cuando su contenido
    creció (p. ej. apareció un mensaje de error) y la vuelve a centrar
    sobre su padre dentro del área visible. Nunca la achica por debajo
    de su tamaño actual."""
    try:
        win.update_idletasks()
        ancho = max(win.winfo_width(), win.winfo_reqwidth())
        alto = max(win.winfo_height(), win.winfo_reqheight())
        rect = _rect_padre(padre)
        area = area_trabajo(padre if rect else win, *((rect[0] + rect[2] // 2, rect[1] + rect[3] // 2) if rect
                                                    else (win.winfo_rootx(), win.winfo_rooty())))
        w, h, x, y = calcular_geometria(area, rect, ancho, alto)
        win.geometry(f"{w}x{h}+{x}+{y}")
    except tk.TclError:
        pass


def _ajustar_al_mostrar(event):
    win = event.widget
    if not isinstance(win, tk.Toplevel) or getattr(win, "_ubiguia_ajustada", False):
        return
    win._ubiguia_ajustada = True
    try:
        win.update_idletasks()
        padre = win.master if isinstance(win.master, tk.Misc) else None
        rect = _rect_padre(padre)
        cx = win.winfo_rootx() + win.winfo_width() // 2
        cy = win.winfo_rooty() + win.winfo_height() // 2
        area = area_trabajo(win, *(rect[0] + rect[2] // 2, rect[1] + rect[3] // 2) if rect else (cx, cy))
        deco_w = max(0, win.winfo_rootx() - win.winfo_x()) * 2 or DECORACION_ANCHO
        deco_h = max(0, win.winfo_rooty() - win.winfo_y()) + 8 or DECORACION_ALTO
        w, h, x, y = calcular_geometria(area, rect, win.winfo_width(), win.winfo_height(), decoracion=(deco_w, deco_h))
        win.geometry(f"{w}x{h}+{x}+{y}")
    except tk.TclError:
        pass


def instalar_ajuste_global(root) -> None:
    """Toda ventana `Toplevel` que se muestre sin `preparar_ventana()`
    se reubica (una sola vez) dentro del área visible, centrada sobre
    su ventana padre."""
    root.bind_class("Toplevel", "<Map>", _ajustar_al_mostrar, add="+")


def abrir_unica(registro: dict, clave, crear):
    """Si ya hay una ventana viva para `clave`, la trae al frente y la
    devuelve; si no, la crea con `crear()` y la registra."""
    existente = registro.get(clave)
    if existente is not None:
        try:
            if existente.winfo_exists():
                existente.deiconify()
                existente.lift()
                existente.focus_force()
                return existente
        except tk.TclError:
            pass
        registro.pop(clave, None)
    win = crear()
    if win is None:
        return None
    registro[clave] = win
    win.bind("<Destroy>", lambda e, w=win: registro.pop(clave, None) if e.widget is w else None, add="+")
    return win


def botonera(master, filas) -> ttk.Frame:
    """Botones en varias filas (nunca una fila más ancha que el panel):
    `filas` = [[(texto, comando), ...], ...]. Devuelve el frame; cada
    botón queda accesible en `frame.botones[texto]`."""
    marco = ttk.Frame(master)
    marco.botones = {}
    for fila in filas:
        f = ttk.Frame(marco)
        f.pack(anchor="w", pady=2)
        for texto, comando in fila:
            b = ttk.Button(f, text=texto, command=comando)
            b.pack(side="left", padx=(0, 6))
            marco.botones[texto] = b
    return marco


def ajustar_texto_al_ancho(contenedor, etiquetas, margen=24) -> None:
    """Las etiquetas largas se reacomodan al ancho real del contenedor."""
    def _ajustar(event):
        for etiqueta in etiquetas:
            etiqueta.configure(wraplength=max(200, event.width - margen))
    contenedor.bind("<Configure>", _ajustar, add="+")


def ubicar_separador(paned, win, proporcion=0.42) -> None:
    """Posición inicial del separador de un PanedWindow horizontal."""
    # Se ubica la primera vez que el propio panel tiene ancho real (una
    # pestaña todavía no visible mide 1 px: ubicarlo antes dejaba el
    # panel izquierdo colapsado en 0).
    estado = {"hecho": False}

    def _ubicar(ancho):
        try:
            paned.sashpos(0, max(160, int(ancho * proporcion)))
        except tk.TclError:
            pass

    def _al_configurar(event):
        if estado["hecho"] or event.width <= 1:
            return
        estado["hecho"] = True
        identificador = paned.after_idle(lambda: _ubicar(event.width))
        paned.bind("<Destroy>", lambda _e: _cancelar(paned, identificador), add="+")

    paned.bind("<Configure>", _al_configurar, add="+")


def _cancelar(win, identificador) -> None:
    try:
        win.after_cancel(identificador)
    except (tk.TclError, ValueError):
        pass


def huella_archivo(ruta) -> tuple | None:
    """(mtime_ns, tamaño) de `ruta`, o `None` si no existe."""
    ruta = Path(ruta)
    try:
        st = ruta.stat()
    except FileNotFoundError:
        return None
    return (st.st_mtime_ns, st.st_size)


class FilaAdaptable(ttk.Frame):
    """Distribuye grupos de izquierda a derecha respetando los saltos de
    fila pedidos (`nueva_fila=True`) y pasando un grupo a la fila
    siguiente cuando no entra en el ancho disponible (VIS-10): nunca
    oculta ni recorta un grupo."""

    def __init__(self, master, separacion=6, **kw):
        super().__init__(master, **kw)
        self._items = []
        self._sep = separacion
        self.bind("<Configure>", lambda _e: self._reubicar())

    def agregar(self, widget, nueva_fila=False):
        self._items.append((widget, nueva_fila))
        self._reubicar()

    def filas(self) -> list[list]:
        """Distribución actual (lista de filas con sus widgets)."""
        return self._distribuir(max(self.winfo_width(), 1))

    def _distribuir(self, ancho):
        filas, actual, x = [], [], 0
        for widget, nueva in self._items:
            req = widget.winfo_reqwidth() + self._sep
            if actual and (nueva or (ancho > 1 and x + req > ancho)):
                filas.append(actual)
                actual, x = [], 0
            actual.append(widget)
            x += req
        if actual:
            filas.append(actual)
        return filas

    def _reubicar(self):
        ancho = self.winfo_width()
        if ancho <= 1:
            ancho = 0  # todavía sin mapear: solo saltos explícitos
        y = 0
        for fila in self._distribuir(ancho):
            x, alto = 0, 0
            for widget in fila:
                widget.place(x=x, y=y)
                x += widget.winfo_reqwidth() + self._sep
                alto = max(alto, widget.winfo_reqheight())
            y += alto + self._sep
        if int(str(self.cget("height") or 0)) != y:
            self.configure(height=y)


class MarcoDesplazable(ttk.Frame):
    """Frame con desplazamiento vertical. Poner los widgets dentro de
    `.interior`. La rueda del mouse desplaza mientras el puntero está
    encima."""

    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        self.barra = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.barra.set)
        self.interior = ttk.Frame(self.canvas)
        self._ventana = self.canvas.create_window((0, 0), window=self.interior, anchor="nw")
        self.barra.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.interior.bind("<Configure>", self._al_cambiar_interior)
        self.canvas.bind("<Configure>", self._al_cambiar_canvas)
        self.bind_all_rueda()

    def _al_cambiar_interior(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.configure(height=min(self.interior.winfo_reqheight(), 10000))

    def _al_cambiar_canvas(self, event):
        self.canvas.itemconfigure(self._ventana, width=event.width)

    def bind_all_rueda(self):
        def _rueda(event):
            if self.canvas.yview() == (0.0, 1.0):
                return
            self.canvas.yview_scroll(int(-event.delta / 120) or (-1 if event.delta > 0 else 1), "units")

        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", _rueda))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))
