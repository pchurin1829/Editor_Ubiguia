# Guía de pruebas visuales — Cierre de producción POI v1.0

## Etapa cerrada (2026-12-01)

Etapa POI v1.0 cerrada formalmente: `Docs/ACTA_CIERRE_ETAPA_POI_V1_20261201.md`.
Pendientes: `Docs/PENDIENTES_POST_CIERRE_POI_V1.md`. La configuración
habitual del Editor fue restaurada (TURISMO real); para volver a usar el
proyecto aislado de pruebas, copiar
`C:\UBIGUIA_aislado\editor_pruebas_visuales\config.local.json.pruebas_aisladas_20261201`
sobre `config.local.json`.

## Estado al 2026-12-01: aceptación e integración cerradas

El usuario aprobó las pruebas manuales del segundo ciclo (idiomas,
Ubicación sin backend, creación/eliminación de obras, audios,
generación de la entrega). La prueba final de integración con ese ZIP
real quedó **APROBADA CON LIMITACIONES**:
`Docs/INFORME_CIERRE_INTEGRACION_EDITOR_UBIGUIA_20261201.md`. Las
secciones siguientes quedan como referencia para repetir pruebas.

## Segundo ciclo (2026-12-01)

Detalle en `Docs/INFORME_SEGUNDO_CICLO_VISUAL_20261201.md`. Usar
`04-Paseo del Bosque (copia limpia idiomas)` (la `03` conserva la
evidencia del defecto de idiomas: no usarla para estas pruebas).

1. **Idiomas con cambios pendientes.** "Revisar investigación" →
   "Editar contenido" → contenido Principal → Inglés: escribir título y
   texto, "Guardar cambios". Pasar a Español y volver a Inglés (deben
   estar). Agregar "TEST SIN GUARDAR" y pulsar Portugués:
   - **Cancelar**: queda en Inglés con el texto agregado.
   - Repetir con **No**: pasa a Portugués vacío; al volver a Inglés, el
     texto NO tiene "TEST SIN GUARDAR".
   - Repetir con **Sí**: pasa a Portugués vacío; Inglés sí lo tiene.
   - Comprobar en la pestaña POI_PACKAGE que nunca aparece texto en
     `"pt"` que no hayas escrito en Portugués.
   - Mismo criterio al cambiar de contenido en la lista con cambios
     pendientes (Cancelar conserva lo escrito).
2. **Ubicación sin UBIGUIA** (backend detenido, estado actual): botón
   "Ubicación": se ven Latitud/Longitud, el destino asignado, el mensaje
   «UBIGUIA no está disponible. Se conserva el destino previamente
   asignado.» y los botones Sin destino / OK / Cancelar. Cambiar la
   latitud y OK: se guarda sin perder el destino.
3. **Creación de una nueva obra** (quedó iniciada): "Editar entidades" →
   Obras → "Nueva entidad…".

## Cierre visual (2026-11-30) — aceptación de lo nuevo

Solo lo nuevo de esta sesión; lo ya aprobado (VIS-07, imágenes básicas)
no se repite. El Editor abre sobre el proyecto aislado
`C:\UBIGUIA_aislado\editor_pruebas_visuales\TURISMO`
(`_PRUEBAS / _PRUEBAS / _PRUEBAS`):

- `01-POI de Prueba Visual (Bloques A-D)`: tu POI de prueba (tu
  evidencia está respaldada en `_respaldo_evidencia_usuario_20261130`).
- `02-Copia automatizada (Prueba Visual)`: copia con errores conocidos
  (audio con ruta local, imagen sin URL) para probar bloqueos.
- `03-Paseo del Bosque (copia de prueba)`: POI real con 2 audios y 1
  imagen reales de Recorrido 02 — exportable.

Si faltan las copias: `python C:\UBIGUIA_aislado\editor_pruebas_visuales\preparar_copias_prueba.py`
(`--forzar` las regenera; nunca toca el POI 01 ni los originales).

1. **Ventana principal (VIS-01/02/10).** Seleccionar `03-Paseo del
   Bosque`. Comprobar: fila 1 = POI + Contenido, fila 2 = Exportar +
   Mantenimiento; panel "Estado del POI" con ubicación, destino,
   contenidos por idioma, imágenes/audios asociados y validación, y
   aparte "Archivos en la carpeta" y "Flujo legado". Achicar la
   ventana: los grupos bajan de fila, ningún botón queda cortado.
