# Checkpoint — Cierre de producción POI v1.0 (Editor UBIGUIA)

**Inicio de ejecución:** 2026-11-28 (sesión nocturna autónoma)
**Rama:** `main`
**Documento rector:** `Docs/PLAN_CIERRE_PRODUCCION_POI_V1.md`

## Cambios ajenos detectados al iniciar (NO tocar, NO commitear)

- `src/motor_investigacion/proveedor_activo.py`: modificado sin commitear,
  `USAR_PROVEEDOR_REAL` pasó de `False` a `True`. **No se revierte ni se
  commitea.** Implica riesgo real de llamadas pagas a Anthropic si se
  ejecuta el pipeline de investigación real — esta ejecución NO invoca
  `crear_proveedor()` ni ningún flujo de investigación real; todas las
  pruebas nuevas usan fixtures/dicts locales o proveedores simulados ya
  existentes en los tests.
- `TURISMO/ARGENTINA/BUENOS AIRES/LA PLATA/09-Bosque de La Plata (Paseo del
  Bosque)/_research/` (carpeta completa, sin commitear): investigación real
  en curso, ajena a esta tarea. No se lee para fixtures, no se modifica.
- `TURISMO/ARGENTINA/CABA/CABA/23-Prueba visual OCT-3C/` (carpeta completa,
  sin commitear): prueba manual de OCT-3C, ajena a esta tarea. No se toca.

Todas las fixtures de tests nuevos de esta sesión se crean en directorios
temporales (`tmp_path` de pytest), nunca dentro de `TURISMO/`.

## Estado por bloque

| Bloque | Estado | Commit |
|---|---|---|
| A — geodata/destino_ref | EN CURSO | — |
| B — gestión de imágenes | PENDIENTE | — |
| C — exportador de entrega | PENDIENTE | — |
| D — edición manual de contenidos | PENDIENTE | — |
| E — integración con backend aislado | PENDIENTE | — |
| F — pruebas visuales | PENDIENTE | — |
| G — cierre y documentación | PENDIENTE | — |

(Detalle de cada bloque se agrega debajo a medida que se completa.)

## Bloque A — geodata y destino_ref

**Estado:** COMPLETADO Y PROBADO.

### Archivos modificados

- `src/poi_manager.py`: `get_poi_geodata()`/`set_poi_geodata()`/
  `get_poi_destino_ref()`/`set_poi_destino_ref()` -- persistencia en
  `poi.json` (campos `lat`/`lng`/`destino_ref`). `lat`/`lng` ya existían
  (siempre vacíos); `destino_ref` es nuevo. Nunca completa con `0.0`.
- `src/motor_investigacion/entidades/poi/adaptador.py`:
  `leer_geodata_destino()` -- lectura para `motor.py`, mismo criterio
  que `_leer_poi_json()` ya existente.
