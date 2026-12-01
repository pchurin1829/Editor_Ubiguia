from estado_poi import resumen_estado
from poi_manager import ensure_poi_structure


def apply_status_patch(EditorClass):
    """Panel "Estado del POI" (VIS-02): información real del modelo POI
    v1.0, separada de los archivos físicos y del flujo legado (ver
    `estado_poi.resumen_estado`)."""

    def update_status(self):
        names = self.selected_names()
        if not names:
            self.status_var.set("Seleccione un POI para ver su estado.")
            return

        path = self.current_city_path() / names[0]
        ensure_poi_structure(path)
        try:
            self.status_var.set(resumen_estado(path))
        except Exception as exc:  # noqa: BLE001 - un package corrupto no debe romper la ventana principal
            self.status_var.set(f"{path.name}\n\nNo se pudo leer el estado POI v1.0:\n{exc}")

    EditorClass.update_status = update_status
