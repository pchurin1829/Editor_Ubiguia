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