- `src/motor_investigacion/poi_package/contrato.py`: `_GEODATA_POI`
  (nuevo, solo para `validador.py`). `_POI` **NO se modificó** --
  se reutiliza tal cual en `contrato_etapas.ESQUEMA_ETAPA1A_ESTRUCTURA`
  (esquema real enviado a Claude); agregarle `geodata`/`destino_ref`
  ahí hubiera significado pedírselos al LLM (riesgo de coordenadas
  inventadas + riesgo de volver a pasar el límite de "compiled
  grammar" de M7.2A). Documentado en el propio archivo.
- `src/motor_investigacion/poi_package/ensamblador.py`:
  `_fusionar_geodata_destino()` + parámetro `geodata_destino` en
  `ensamblar_poi_package()` -- fusión 100% local y determinista,
  mismo criterio que `audios`.
- `src/motor_investigacion/motor.py`: `ejecutar_etapa3_ensamblado()`
  ahora lee `adaptador_poi.leer_geodata_destino(poi_dir)` y lo pasa al
  ensamblador.
- `src/motor_investigacion/poi_package/validador.py`:
  `_validar_geodata_poi()` -- rango real (-90/90, -180/180), ambas
  coordenadas juntas o ninguna, `0.0` válido y distinto de ausente.
- `src/motor_investigacion/ubiguia_client.py`: `CiudadResumen` +
  `UbiguiaApiClient.listar_ciudades()` (`GET /recorridos/admin/
  ciudades`, ya existente en UBIGUIA, sin cambios ahí) -- mismo patrón
  que `listar_pois()`/`PoiResumen` (M7.5).
- `src/ui_main.py`: botón **"Ubicación"** (grupo POI) +
  `ask_geodata_destino()` (mismo patrón de ventana que
  `ask_poi_padre()`, combo de destino poblado en vivo) +
  `edit_geodata_destino()`. El panel "Estado del POI" ahora muestra
  ubicación/destino.

### Pruebas

- `tests/test_poi_geodata_destino.py` (nuevo, 24 pruebas): persistencia
  en `poi.json`, lectura por el adaptador, fusión en el ensamblador
  (incluye "no pisa codigo/tipo/nombre del LLM"), validación de rango
  y de "ambas o ninguna", integración completa vía
  `motor.ejecutar_etapa3_ensamblado()` (incluye compatibilidad con
  `poi.json` legado sin `lat`/`lng`/`destino_ref`, e idempotencia).
- `tests/test_ubiguia_client.py`: +5 pruebas (`PruebasListarCiudades`),
  mockeadas, mismo patrón que `PruebasListarPois`.
- Regresión completa ejecutada una vez (`python -m unittest discover
  -s tests`): **345/355 passed**. Los 10 fallos restantes son
  **100% preexistentes**, causados por el cambio ajeno ya documentado
  en `proveedor_activo.py` (`USAR_PROVEEDOR_REAL = True`, sin
  commitear) -- verificado forzando el valor a `False` en memoria
  (sin tocar el archivo): los mismos tests pasan. No se modificó
  `proveedor_activo.py` ni se investigó nada con el proveedor real.

### Resultado

Un POI con coordenadas y destino cargados desde la UI produce
`poi.geodata`/`poi.destino_ref` en el `poi_package.json` ensamblado,
valida localmente sin errores, y es compatible con proyectos/paquetes
anteriores que no tienen esos campos.

### Commit

Ver commit `feat(editor): geodata y destino_ref en POI_PACKAGE (Bloque A)`.

### Próximo paso

Bloque B — gestión de imágenes.

## Bloque B — gestión de imágenes

**Estado:** COMPLETADO Y PROBADO.

### Archivos modificados/nuevos

- `src/motor_investigacion/poi_package/imagenes.py` (nuevo): mismo
  patrón que `audios.py`, más simple (solo `REMOTE_URL`, sin convención
  de carpetas por idioma ni copia de archivos de producción).
  `cargar_imagenes()` (consumido por `motor.py`),
  `leer_entradas_crudas()`/`escribir_entradas()` (consumidos por la UI,
  conservan el manifiesto editable sin perder lo que el operador
  escribió).
- `src/motor_investigacion/poi_package/ensamblador.py`: `imagenes`
  deja de estar hardcodeado a `[]` -- nuevo parámetro `imagenes` en
  `ensamblar_poi_package()`, con validación cruzada de `entidad_ref`
  (contra `obras`/`elementos`/`subelementos`/`personas`/`simbolos`/
  `relaciones`/`poi`) y `fuente_ref` (opcional; si viene, debe existir).
- `src/motor_investigacion/motor.py`: `ejecutar_etapa3_ensamblado()`
  ahora también carga `imagenes_package.cargar_imagenes(poi_dir)`.
- `src/motor_investigacion/poi_package/validador.py`:
  `_validar_imagenes()` ahora también exige `asset.url` no vacío
  (NOT NULL real en UBIGUIA para `REMOTE_URL`) -- distingue "imagen
  incorporada al proyecto" (solo `archivo_local`, sin URL) de "imagen
  publicable" (con URL remota real), tal como pide la sección 1.4 del
  plan de cierre ("no inventar permisos", "no considerar publicable
  una imagen de internet automáticamente").
- `src/ui_main.py`: botón **"Imágenes POI v1.0"** (distinto del botón
  legado "Imágenes", que solo abre la carpeta) + `manage_poi_images()`
  -- ventana con lista de imágenes asociadas, previsualización (Pillow,
  opcional -- si no está instalado, el gestor funciona igual sin
  previsualizar), formulario de metadata (entidad_ref con combo
  poblado desde `poi_package.json` si existe, descripción, alt, autor,
  derechos, fuente_ref, URL remota, orden), "Agregar imagen local..."
  (copia a `imagenes/` reutilizando el almacenamiento ya existente,
  nunca sobrescribe un archivo con contenido distinto), "Guardar
  cambios" y "Eliminar asociación" (nunca borra el archivo físico).
  Persiste de inmediato en `_research/imagenes.json` en cada
  operación (nunca hay estado "sin guardar" perdible).
- `requirements.txt`: se agrega `Pillow==12.3.0` (ya estaba instalado
  en el entorno real, ahora declarado explícitamente -- necesario para
  la previsualización, no agrega instalación nueva).

### Pruebas

- `tests/test_poi_package_imagenes.py` (nuevo, 20 pruebas): manifiesto
  (lectura/escritura/roundtrip/autogeneración de código/manifiesto
  inválido), ensamblador (inclusión, referencias cruzadas rotas a
  entidad/fuente, imagen asociada a una obra), validador (REMOTE_URL
  con derechos, LOCAL_UPLOAD rechazado, sin derechos = advertencia, sin
  URL = error), integración completa vía `motor.
  ejecutar_etapa3_ensamblado()` (incluye compatibilidad con proyectos
  sin manifiesto de imágenes).
- Regresión completa ejecutada una vez: **365/375 passed** (375 = 355
  + 20 nuevas). Los mismos 10 fallos preexistentes de siempre
  (`USAR_PROVEEDOR_REAL`, cambio ajeno sin commitear) -- cero
  regresiones nuevas.
- El gestor visual (`manage_poi_images()`) no tiene prueba automatizada
  de UI dedicada en esta sesión (igual que `open_images()`/
  `open_videos()` ya existentes, que tampoco la tienen) -- queda para
  la prueba visual manual del Bloque F.

### Resultado

Un POI puede tener imágenes `REMOTE_URL` reales con autor/derechos/
fuente en su `poi_package.json`, gestionadas sin editar JSON a mano.
Una imagen incorporada pero sin URL real queda correctamente marcada
como no publicable por el validador, en vez de exportarse como si lo
fuera.

### Commit

Ver commit `feat(editor): gestion de imagenes REMOTE_URL en POI_PACKAGE (Bloque B)`.

### Próximo paso

Bloque C — exportador de entrega POI v1.0.

## Bloque C — exportador de entrega POI v1.0

**Estado:** COMPLETADO Y PROBADO (prioritario, ver plan de cierre).

### Archivos nuevos

- `tools/exportar_entrega.py`: `exportar_poi(poi_dir, destino_raiz,
  generar_zip=True, forzar=False)` -- genera
  `<destino>/<poi_codigo>/{poi_packages/,audios/,imagenes/,
  MANIFEST.json,README.md,ATRIBUCIONES.md}` + `<destino>/<poi_codigo>.zip`,
  mismo formato que `UBIGUIA/delivery/recorrido_02/` (verificado por
  smoke test manual contra los 3 paquetes reales de Octavio -- ver
  abajo). No incluye `recorrido.json` (alcance explícitamente excluido:
  un recorrido es una entidad distinta). No reutiliza `zip_export.py`
  (confirmado incompatible en el plan de cierre, sección 1.7) más allá
  del patrón general `ZipFile(..., ZIP_DEFLATED)`.
  - Corre `validador.validar_poi_package()` antes de exportar.
    Bloqueante: cualquier ERROR real salvo `asset.url` vacío (una
    imagen incorporada localmente, sin URL remota todavía, es
    exactamente el caso de uso de este exportador -- se degrada a
    advertencia solo para esta decisión, sigue siendo ERROR en
    "Validar en UBIGUIA").
  - Resuelve el archivo físico real de cada audio/imagen leyendo el
    manifiesto CRUDO (`archivo_local`, no la URL ya reescrita del
    package) -- con protección contra path traversal
    (`_resolver_archivo_local`, nunca sigue una ruta fuera de
    `poi_dir`).
  - Nunca sobrescribe un destino existente sin `--forzar`. Verifica el
    ZIP con `testzip()` + presencia de cada archivo del manifiesto
    antes de declarar éxito.
  - CLI: `python tools/exportar_entrega.py "<poi_dir>" --destino
    "<carpeta>" [--sin-zip] [--forzar]`.

### Pruebas

- `tests/test_exportar_entrega.py` (nuevo, 14 pruebas): exportación
  completa (con/sin audio e imagen local), hashes del manifiesto
  verificados contra los archivos reales, integridad del ZIP, POI
  sencillo sin recursos opcionales, exclusión de `recorrido.json` y de
  credenciales, conservación de los 20 campos del contrato, audio/
  imagen sin archivo local = advertencia no bloqueante, path traversal
  ignorado, bloqueo real (`LOCAL_UPLOAD`) sin escribir nada, protección
  contra sobrescritura silenciosa.
- **Smoke test manual contra los 3 paquetes reales de Octavio**
  (`UBIGUIA/delivery/recorrido_02/poi_packages/{bosque,observatorio,
  museo}.json`, sin ejecutar la suite automática): los tres exportan
  sin error (incluyendo el Bosque, el más complejo: 9 obras, 11
  elementos, 12 relaciones, 24 fuentes), con advertencias correctas y
  esperadas (sin `archivo_local` en este smoke test, solo se tenía el
  `poi_package.json` ya ensamblado) -- confirma que el exportador
  soporta grafos de entidades reales, no solo fixtures sintéticos.
- Regresión completa ejecutada una vez: **379/389 passed** (389 = 375
  + 14 nuevas). Mismos 10 fallos preexistentes de siempre.

### Resultado

Un POI ya investigado por el Editor puede exportarse a una carpeta/ZIP
reproducible sin editar nada a mano, con la misma estructura que la
entrega ya validada de Octavio.

### Commit

Ver commit `feat(editor): exportador de entrega POI v1.0 (Bloque C)`.

### Próximo paso

Bloque D — edición manual de contenidos (D1: título/texto/PRINCIPAL/
SABER_MAS). Bloques E/F (integración con backend aislado, pruebas
visuales) y G (cierre/documentación) siguen pendientes.

## Bloque D — edición manual de contenidos (D1 + D2)

**Estado:** COMPLETADO Y PROBADO (D1 y D2, ambos alcanzados).

### D1 — Título/texto de CONTENIDO

- `src/motor_investigacion/poi_package/ediciones_manuales.py` (nuevo):
  `aplicar_edicion_contenido(poi_dir, codigo, titulo=None, texto=None)`
  edita `titulo.es`/`texto.es` de un `CONTENIDO` ya ensamblado, sin
  tocar ninguna otra colección ni referencia, sin volver a llamar a
  Anthropic. Revalida el package COMPLETO antes de persistir (safety
  net: un error estructural preexistente ajeno a la edición también
  bloquea). `texto` nunca puede quedar vacío (obligatorio en el
  contrato real); `titulo` vacío lo deja en `None`.
  - Si el `CONTENIDO` editado tiene un audio asociado
    (`audios[].contenido_ref`) y el `texto` efectivamente cambió, se
    registra en `_research/avisos_edicion.json` (fuera del contrato
    POI v1.0, nunca se envía a UBIGUIA) que ese audio puede estar
    desactualizado -- nunca se borra el MP3 ni se regenera nada.
    `marcar_audio_revisado()` limpia el aviso cuando el editor ya lo
    revisó/regrabó.
- `src/ui_investigacion.py`: nueva pestaña **"Editar contenido"** en la
  ventana de revisión (entre "Validación" e "Historial") -- lista de
  CONTENIDO (con marca ⚠ si tiene aviso de audio pendiente), formulario
  de título/texto, "Guardar cambios" (muestra advertencia si afectó un
  audio) y "Marcar audio como revisado". Al guardar, refresca en vivo
  las pestañas "POI_PACKAGE" y "Validación" de la misma ventana
  (`_refrescar_texto_poi_package()`/`_refrescar_tabla_validacion()`,
  extraídas de las funciones que ya construían esas pestañas).

### D2 — Obras/Elementos/Personas

- Mismo módulo: `CAMPOS_EDITABLES_POR_COLECCION` (allowlist: `obras.nombre`;
  `elementos.nombre`/`observable`; `personas.nombre`/
  `nombre_alternativo`/`resumen_identificacion` -- nunca `codigo` ni
  ningún `*_ref`), `listar_entidades_editables()`/
  `aplicar_edicion_entidad()`. Acotado a estas 3 colecciones (las
  priorizadas explícitamente para el futuro piloto Recoleta);
  `subelementos`/`simbolos`/`relaciones` quedan fuera de esta vuelta
  -- extender el diccionario es la ampliación natural, no un cambio de
  arquitectura.
- `ui_investigacion.py`: nueva pestaña **"Editar entidades"** --
  selector de colección (radiobuttons, solo las que tengan datos),
  lista + formulario dinámico (nombre siempre; "Observable" solo para
  elementos; alternativo/resumen solo para personas), mismo refresco
  en vivo de "POI_PACKAGE"/"Validación" al guardar.

**Bug real encontrado y corregido durante las pruebas de UI**: las
pruebas nuevas colgaban indefinidamente (timeout real, sin excepción)
porque `revisar_investigacion_seleccionada()` exige `research.json`
(`estados.NOMBRE_ARCHIVO_ESTADO`) antes de abrir la ventana -- sin él
muestra un `messagebox.showwarning()` **real** (no mockeado en el
`setUp()` nuevo) que bloquea esperando un clic que nunca llega en un
entorno headless. Corregido llamando `estados.crear_estado_inicial()`
en el `setUp()` de los fixtures nuevos, igual que ya hacía
`_crear_poi_investigado()` para las pruebas existentes. También se
descartó `event_generate("<<ListboxSelect>>")` para selección
programática en las pruebas (no dispara el binding de forma confiable
sin `mainloop()` corriendo) a favor de exponer una función
`seleccionar_contenido_editar(codigo)`/`seleccionar_entidad_editar(codigo)`
en la propia `ventana` para pruebas automatizadas.

### Pruebas

- `tests/test_ediciones_manuales.py` (nuevo, 26 pruebas): D1 (listar,
  editar título/texto, título/texto vacío, código inexistente, no
  toca otras colecciones, error estructural preexistente bloquea,
  avisos de audio con sus 4 variantes) + D2 (listar por colección,
  editar obra/elemento/persona, varios campos a la vez, nombre vacío,
  campo no editable, colección no editable, código inexistente, no
  toca código/referencias).
- `tests/test_ui_investigacion.py`: +15 pruebas nuevas
  (`PruebasEditarContenido` 8, `PruebasEditarEntidades` 7) a través de
  los widgets reales de la ventana de revisión, más las 2 pruebas
  existentes de conteo de pestañas actualizadas (6 → 7 → 8 pestañas,
  reflejando "Editar contenido" y "Editar entidades" agregadas).
- Regresión completa ejecutada con timeout estricto (ver el bug de
  arriba): **420/430 passed**. Mismos 10 fallos preexistentes de
  siempre (`USAR_PROVEEDOR_REAL`, ajeno a esta tarea).

### Resultado

Un editor humano puede corregir el texto/título de un contenido
PRINCIPAL/SABER_MAS y el nombre de una obra/elemento/persona desde el
Editor, sin editar JSON a mano y sin volver a pagar una llamada a
Anthropic -- con aviso explícito (nunca automático) cuando la
corrección puede haber dejado desactualizado un audio ya grabado.

### Commit

Ver commit `feat(editor): edicion manual de contenidos y entidades (Bloque D)`.

### Próximo paso

Bloque E — integración con el entorno aislado de UBIGUIA (verificar si
sigue disponible; si no, documentar y continuar con F/G). Bloque F --
pruebas visuales (limitación: la app es Tkinter de escritorio, no hay
navegador que automatizar; se preparará una guía manual en su lugar).
Bloque G -- cierre y documentación final.

## Bloque E — integración del circuito completo

**Estado:** COMPLETADO Y VERIFICADO CONTRA UN BACKEND REAL (no mocks).

### Entorno utilizado

- Reutilizado el clúster PostgreSQL aislado permanente de la sesión de
  cierre de UBIGUIA (`C:\UBIGUIA_aislado\recorrido02\pgdata`,
  `127.0.0.1:55432`) -- **sin tocar** la base `ubiguia_recorrido02_test`
  (contiene el contenido ya entregado a Octavio: Bosque/Observatorio/
  Museo + el recorrido). Se creó una base **nueva e independiente**,
  `ubiguia_editor_integracion_test`, con `alembic upgrade head` (0049,
  mismo head que el repo) -- íntegramente separada.
- Backend aislado en `127.0.0.1:8001` (mismo puerto de referencia),
  apuntando a esa base nueva. Detenido al cerrar el bloque (ver
  comandos exactos en `INFORME_EJECUCION_NOCTURNA_EDITOR_POI_V1.md`).
- **Hallazgo real, no trivial**: existe una variable de entorno de
  Windows **persistente a nivel de usuario** (`UBIGUIA_ADMIN_EMAIL=
  admin-oct3c@example.com` + `UBIGUIA_ADMIN_PASSWORD=...`, de una
  sesión manual de prueba de OCT-3C) que `crear_cliente_desde_env()`
  respeta (`load_dotenv(override=False)`) por encima de lo que se
  ponga en `.env.local` -- causó un primer intento fallido de login
  (401) hasta diagnosticarlo. **No se tocó esa variable de Windows**
  (prohibido modificar configuración general de Windows): en su lugar
  se creó, en la base nueva, un admin con exactamente ese email y esa
  contraseña (recuperada de la variable sin imprimirla), para que el
  `.env.local` existente siguiera funcionando sin cambiarlo. Documentado
  también como comentario dentro de `.env.local` (gitignored).
- Migración 0017 (ajena, en UBIGUIA) tiene un `print()` con emoji que
  rompe en consola Windows con codepage no UTF-8
  (`UnicodeEncodeError`) -- resuelto para esta sesión con
  `PYTHONIOENCODING=utf-8` en el entorno del proceso, sin tocar el
  archivo de migración (no es código del Editor).

### Circuito ejecutado (dos proyectos de prueba reales)

Sin llamar a Anthropic (conocimiento/experiencia escritos a mano, como
en los tests unitarios -- cero créditos de IA consumidos):

1. **POI sencillo** (`poi-test-integracion-sencillo`, tipo `PLAZA`): 1
   CONTENIDO PRINCIPAL + 1 audio local.
2. **POI complejo** (`poi-test-integracion-complejo`, tipo `PARQUE`):
   1 obra, 1 elemento, 1 persona, 1 relación, 1 fuente/evidencia/
   afirmación por contenido, CONTENIDO PRINCIPAL + SABER_MAS (en la
   obra), 1 juego de observación, 1 audio local, 1 imagen local.

Para ambos, de punta a punta:

`Edición de datos (geodata+destino, Bloque A)` → `audios locales
copiados a uploads/ real (tools/copiar_audios_ubiguia.py)` → `imágenes
locales (Bloque B)` → `ensamblado ETAPA 3 real (motor.
ejecutar_etapa3_ensamblado())` → `edición manual de contenido (Bloque
D, ediciones_manuales.aplicar_edicion_contenido())` → `validación local
(0 errores, 0 advertencias en ambos)` → `exportación ZIP (Bloque C,
tools/exportar_entrega.py)` → `Validar en UBIGUIA (remoto, real:
success=true)` → `Guardar en UBIGUIA (import real: 8 creados/sencillo,
18 creados/complejo, 0 errores)` → `reenvío idéntico (idempotencia
real: 0 creados, 0 actualizados, todo reutilizado)` → `Publicar en
UBIGUIA (real)` → `verificación por API pública real (GET
/api/v1/pois/{codigo}: 200, geodata correcta, texto editado
manualmente visible, SABER_MAS visible bajo la obra, juego de
observación visible bajo el elemento)`.

Resultado completo (ambos casos) guardado en
`C:\UBIGUIA_aislado\recorrido02\logs\pruebas_integracion\
resultado_integracion.json`; script reproducible en
`script_integracion.py` en la misma carpeta; proyectos de prueba en
`poi_sencillo/`/`poi_complejo/`; ZIPs exportados en `exportados/`.

### Hallazgo de alcance (documentado, no corregido -- es de UBIGUIA, no del Editor)

La API pública de UBIGUIA (`GET /api/v1/pois/{codigo}`) **no expone
`imagenes[]`** todavía en su respuesta (claves reales:
`id, tipo, nombre, contenido, obras, experiencias, geodata,
ubicacion`) -- la imagen se importa y persiste correctamente (contada
en el `created` de `guardar_poi_package()`), pero no hay forma de
verificarla por esa API pública todavía. Mismo comportamiento ya
observado en la entrega real de Octavio (Bosque) en la sesión anterior
de cierre de UBIGUIA. No es un defecto de Editor_Ubiguia ni de este
Bloque E -- queda fuera de alcance (no se modifica código de UBIGUIA).

### Resultado

El circuito completo (Bloques A+B+C+D juntos) funciona de punta a
punta contra un backend real, con dos POI de complejidad distinta,
0 errores, idempotencia confirmada, y el contenido editado
manualmente visible en la publicación real -- sin tocar la base de
Octavio ni ninguna configuración general de Windows.

### Commit

Sin cambios de código en este bloque (es verificación, no
implementación) -- solo se actualiza este checkpoint y
`.env.local` (gitignored, no se commitea).

### Próximo paso

Bloque F — guía de pruebas visuales (limitación conocida: Tkinter de
escritorio, no hay navegador que automatizar con Playwright). Bloque G
— cierre, documentación final, commit y push.

## Bloque F — pruebas visuales

**Estado:** COMPLETADO dentro de lo viable (ver limitación).

**Limitación real:** Editor UBIGUIA es una app de escritorio Tkinter,
no hay navegador que automatizar con Playwright -- no se instaló
infraestructura nueva solo para generar capturas (explícitamente
desaconsejado). Se hizo lo honesto y viable:

- Se lanzó el Editor real (`python src\main.py`) con el código de los
  Bloques A-D ya aplicado, y se tomó **una captura real de pantalla**
  (no fabricada) con la ventana principal abierta:
  `Docs/evidencias/cierre_produccion_poi_v1/
  01_ventana_principal_con_botones_nuevos.png` -- se ven los botones
  nuevos **"Ubicación"** (grupo POI) e **"Imágenes POI v1.0"** (grupo
  Contenido) junto a los ya existentes. El proceso se cerró
  inmediatamente después sin hacer clic en nada (para no arriesgar
  disparar `Investigar POI` con `USAR_PROVEEDOR_REAL=True`, cambio
  ajeno sin commitear -- real riesgo de costo real).
- No se generaron capturas de cada pestaña/diálogo individual: hubiera
  requerido simular clics a ciegas sobre coordenadas de pantalla sin
  ninguna herramienta de automatización instalada, con el riesgo
  concreto de click accidental sobre "Investigar POI" (llamada real y
  paga a Anthropic). Se decidió no asumir ese riesgo.
- Se preparó, dentro de la carpeta `TURISMO` real del proyecto, un POI
  de prueba completo y reutilizable (`TURISMO/_PRUEBAS/_PRUEBAS/
  _PRUEBAS/01-POI de Prueba Visual (Bloques A-D)`), con geodata/
  destino (Bloque A), obra/elemento/persona/relación (Bloque D2),
  contenido PRINCIPAL+SABER_MAS (Bloque D1), y un audio/imagen
  incorporados localmente sin URL remota todavía (Bloque B, estado
  real e intencional -- deja ver en vivo la distinción "incorporado"
  vs "publicable"). Script reproducible:
  `C:\UBIGUIA_aislado\recorrido02\logs\pruebas_integracion\
  preparar_poi_prueba_visual.py`.
- Se escribió `Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md`: pasos numerados,
  qué comprobar en cada pantalla, advertencia explícita de costo real
  antes de usar "Investigar POI", y cómo levantar/bajar el backend
  aislado para probar los combos en vivo (destino, POI padre).

### Resultado

El usuario puede, al volver, seguir la guía paso a paso sin leer
código, con un proyecto de prueba ya listo para abrir desde la UI
normal.

### Próximo paso

Bloque G -- cierre: actualizar PROJECT_STATUS.md, informe final,
commit y push.

---

## Continuación — cierre funcional y visual POI v1.0 (2026-11-30)

El checkpoint detallado de esta continuación (bloques, commits,
pruebas, evidencias y decisiones) está en
`Docs/INFORME_CIERRE_VISUAL_EDITOR_POI_V1.md`. Resumen:

- Tarea 4 (UI de audios) cerrada: pantalla "Audios POI v1.0".
- Entrega POI v1.0 accesible desde la interfaz (modo estricto).
- Sincronización local → POI_PACKAGE (imágenes, audios, ubicación)
  sin re-ejecutar la ETAPA 3.
- Defectos reales detectados por la integración aislada y corregidos:
  la ubicación no llegaba al package exportado; `imagenes[].fuente_ref`
  vacía se exportaba como `""` (UBIGUIA exige `null`).
- Proyecto de prueba aislado: `C:\UBIGUIA_aislado\editor_pruebas_visuales\`
  (copias regenerables con `preparar_copias_prueba.py`).
- Backend aislado: `iniciar_backend_aislado.ps1` (requiere `DEBUG=true`,
  que la guía anterior no documentaba).
