# Informe de cierre funcional y visual — Editor UBIGUIA POI v1.0

**Repositorio:** `C:\Proyectos\Editor_Ubiguia` · **Rama:** `main`
**Sesión:** nocturna autónoma, 2026-11-30
**Punto de partida:** `666a116` (protección de APIs), sobre `0470e34` y `f4734e4`.

Este documento fue además el checkpoint persistente de la sesión.

---

## 1. Resultado por bloque

| Bloque | Estado | Commits |
|---|---|---|
| A — Protección de pruebas automatizadas | Ya implementado antes de la sesión; reverificado bajo unittest y pytest | `666a116` |
| F — Exportación POI v1.0 desde la interfaz | Completo | `dc11ea0`, `2392ae1` |
| E — Audios POI v1.0 (Tarea 4) | Completo | `e8ac50e` |
| B — Ventanas y menú | Completo | `2392ae1`, `6494e5a` |
| C — Edición de contenidos y entidades | Completo (con pendientes acotados, sección 4) | `6494e5a` |
| D — Imágenes | Completo | `2392ae1`, `033c196` |
| G — Integración y aceptación | Completo en entorno aislado; aceptación manual pendiente del usuario | `033c196`, `04e8472` |
| H — Documentación y Git | Completo | este commit |

## 2. Estado de las incidencias VIS

| VIS | Estado | Qué se hizo / evidencia |
|---|---|---|
| 01 Tamaño de pantalla | Resuelto | Acciones ancladas abajo (la lista se achica, los botones no); `minsize`; captura `bosque/02_principal_820x600.png` |
| 02 Estado del POI | Resuelto | `estado_poi.py`: ubicación, destino, contenidos por idioma, imágenes/audios asociados, pendientes de revisión, validación; archivos físicos y flujo legado aparte; avisa si la ubicación no está sincronizada |
| 03 Centrado de ventanas | Resuelto | `ventanas.preparar_ventana` (área de trabajo del monitor del padre vía Win32, nunca título fuera de pantalla) + ajuste global para todo `Toplevel`; capturas: todas las ventanas dentro de 1680×1010 |
| 04 Identificación descriptiva | Resuelto | `etiquetas_poi.py`: títulos/nombres con tipo; código en segundo plano |
| 05 Idiomas | Resuelto | Selector ES/EN/PT; solo cambia ese idioma; nunca traduce; solo el audio de ese idioma pasa a revisión |
| 06 Cancelación | Resuelto | "Descartar cambios" en contenidos, entidades, imágenes y audios |
| 07 Guardado con errores previos | Preservado | Comportamiento de `0470e34` intacto (pruebas existentes verdes) |
| 08 | No definida en el pedido | — |
| 09 Ventanas duplicadas | Resuelto | Una ventana por (tipo, POI): revisión, imágenes, audios, editor de archivo; Guardar / Guardar y cerrar / Cerrar; aviso de cambios al cambiar de elemento, idioma, colección y al cerrar; no sobrescribe si el archivo cambió (huella mtime+tamaño) |
| 10 Menú principal | Resuelto | Fila 1 POI + Contenido; fila 2 Exportar + Mantenimiento; `FilaAdaptable` reacomoda sin ocultar; ChatGPT y Motor conservados |
| 11 Mensajes | Resuelto | "Cambios guardados." + audio pendiente + cantidad de errores pendientes + "ver Validación" |
| 12 Edición de entidades | Resuelto con pendientes | Edición en obras, elementos, subelementos, personas, símbolos, historias, acontecimientos; creación de obras/elementos/personas/símbolos; eliminación solo sin referencias. Pendientes en sección 4 |
| 13 Paneles de selección | Resuelto | `PanedWindow` con separador; nombres completos; botones debajo de los campos; acciones no aplicables deshabilitadas |
| 14 Formulario de imágenes | Resuelto | Botones fijos al pie, preview adaptable, desplazamiento vertical, panel ancho, entidades con tipo y nombre; relaciones admitidas (verificado en `_resolver_entidad_ref` de UBIGUIA) |
| 15 Eliminación de asociaciones | Resuelto | La confirmación existía pero sin `parent` (podía quedar detrás de la ventana); ahora identifica la imagen, permite cancelar, conserva el archivo y bloquea si hay zonas/juegos dependientes |
| 16 Exportador desde la interfaz | Resuelto | Confirmado: "Generar ZIP" era el exportador legado. Ahora "Entrega POI v1.0…" (exportador existente, modo estricto) y "ZIP de respaldo (legado)" separados |

