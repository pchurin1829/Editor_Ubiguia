# Informe de cierre funcional y visual — Editor UBIGUIA POI v1.0

**Repositorio:** `C:\Proyectos\Editor_Ubiguia` · **Rama:** `main`
**Sesión:** nocturna autónoma, 2026-11-30/12-01
**Punto de partida:** `666a116` (protección de APIs) sobre `0470e34` y `f4734e4`.

Este documento es también el **checkpoint persistente** de la sesión: se
actualiza y commitea al cerrar cada bloque.

---

## Checkpoint (estado por bloque)

| Bloque | Estado | Commit |
|---|---|---|
| A — Protección de pruebas automatizadas | Ya implementado antes de esta sesión; reverificado (unittest y pytest) | `666a116` |
| F — Exportación POI v1.0 (VIS-16) | Completo (núcleo + botón en la interfaz) | `dc11ea0`, `2392ae1` |
| E — Audios POI v1.0 (Tarea 4) | Completo | `e8ac50e` |
| B — Ventanas (VIS-01/02/03/09/10) | Completo en ventana principal, imágenes, audios, editor de archivos y diálogos | `2392ae1` |
| D — Imágenes (VIS-14/15) | Completo | `2392ae1` |
| C — Edición de contenidos y entidades (VIS-04..06/11..13) | En curso | — |
| G — Integración y aceptación | Pendiente | — |
| H — Documentación y cierre | Pendiente | — |

## Hallazgos iniciales (verificados en código)

- **VIS-16:** el botón "Generar ZIP" llama a `zip_export.export_pois()`
  (exportador **legado**): comprime la carpeta completa del POI y cuenta
  archivos físicos de `imagenes/` y `<IDIOMA>/audio/`. El exportador POI
  v1.0 (`tools/exportar_entrega.py`) no estaba accesible desde la UI.
- **Sincronización multimedia:** el gestor de imágenes escribe solo
  `_research/imagenes.json`; `poi_package.json` incorporaba ese
  manifiesto únicamente al re-ejecutar la ETAPA 3, que además reconstruye
  los contenidos y descartaría las ediciones manuales.
- **VIS-02:** `status_patch.py` reemplaza el `update_status` de
  `ui_main.py`, por lo que las líneas de Ubicación/Destino no llegaban al
  panel; el panel mostraba solo indicadores del flujo legado.
- **VIS-15:** "Eliminar asociación" sí pide confirmación, pero con
  `messagebox` sin `parent`: el diálogo puede quedar detrás de la ventana
  de imágenes.
- **Bloque A:** `proteccion_api_real.py` activo; 12/12 pruebas OK bajo
  `unittest` y bajo `pytest` (con `ANTHROPIC_API_KEY` falsa de resguardo).