2. **Audios POI v1.0 (Tarea 4).** Botón "Audios POI v1.0". Ver los 2
   audios del Bosque como "publicable". "Nuevo audio" → elegir
   contenido/idioma → "Elegir MP3 e incorporar…" (cualquier MP3) →
   la duración se mide sola → "Guardar cambios". Probar "Reproducir /
   abrir", "Descartar cambios", cerrar con cambios (pregunta) y
   "Eliminar asociación…" (pide confirmación; el MP3 no se borra).
   Pulsar otra vez "Audios POI v1.0": debe traer la MISMA ventana.
3. **Imágenes POI v1.0 (VIS-14/15).** Botones siempre visibles abajo;
   entidad con nombre descriptivo; "Eliminar asociación…" identifica
   la imagen y permite cancelar.
4. **Validar (POI v1.0).** En `02-Copia automatizada`: muestra "NO
   importable" con los motivos. En `03-Paseo del Bosque`: "LISTO PARA
   UNA ENTREGA IMPORTABLE".
5. **Entrega POI v1.0 (VIS-16).** En `02`: "Entrega POI v1.0 bloqueada"
   con los motivos, sin generar nada. En `03`: "LISTA PARA IMPORTAR",
   abre `export\entregas_poi_v1\<fecha>\` con carpeta + ZIP
   (`poi_packages/`, `audios/`, `imagenes/`, `MANIFEST.json`,
   `INFORME_VALIDACION.md`, `INSTRUCCIONES_IMPORTACION.md`,
   `ATRIBUCIONES.md`, `README.md`). "ZIP de respaldo (legado)" es otra
   cosa: copia de carpetas, no importable.
6. **Edición (VIS-04/05/06/12/13).** "Revisar investigación" en `03` →
   "Editar contenido": lista con títulos, selector Español/Inglés/
   Portugués (cambiar a Inglés muestra texto vacío y el aviso "no se
   traduce automáticamente"); editar, cambiar de contenido sin guardar
   (pregunta), "Descartar cambios". "Editar entidades": combo de
   colecciones con cantidades, "Nueva entidad…", "Eliminar entidad…"
   (se niega si la entidad está referenciada).
7. **Ventanas (VIS-03/09).** Toda ventana aparece centrada sobre la
   principal y completa dentro de la pantalla; volver a pulsar un botón
   trae la ventana abierta en vez de duplicarla.

Evidencia automatizada de cada pantalla:
`Docs/evidencias/cierre_visual_poi_v1/` (capturas reales de Tkinter).

**Para quién:** el usuario, al volver de esta sesión nocturna. Permite
probar las funcionalidades nuevas (Bloques A-D del
`Docs/PLAN_CIERRE_PRODUCCION_POI_V1.md`) sin tener que leer código.

**Limitación conocida:** Editor UBIGUIA es una aplicación de
escritorio Tkinter, no una app web — no hay navegador que automatizar
con Playwright. Las capturas de este cierre se limitan a una captura
real de la ventana principal recién abierta (`Docs/evidencias/
cierre_produccion_poi_v1/01_ventana_principal_con_botones_nuevos.png`).
El resto de esta guía es para que **vos** la sigas a mano, paso a paso.

---

## 1. Cómo iniciar el Editor

```powershell
cd C:\Proyectos\Editor_Ubiguia
python src\main.py
```

No requiere entorno virtual (usa el Python del sistema; `pip install
-r requirements.txt` si falta alguna dependencia — `Pillow` se agregó
en el Bloque B, para la previsualización de imágenes).

No hace falta ninguna URL ni servidor: es una ventana de escritorio.

## 2. Proyecto de prueba ya preparado

Ya existe un POI de prueba completo (con los cuatro bloques nuevos
ejercitados) dentro de la carpeta TURISMO real del proyecto, listo
para abrir:

- **País:** `_PRUEBAS`
- **Provincia:** `_PRUEBAS`
- **Ciudad:** `_PRUEBAS`
- **POI:** `01-POI de Prueba Visual (Bloques A-D)`

Seleccioná esos tres combos en la ventana principal y el POI va a
aparecer en la lista. Si no aparece, regenerarlo con:

```powershell
python "C:\UBIGUIA_aislado\recorrido02\logs\pruebas_integracion\preparar_poi_prueba_visual.py"
```

Este POI tiene a propósito:

- Coordenadas y destino ya cargados (Bloque A).
- Una obra, un elemento, una persona y una relación (para el Bloque D2).
- Un contenido PRINCIPAL y uno SABER_MAS (para el Bloque D1).
- Un audio y una imagen **incorporados localmente pero sin URL
  remota todavía** — es un estado real e intencional (no un error):
  así se ve cómo el Editor distingue "incorporado" de "publicable".

## 3. Pasos y qué comprobar

### 3.1 Pantalla principal

1. Abrir el Editor.
2. Seleccionar País/Provincia/Ciudad `_PRUEBAS`/`_PRUEBAS`/`_PRUEBAS`.
3. Click en `01-POI de Prueba Visual (Bloques A-D)`.

**Comprobar:** el panel "Estado del POI" (derecha) muestra, además de
lo de siempre, dos líneas nuevas del Bloque A:

```
✓ Ubicación: -34.909722, -57.933611
✓ Destino: destino.argentina.buenos-aires.la-plata
```

### 3.2 Coordenadas y destino (Bloque A)

1. Con el POI seleccionado, click en el botón **"Ubicación"** (grupo "POI").
2. **Comprobar:** se abre una ventana con Latitud/Longitud ya
   cargadas, y un combo de "Destino" que tarda un instante en
   poblarse (consulta en vivo a UBIGUIA) — **si no hay backend
   corriendo en este momento, el combo va a mostrar "No se pudo
   consultar UBIGUIA..."; es esperado, no un error del Editor**. Podés
   cerrar con Cancelar sin problema.
3. Si tenés el backend aislado corriendo (ver sección 5 más abajo),
   el combo se puebla con ciudades reales (La Plata, CABA, etc.) y
   preselecciona "La Plata" automáticamente.
4. Cambiar la latitud a un valor fuera de rango (ej. `200`) y tocar
   OK: **comprobar** que aparece un aviso y no se cierra la ventana.

### 3.3 Edición de contenido (Bloque D1)

1. Click en **"Editar MASTER"** — no, ese es el flujo legado. Para el
   contenido nuevo: abrí la ventana de revisión. Como este POI no
   fue investigado por el flujo clásico (no tiene botón "Revisar
   investigación" habilitado porque no pasó por `Investigar POI`),
   esta pestaña se prueba **desde el propio archivo**: abrí
   `_research\poi_package.json` de este POI con cualquier editor de
   texto para comparar antes/después, y seguí el paso 4 del Bloque E
   (`Docs\CHECKPOINT_CIERRE_PRODUCCION_POI_V1.md`) que ya lo probó de
   punta a punta contra un backend real con éxito. Si preferís
   probarlo con la ventana real: usá `Investigar POI` sobre un POI
   nuevo distinto (ver advertencia de costo abajo) para generar una
   investigación real y abrí `Revisar investigación` → pestaña
   **"Editar contenido"**.

   **Advertencia de costo:** `USAR_PROVEEDOR_REAL` está en `True` en
   este momento (cambio ajeno, sin commitear, ver checkpoint) — "Investigar
   POI" sobre un POI nuevo hace una llamada **real y paga** a
   Anthropic. No lo ejecutes solo para probar esta pantalla salvo que
   quieras investigar ese POI de verdad.

2. En la pestaña **"Editar contenido"**: lista de contenidos a la
   izquierda, formulario de título/texto a la derecha.
3. Editar el texto del contenido PRINCIPAL y click **"Guardar
   cambios"**.
4. **Comprobar:** mensaje de confirmación; si el contenido tiene un
   audio asociado, el mensaje además advierte que puede haber quedado
   desactualizado (nunca borra ni regenera el audio). La pestaña
   "POI_PACKAGE" (JSON) se actualiza sola, sin cerrar la ventana.

### 3.4 Edición de entidades (Bloque D2)

1. Misma ventana de revisión, pestaña **"Editar entidades"**.
2. Elegir "Obras" / "Elementos" / "Personas" con los radiobuttons.
3. Editar el nombre y Guardar.
4. **Comprobar:** para "Elementos" aparece un checkbox "Observable";
   para "Personas", campos de nombre alternativo y resumen — para
   "Obras" solo el nombre (es lo único editable para esa colección en
   esta vuelta).

### 3.5 Gestión de imágenes (Bloque B)

1. Con el POI seleccionado en la ventana principal, click
   **"Imágenes POI v1.0"** (grupo "Contenido" — distinto del botón
   "Imágenes" de siempre, que solo abre la carpeta).
2. **Comprobar:** aparece una imagen ya asociada (`img-poi-prueba-
   visual-...`), con su metadata (autor, derechos, descripción) y una
   previsualización (si Pillow está instalado).
3. Click **"Agregar imagen local..."**, elegir cualquier JPG/PNG.
4. **Comprobar:** se copia a la carpeta `imagenes\` del POI, aparece
   en la lista, y se puede completar su metadata y guardar.
5. Nota visible en rojo: recuerda que sin URL remota no es publicable
   todavía — es el comportamiento esperado (ver sección 2).

### 3.6 Validación

1. Click **"Validar"** (grupo "POI", ventana principal) — o mirar la
   pestaña "Validación" de la ventana de revisión si la abriste.
2. **Comprobar:** aparecen 2 filas `ERROR` (audio sin URL servible,
   imagen sin URL remota) — **es el estado esperado** de este POI de
   prueba (incorporado localmente, no publicado todavía), no un bug.

### 3.7 Exportación (Bloque C)

```powershell
python tools\exportar_entrega.py "TURISMO\_PRUEBAS\_PRUEBAS\_PRUEBAS\01-POI de Prueba Visual (Bloques A-D)" --destino "C:\Temp\prueba_export" --forzar
```

**Comprobar:** termina sin error, imprime advertencias (por el audio/
imagen sin URL — no bloquean la exportación, a propósito), y genera
`C:\Temp\prueba_export\poi-prueba-visual-bloques-a-d\` + un ZIP, con
`poi_packages\`, `MANIFEST.json`, `README.md`, `ATRIBUCIONES.md`.

### 3.8 Importación y publicación reales (opcional)

Ya verificado de punta a punta en el Bloque E contra un backend
aislado real (ver checkpoint, sección "Bloque E"), con 2 POI de
prueba distintos (uno sencillo, uno complejo), incluyendo idempotencia
y verificación por API pública real. Si querés repetirlo vos mismo,
ver la sección 5 de esta guía para levantar el mismo entorno.

## 4. Ante un error

- Si una ventana no abre: revisar la consola donde corriste `python
  src\main.py` — el traceback completo aparece ahí.
- Si "Ubicación"/"Imágenes POI v1.0" no conectan con UBIGUIA: es
  esperado sin backend corriendo (sección 5). El resto de cada
  ventana sigue funcionando (coordenadas, imágenes locales, etc. no
  dependen de la red).
- Si algo se traba (no responde): cerrar la ventana específica, no
  todo el proceso — las demás ventanas de revisión siguen
  funcionando de forma independiente.

## 5. Levantar el backend aislado (opcional, para el combo de destino/POI padre)

**Forma recomendada (2026-11-30):** iniciar PostgreSQL con el primer
comando de abajo y luego, en otra consola,
`powershell -ExecutionPolicy Bypass -File C:\UBIGUIA_aislado\editor_pruebas_visuales\iniciar_backend_aislado.ps1`
(lee las credenciales sin mostrarlas y agrega `DEBUG=true`: sin esa
variable el backend se niega a iniciar por la configuración CORS).

```powershell
# Postgres aislado (clúster ya creado, puerto 55432)
& "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" start -D "C:\UBIGUIA_aislado\recorrido02\pgdata" -l "C:\UBIGUIA_aislado\recorrido02\logs\postgres.log" -o "-p 55432 -c listen_addresses=127.0.0.1"