## 3. Funcionalidades implementadas

- **Entrega POI v1.0** (`tools/exportar_entrega.py`, modo `estricto`):
  20 campos en orden del contrato; `INFORME_VALIDACION.md` e
  `INSTRUCCIONES_IMPORTACION.md` con tamaño y SHA-256 en el MANIFEST;
  estado `LISTA_PARA_IMPORTAR` / `BORRADOR_NO_IMPORTABLE`. En la
  interfaz bloquea con motivos (errores de validación, imagen sin URL
  remota, audio `/uploads` sin MP3 local o con ruta distinta a la de
  instalación) y no genera nada.
- **Audios POI v1.0**: `gestion_audios.py` + `ui_audios.py` (reglas del
  contrato, incorporación a `<IDIOMA>/audio/`, duración real con
  `ffprobe`, ruta estándar `/uploads/poi-audios/<código>.mp3` solo por
  acción explícita, reproducir, revisión, eliminar con confirmación).
- **Sincronización local → POI_PACKAGE** (`multimedia.py`): imágenes,
  audios y ubicación/destino, sin re-ejecutar la ETAPA 3.
- **Ventanas comunes** (`ventanas.py`), **estado POI v1.0**
  (`estado_poi.py`), **imágenes** (`ui_imagenes.py`), **etiquetas**
  (`etiquetas_poi.py`).
- **Edición**: contenidos por idioma; entidades ampliadas
  (`ediciones_manuales.py`, `ui_investigacion.py`).
- **"Validar"** muestra la validación POI v1.0 y los requisitos de
  entrega (antes, solo el chequeo legado).

## 4. Pendientes

- **Hosting de imágenes** (dependencia externa): UBIGUIA solo admite
  `REMOTE_URL`; una imagen local no es importable hasta tener URL real.
  No se inventan URLs ni se modificó el backend.
- **VIS-12 acotado**: no se editan el `tipo` de catálogo de entidades
  existentes (reclasifica), las fechas de acontecimientos ni las
  relaciones; no se crean subelementos (catálogo `tipos_subelemento`
  vacío), historias, acontecimientos ni relaciones (requieren
  decisiones editoriales).
- La API pública de detalle de POI no expone imágenes (alcance de
  UBIGUIA). La importación de la imagen se verificó en la base aislada.
- Aceptación manual del usuario (sección 9).

## 5. Archivos

**Nuevos:** `src/ventanas.py`, `src/etiquetas_poi.py`, `src/estado_poi.py`,
`src/ui_audios.py`, `src/ui_imagenes.py`,
`src/motor_investigacion/poi_package/multimedia.py`,
`src/motor_investigacion/poi_package/gestion_audios.py`,
`tests/test_entrega_poi_v1.py`, `tests/test_gestion_audios.py`,
`tests/test_ventanas_e_interfaz.py`, `tests/test_edicion_idiomas_entidades.py`,
este informe, `Docs/evidencias/cierre_visual_poi_v1/`.

**Modificados:** `src/ui_main.py`, `src/ui_investigacion.py`,
`src/ui_chatgpt.py` (1 línea), `src/status_patch.py`,
`src/motor_investigacion/poi_package/ediciones_manuales.py`,
`src/motor_investigacion/poi_package/imagenes.py` (1 línea),
`tools/exportar_entrega.py`, `PROJECT_STATUS.md`,
`Docs/PLAN_CIERRE_PRODUCCION_POI_V1.md`,
`Docs/CHECKPOINT_CIERRE_PRODUCCION_POI_V1.md`,
`Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md`.

**No modificados:** contrato POI v1.0, backend y frontend de UBIGUIA,
`USAR_PROVEEDOR_REAL=True` (sigue sin commitear), carpetas ajenas de
`TURISMO/`, POI reales originales.

## 6. Pruebas (resultados reales)

- **Regresión final única** (`python -m unittest discover -s tests`,
  con `ANTHROPIC_API_KEY` falsa de resguardo): **515 pruebas, 0
  fallos** (antes: 430 con 10 fallos por `USAR_PROVEEDOR_REAL`).
