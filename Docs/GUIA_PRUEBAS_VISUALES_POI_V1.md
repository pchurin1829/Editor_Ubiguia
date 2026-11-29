# Guía de pruebas visuales — Cierre de producción POI v1.0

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