# Backend aislado, puerto 8001, contra la base de integracion del Editor
# (NO ubiguia_recorrido02_test -- esa tiene el contenido de Octavio)
cd C:\Proyectos\UBIGUIA\ubiguia_backend
$env:DATABASE_URL = "postgresql+asyncpg://postgres:<password>@127.0.0.1:55432/ubiguia_editor_integracion_test"
$env:SECRET_KEY = "<secret>"
$env:MERCADOPAGO_ACCESS_TOKEN = "TEST-dummy-token"
$env:UPLOAD_DIR = "C:\UBIGUIA_aislado\recorrido02\uploads"
$env:PYTHONIOENCODING = "utf-8"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001
```

Las credenciales (`<password>`/`<secret>`) no se imprimen en ningún
informe por norma de esta tarea — están en archivos locales fuera del
repositorio (`C:\Users\Usuario\AppData\Local\Temp\opencode\
ubiguia_recorrido02\pgpass.tmp` / `backend_secret.tmp`, recuperados en
la sesión anterior de cierre de UBIGUIA). El admin de prueba de
`UBIGUIA_ADMIN_EMAIL`/`PASSWORD` que usa el Editor es una variable de
entorno **persistente de Windows a nivel de usuario**
(`admin-oct3c@example.com`) — no hace falta volver a crearla, ya
existe un admin con ese email en `ubiguia_editor_integracion_test`
(creado durante el Bloque E).

Para detenerlo:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" stop -D "C:\UBIGUIA_aislado\recorrido02\pgdata" -m fast
```
