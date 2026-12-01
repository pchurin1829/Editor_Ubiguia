# Informe — Segundo ciclo de correcciones visuales (2026-12-01)

**Repositorio:** `C:\Proyectos\Editor_Ubiguia` · **Rama:** `main` · **Punto de partida:** `14e0237`
**Proyecto de pruebas:** `C:\UBIGUIA_aislado\editor_pruebas_visuales\TURISMO`

Protección de APIs reverificada antes de toda prueba (12/12 bajo
unittest y bajo pytest). Todas las pruebas usaron mocks y datos locales,
con `ANTHROPIC_API_KEY` falsa de resguardo. **No hubo llamadas reales a
ningún proveedor.**

## 1. Incidencias reproducidas y causas confirmadas

### 1.1 Escritura cruzada entre idiomas (PRIORIDAD ALTA) — confirmada en el JSON

Evidencia en la copia `03-Paseo del Bosque (copia de prueba)` (respaldo:
`C:\UBIGUIA_aislado\editor_pruebas_visuales\_evidencia_escritura_cruzada_20261201`),
contenido `cont-principal-bosque`, campos afectados:

| Campo | Valor persistido |
|---|---|
| `titulo.en` | `titulo ingles` (correcto) |
| `titulo.pt` | `titulo ingles` (**escrito por error**) |
| `texto.en` | versión anterior, sin `TEST SIN GUARDAR` |
| `texto.pt` | texto inglés + ` TEST SIN GUARDAR` (**escrito por error**) |

**Causa:** el radiobutton de idioma está ligado a `idioma_var`, que Tk
actualiza ANTES de ejecutar el comando. Al responder "Sí" en el diálogo
de cambios pendientes, `guardar()` tomaba el idioma de `idioma_var`
(el idioma solicitado) y escribía el formulario del idioma anterior en
el nuevo. Lo mismo afectaba a la carga del formulario, a los avisos y a
"Marcar audio como revisado" (la revisión caía en el audio del otro
idioma). Reproducido con pruebas sobre el código anterior: EN→PT con
"Sí" persistía exactamente `texto.pt = "Text EN. TEST SIN GUARDAR"`;
PT→ES con "Sí" sobrescribía el español.

**Mismo patrón, segundo defecto (confirmado):** "Cancelar" al cambiar de
contenido o de entidad recargaba el formulario desde el JSON y
descartaba las modificaciones pendientes. Imágenes y Audios no estaban
afectados (verificado con prueba en Audios: el diálogo aparece y la
modificación se conserva).

No se reparó automáticamente el contenido de la copia 03 (podría
eliminar traducciones legítimas): queda como evidencia.

### 1.2 Ventana "Ubicación del POI" sin botones con UBIGUIA detenido

**Causa:** el diálogo se dimensionaba al crearse (no redimensionable) y
los botones estaban en la última fila del grid; el mensaje de error de
conexión (con el texto técnico `WinError 10061`) llegaba después desde
el hilo de consulta, agrandaba el contenido y dejaba los botones fuera.
Medición con el código anterior: botones visibles = No; `WinError`
visible al usuario = Sí. El diálogo "POI padre" tenía el mismo patrón.

## 2. Correcciones

| Corrección | Commit |
|---|---|
| El idioma CARGADO en el formulario es la única fuente para guardar, cargar, avisos y revisión de audio; el selector solo expresa el idioma solicitado y se restaura al cancelar o si falla el guardado. Cancelar al cambiar de contenido/entidad ya no recarga el formulario. | `801acf5` |
| Botones anclados al pie en Ubicación y POI padre; reajuste centrado al contenido (`ventanas.reajustar_al_contenido`); mensaje «UBIGUIA no está disponible. Se conserva el destino previamente asignado.»; detalle técnico solo al registro `editor_ubiguia`; destino conservado y coordenadas guardables sin backend. | `a9dee03` |
| Pruebas de estabilidad: las ventanas no cambian de posición ni tamaño al guardar o cambiar de idioma. | `67c7f83` |