- **Nuevas:** 10 de entrega/sincronización, 22 de audios (incluye
  duración real de un MP3 generado con ffmpeg local), 21 de ventanas/
  estado/imágenes, 17 de idiomas/entidades.
- **Pruebas visuales automatizadas reales** (Tkinter + captura de
  pantalla con Pillow, acciones invocadas por método, nunca
  "Investigar POI"): 13 capturas en
  `Docs/evidencias/cierre_visual_poi_v1/`. Detectaron y se corrigieron:
  POI y Contenido en filas distintas; botón "Audio PT" cortado a 820 px;
  botones de imágenes/audios fuera de la vista; lista de las pestañas de
  edición colapsada en 0 px.
- **Integración real aislada** (`127.0.0.1:8001` / `55432`, base
  `ubiguia_editor_integracion_test`, destino verificado antes de
  escribir) con la entrega del Paseo del Bosque generada desde la
  interfaz: 10 destinos (La Plata presente); validación remota OK;
  importación 191 creados; reimportación 0 creados / 191 reutilizados;
  publicación (8 contenidos); `GET /api/v1/pois/{codigo}` 200 con
  geodata y 2 audios; 2 audios servidos `audio/mpeg` con SHA-256 igual
  al MANIFEST; imagen presente en la base. Resultado:
  `Docs/evidencias/cierre_visual_poi_v1/resultado_integracion_bosque.json`.
  Detectó y se corrigieron dos defectos reales: la ubicación no llegaba
  al package exportado, y `fuente_ref` vacía se exportaba como `""`
  (UBIGUIA exige `null`).
- **Verificación independiente de la entrega:** MANIFEST ↔ archivos
  exactos (sin huérfanos), hashes y tamaños correctos, ZIP íntegro,
  package idéntico al del proyecto.

## 7. Commits y push

| Commit | Contenido |
|---|---|
| `dc11ea0` | Entrega estricta y sincronización multimedia |
| `e8ac50e` | Audios POI v1.0 + ventanas/etiquetas base |
| `2392ae1` | Ventana principal, estado, imágenes, exportación desde la interfaz |
| `e4fdfbc` | Checkpoint intermedio (push) |
| `6494e5a` | Edición por idioma y entidades |
| `033c196` | Ubicación/destino al package y a la entrega |
| `04e8472` | `fuente_ref` vacía como `null` |
| (este) | Documentación de cierre |

Push normal a `origin/main`, sin force push.

## 8. Decisiones tomadas

- La interfaz exporta solo entregas importables (modo estricto); el
  modo no estricto de la CLI marca `BORRADOR_NO_IMPORTABLE`.
- La ruta UBIGUIA de un audio nunca se completa sola: la ruta estándar
  de instalación es un botón explícito.
- La sincronización reemplaza a la re-ejecución de la ETAPA 3 para
  multimedia y ubicación, porque la ETAPA 3 descarta ediciones manuales.
- Las relaciones se mantienen como entidad asociable a imágenes
  (compatibles con el backend), al final de la lista.
- Las ventanas de trabajo no son "transient" (no tapan la principal);
  solo los diálogos modales.
- No se editan clasificaciones de catálogo de entidades existentes.
- El título de la ventana de revisión se conservó por compatibilidad
  con las pruebas existentes.

## 9. Pasos de aceptación manual

Seguir `Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md`, sección "Cierre visual
(2026-11-30)", pasos 1 a 7, sobre el proyecto aislado.

## 10. Estado del entorno al cierre

- Editor abierto sobre `C:\UBIGUIA_aislado\editor_pruebas_visuales\TURISMO`
  (`config.local.json` apunta ahí; respaldo de la configuración
  original en `config.local.json.backup` del mismo directorio).
- Servicios aislados **detenidos** (55432 y 8001). Reinicio:
  `pg_ctl start …` + `iniciar_backend_aislado.ps1` (guía, sección 5).
- PostgreSQL de producción (5432) corriendo como antes; no se tocó.
  Backend 8000 no se usó.
- En la base aislada `ubiguia_editor_integracion_test` quedó publicado
  el Paseo del Bosque (solo entorno de prueba).