Comportamiento resultante al cambiar de idioma con cambios pendientes:
**Sí** guarda solo en el idioma de origen y, si tuvo éxito, carga el
solicitado; **No** descarta y carga el solicitado sin escribir nada;
**Cancelar** permanece en el idioma de origen con los cambios y el
selector restaurado. Un idioma sin contenido se muestra vacío (nunca se
copia otro idioma).

## 3. Archivos modificados

`src/ui_investigacion.py`, `src/ui_main.py`, `src/ventanas.py`;
pruebas nuevas `tests/test_cambio_idioma_pendiente.py`,
`tests/test_dialogo_ubicacion.py`; casos agregados en
`tests/test_gestion_audios.py` y `tests/test_ventanas_e_interfaz.py`;
documentación (`PROJECT_STATUS.md`, `Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md`,
este informe) y evidencias en `Docs/evidencias/segundo_ciclo_20261201/`.

Fuera del repositorio: `C:\UBIGUIA_aislado\editor_pruebas_visuales\preparar_copias_prueba.py`
ahora nunca regenera la copia 03 (evidencia) y crea la copia limpia 04.

## 4. Pruebas ejecutadas (solo las relacionadas)

- `test_cambio_idioma_pendiente` (15): EN→PT y PT→ES con Sí/No/Cancelar,
  cambio sin modificaciones, fallo de guardado, persistencia
  independiente de títulos y textos ES/EN/PT con cierre y reapertura,
  cambio de contenido con Sí/No/Cancelar, Cancelar en entidades,
  revisión de audio por idioma, ventana estable. Todas verifican el JSON
  persistido. Con el código anterior fallaban 4 (las de escritura
  cruzada y revisión de audio).
- `test_dialogo_ubicacion` (4): backend no disponible (con y sin
  destino previo, OK y Cancelar) y backend disponible simulado; botones
  visibles, centrado sobre el padre, mensaje sin detalle técnico,
  detalle en el registro. Con el código anterior fallaban 3.
- Módulos de interfaz relacionados (`test_ventanas_e_interfaz`,
  `test_gestion_audios`, `test_edicion_idiomas_entidades`,
  `test_ui_investigacion`): **137 pruebas, 0 fallos** en la última corrida.
- No se repitió la regresión completa de 515 pruebas.

## 5. Evidencias de persistencia por idioma

`Docs/evidencias/segundo_ciclo_20261201/persistencia_por_idioma.json`:
tus pasos exactos (título y texto en inglés, guardar, ES y vuelta a EN,
agregar `TEST SIN GUARDAR`, pedir Portugués) repetidos con la ventana
real sobre copias temporales de la 04:

| Respuesta | Selector | Formulario | JSON |
|---|---|---|---|
| Sí | Portugués | vacío | `texto.en` con `TEST SIN GUARDAR`; sin clave `pt` |
| No | Portugués | vacío | `texto.en` sin `TEST SIN GUARDAR`; sin clave `pt` |
| Cancelar | Inglés | inglés con `TEST SIN GUARDAR` | sin cambios; sin clave `pt` |

## 6. Capturas

- `Docs/evidencias/segundo_ciclo_20261201/08_ubicacion_ubiguia_no_disponible.png`:
  Ubicación con el backend detenido, destino conservado, 3 botones visibles.
- `Docs/evidencias/segundo_ciclo_20261201/09_contenido_ingles_vacio_sin_copiar.png`:
  inglés sin texto se muestra vacío, sin copiar el español.

## 7. Pendientes

- Aceptación manual del usuario de ambas correcciones (no aprobadas
  todavía).
- La prueba manual de creación de una nueva obra quedó iniciada: no se
  considera aprobada ni defectuosa.
- Con UBIGUIA detenido, el combo de destino muestra el código (no el
  nombre de la ciudad), porque el nombre solo se obtiene de UBIGUIA.
- Fuera de alcance de este ciclo: VIS-08, nuevas funciones de VIS-12,
  hosting de imágenes.

## 8. Punto exacto para continuar mañana

Editor abierto con `04-Paseo del Bosque (copia limpia idiomas)`
seleccionado. Seguir `Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md`, sección
"Segundo ciclo (2026-12-01)": primero el paso 1 (idiomas con Sí/No/
Cancelar en la 04), después Ubicación sin backend (paso 2) y luego
retomar la creación de una nueva obra que quedó iniciada.
