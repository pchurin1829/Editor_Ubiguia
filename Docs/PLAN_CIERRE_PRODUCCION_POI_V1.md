# Plan de cierre — circuito de producción POI v1.0 en Editor UBIGUIA

**Fecha:** 2026-11-28
**Repositorio analizado:** `C:\Proyectos\Editor_Ubiguia`
**Commit analizado:** `2505ab6` (`feat(editor): integrar audios MP3 en POI_PACKAGE`)
**Referencia de comparación:** `C:\Proyectos\UBIGUIA\delivery\recorrido_02_entrega_20261128.zip`,
especialmente `poi_packages/bosque.json`.

Este documento es de **análisis**. No se modificó código del Editor. No se
tocó el contrato POI v1.0 real (`ubiguia_backend/app/api/v1/schemas/
poi_package.py`). `PROJECT_STATUS.md` quedó desactualizado respecto de los
dos últimos commits (`7cdcefc` OCT-3C publicación, `2505ab6` audios MP3) —
este análisis se hizo leyendo el código fuente actual, no ese documento.

---

## Actualización de cierre (2026-11-29)

Las 5 tareas de la sección 4 se ejecutaron en una sesión nocturna
autónoma posterior (Bloques A-G). Estado real, con evidencia completa
en `Docs/CHECKPOINT_CIERRE_PRODUCCION_POI_V1.md` e
`Docs/INFORME_EJECUCION_NOCTURNA_EDITOR_POI_V1.md`:

| Tarea | Estado |
|---|---|
| 1. `geodata`/`destino_ref` | **Cerrada** (Bloque A; desde el cierre visual también llega al package sin re-ejecutar ETAPA 3) |
| 2. `imagenes[]` por manifiesto | **Cerrada** (Bloque B; sincronización directa al package en el cierre visual) |
| 3. Exportador de paquete de entrega | **Cerrada** (Bloque C; accesible desde la interfaz en modo estricto desde el cierre visual) |
| 4. UI de autoría de `audios.json` | **Cerrada** en el cierre visual (pantalla "Audios POI v1.0", duración real con `ffprobe`) |
| 5. Edición de contenidos/entidades | **Cerrada** (D1/D2; ampliada en el cierre visual: idiomas, más colecciones, creación/eliminación controladas) |

Verificado además con un circuito de integración real contra un
backend aislado (Bloque E): import + idempotencia + publicación + API
pública, 0 errores, en dos POI de prueba (sencillo y complejo). El
cierre visual repitió el circuito con una entrega del Paseo del Bosque
generada desde la interfaz (ver `Docs/INFORME_CIERRE_VISUAL_EDITOR_POI_V1.md`).

---

## 1. Estado funcional real del Editor

### 1.1 Generación e investigación de POI

**Implementada y operativa**, con una laguna concreta de datos.

El pipeline de 3 etapas (`motor.ejecutar_etapa1_investigacion()` →
`ejecutar_etapa2_experiencia()` → `ejecutar_etapa3_ensamblado()`,
`src/motor_investigacion/motor.py`) produce de punta a punta el
`poi_package.json` con Claude real + Web Search real. Probado end-to-end con
3 POI reales (Sarmiento, Rufina Cambaceres, Bartolomé Mitre) guardados en
UBIGUIA con 0 duplicados e idempotencia confirmada.

**Laguna real:** el objeto `poi` que produce ETAPA 1 (`contrato._POI`,
`src/motor_investigacion/poi_package/contrato.py:181-190`) solo tiene
`codigo`/`tipo`/`nombre`. **No incluye `geodata` (latitud/longitud) ni
`destino_ref`** — ambos presentes y obligatorios de hecho en
`poi_packages/bosque.json` (`"geodata": {"latitud": -34.909722, "longitud":
-57.933611}`, `"destino_ref": "la-plata"` o similar) y ambos ya definidos
como campos opcionales reales en el backend
(`app/api/v1/schemas/poi_package.py:146-174`, feature OCT-1A). `contrato.py`
es explícitamente "un espejo manual, desactualizado hasta que alguien lo
revise" (ver su propio docstring) — OCT-1A llegó a UBIGUIA después de la
última sincronización y nunca se reflejó aquí.

Por el lado del Editor: `poi.json` (metadata de carpeta, `src/poi_manager.py:38`)
**ya tiene los campos `lat`/`lng`**, pero se escriben vacíos al crear el POI
y ningún código los lee ni los edita después — son campos muertos. No existe
ningún campo ni selector para `destino_ref` en ningún lado del Editor.

`historias` y `acontecimientos` quedan siempre en `[]` **por diseño
documentado** (`ensamblador.py:14-17`, `contrato_etapas.py`): el pipeline de
2 etapas no las produce deliberadamente por el límite de "compiled grammar"
de la API de Claude. Esto es una decisión de alcance ya tomada, no una
laguna — coincide con el criterio de la tarea ("colecciones vacías para
entidades opcionales sin información").

**Archivos responsables:** `motor.py`, `contrato.py`, `contrato_etapas.py`,
`ensamblador.py`, `poi_manager.py`, `entidad.py` (`ContextoEntidad`).

### 1.2 Edición de contenidos y entidades relacionadas

**No implementada.**

La ventana de revisión (`ui_investigacion.py`) muestra el `poi_package.json`
ensamblado en una pestaña **"POI_PACKAGE"** y lo valida en una pestaña
**"Validación"** — ambas construidas sobre `_agregar_pestana_solo_lectura()`
(línea 801) y `_agregar_pestana_poi_package()` (línea 818): son visores de
JSON/tabla, no formularios. No hay ningún control para editar un campo de
una entidad, un contenido o una afirmación después de que ETAPA 1/ETAPA 2
los generaron. La única forma de corregir algo hoy es:

- volver a ejecutar ETAPA 1/ETAPA 2 (pagando Anthropic de nuevo, sin
  garantía de reproducir el resto del contenido sin cambios — confirmado
  empíricamente en M7.4B, sección "Cierre real de Mitre" de
  `PROJECT_STATUS.md`: una corrida nueva de ETAPA 1A perdió entidades que sí
  estaban en la corrida original), o
- editar el JSON a mano fuera del Editor y volver a correr ETAPA 3
  (`ensamblar_poi_package()` no exige que el conocimiento/experiencia vengan
  de Anthropic — son simples diccionarios).

La única excepción genuina a "no editable" es `poi_padre_codigo`
(M7.4B/M7.5): tiene su propio diálogo (`ask_poi_padre()`, `ui_main.py`), pero
es un campo de identidad/contexto, no contenido editorial.

**Archivos responsables:** `ui_investigacion.py` (pestañas de revisión).

### 1.3 Generación y asociación de audios

**Implementada parcialmente.**

La *asociación* al `poi_package.json` es sólida: `_research/audios.json`
(manifiesto) → `audios.cargar_audios()` → `ensamblador.ensamblar_poi_package()`
lo fusiona automáticamente en cada `ejecutar_etapa3_ensamblado()`
(`motor.py:270-273`), con validación cruzada real (`contenido_ref` debe
existir en los contenidos de ETAPA 2, `ReferenciaEtapaInvalidaError` si no) y
234 líneas de tests dedicados (`test_poi_package_audios.py`).

Lo que falta es **todo lo anterior a eso**:

- **No hay UI** para crear o editar `_research/audios.json` — es edición
  manual de JSON fuera del Editor. El manifiesto de referencia de Octavio
  (`audios.json` en `_research/` de Bosque/Observatorio/Museo) también se
  escribió a mano en esa sesión, así que el formato ya es el correcto; falta
  el formulario.
- **No hay detección automática de duración**: `duracion_seg` debe venir
  siempre del manifiesto (`audios.py:37-38`, explícito en el docstring); no
  se inspecciona el binario MP3 (a diferencia de la validación real hecha a
  mano para Octavio, que usó `ffprobe`).
- **La "subida" es un script de línea de comandos** (`tools/
  copiar_audios_ubiguia.py`), no una acción del Editor: copia los MP3 a
  `<UPLOAD_DIR>/poi-audios` de una instancia de UBIGUIA corriendo
  localmente. No empaqueta nada para entrega a un tercero (no genera una
  carpeta tipo `delivery/`), no calcula SHA-256, no verifica licencias de
  audio.
- **No hay generación de audio** (TTS): confirmado también en `TODO.md`
  ("Traducción automática y voz quedan fuera del MVP"). Los 4 MP3 de
  referencia fueron narración humana pregrabada, consistente con lo que el
  Editor ya asume (`origen: HUMANO`/`IA_TTS` son valores aceptados por el
  contrato, pero no hay ningún proveedor que produzca `IA_TTS` hoy).

**Archivos responsables:** `audios.py`, `motor.py`, `ensamblador.py`,
`tools/copiar_audios_ubiguia.py`.

### 1.4 Gestión de imágenes y atribuciones

**No implementada** (para el contrato POI v1.0; sí existe para el flujo
legado no relacionado).

`ensamblador.py` fija `"imagenes": []` **siempre**, incondicionalmente
(línea 133) — a diferencia de `historias`/`acontecimientos`, esto no está
documentado como una decisión de alcance deliberada sino como "ninguna
etapa las produce todavía" (línea 14-17), y a diferencia de los audios, no
existe ningún mecanismo equivalente (ni manifiesto, ni UI) para poblarlas
después. El validador SÍ sabe validar `imagenes[]` correctamente
(`validador.py:482-497`: rechaza `LOCAL_UPLOAD` porque UBIGUIA no tiene
endpoint de subida, advierte si falta `derechos`) — la capa de contrato y de
validación están listas, lo que falta es la capa de *entrada de datos*.

El botón **"Imágenes"** del Editor (`ui_main.py:125`, `open_images()`) solo
abre la carpeta `imagenes/` del POI en el explorador de archivos del sistema
operativo y cuenta archivos para un resumen de estado — no captura
`asset.url` (`REMOTE_URL`, el único tipo soportado), `autor`, `derechos`,
`fuente_ref` ni `entidad_ref`. Esto es gestión de archivos locales del flujo
legado (carpetas por idioma/multimedia compartida), no gestión de metadata
POI v1.0.

Las 3 imágenes reales entregadas a Octavio (licencias CC BY-SA de Wikimedia
Commons, con autor y derechos explícitos) se escribieron a mano directamente
en `poi_packages/*.json` — no por ningún camino del Editor.

**Archivos responsables:** `ensamblador.py`, `validador.py` (ya listo),
`ui_main.py` (`open_images`, gestión de carpeta, no de metadata).

### 1.5 Validación de paquetes POI v1.0

**Implementada y operativa.**

- Local: `validador.py` — códigos duplicados/faltantes, referencias (error u
  advertencia según corresponda), enums, un PRINCIPAL por entidad,
  autoreferencia en RELACION, `LOCAL_UPLOAD` rechazado, imagen sin
  `derechos` (advertencia).
- Remota: `UbiguiaApiClient.validar_poi_package()` →
  `POST /api/v1/internal/poi-packages/validate`, con traducción de errores
  técnicos a mensajes legibles (`ErrorIngesta.mensaje_legible()`). La UI
  nunca llama al backend si la validación local ya tiene errores.

Probado contra UBIGUIA real en 4 ocasiones distintas (Sarmiento, Rufina,
Mitre, y el caso de identidad fallida de Mitre) con resultados correctos en
todos los casos, incluyendo el error real `POI_PARENT_IDENTITY_MISMATCH`.

**Archivos responsables:** `validador.py`, `ubiguia_client.py`
(`validar_poi_package`), `ui_investigacion.py` (botón "Validar en UBIGUIA").

### 1.6 Exportación de JSON

**Implementada y operativa** como artefacto de pipeline; **no implementada**
como acción de exportación/entrega explícita.

`adaptador.escribir_poi_package()` ya escribe `_research/poi_package.json`
con exactamente el mismo formato que `poi_packages/bosque.json` (ver sección
2) en cada corrida de ETAPA 3 — el archivo ya existe en disco, listo para
copiarse a mano a donde se necesite (es lo que efectivamente se hizo para
armar la entrega de Octavio: los 3 `poi_packages/*.json` de
`delivery/recorrido_02/` son copias bit-a-bit de los `_research/
poi_package.json` originales del Editor). No hay, sin embargo, ningún botón
o comando que copie/empaquete ese archivo fuera de `_research/` — es un
paso manual hoy.

**Archivos responsables:** `entidades/poi/adaptador.py`
(`escribir_poi_package`), `motor.py`.

### 1.7 Exportación de recursos multimedia

**No implementada** (para el circuito POI v1.0; existe un exportador
legado incompatible).

`src/zip_export.py` (15 líneas, `export_pois()`) es un exportador ZIP **del
flujo legado anterior a POI_PACKAGE**: zipea la carpeta completa de cada POI
tal cual está en disco (`meta.json`/`texto.md` por idioma) con un
`MANIFIESTO.json` mínimo (sin SHA-256, sin separar audios/imágenes/paquetes
POI). No es compatible con la estructura real usada para entregar a
Octavio (`poi_packages/` + `audios/` + `imagenes/` + `recorrido.json` +
`MANIFEST.json` con SHA-256 por archivo + documentación). No referencia
`poi_package.json`, `audios.json` ni ningún artefacto del pipeline nuevo.

No existe ningún mecanismo (script o UI) que genere una carpeta de entrega
con los paquetes + recursos + manifiesto con hashes, equivalente a
`delivery/recorrido_02/` — esa carpeta se armó íntegramente a mano en la
sesión de cierre de UBIGUIA.

**Archivos responsables:** `zip_export.py` (incompatible, no reutilizable
tal cual); no hay ningún otro archivo candidato.

### 1.8 Importación al backend

**Implementada y operativa.**

`UbiguiaApiClient.guardar_poi_package()` → `POST /api/v1/internal/
poi-packages`, con el mismo mecanismo de login/reintento de token que
validar. Confirmado real contra UBIGUIA con 4 POI distintos, creación +
actualización + reutilización correctas, 0 duplicados, idempotencia
verificada en cada caso con un segundo envío idéntico. La UI exige
confirmación humana explícita antes de guardar (resumen simple, sin IDs de
PostgreSQL).

**Archivos responsables:** `ubiguia_client.py` (`guardar_poi_package`),
`ui_investigacion.py` (botón "Guardar en UBIGUIA").

### 1.9 Publicación administrativa

**Implementada y operativa** (OCT-3C, el commit más reciente antes de
audios).

`UbiguiaApiClient.publicar_poi(codigo)` → `POST /api/v1/internal/
pois/{codigo}/publicar`, con manejo explícito del caso "archivado" (HTTP
409) y botón dedicado **"Publicar en UBIGUIA"**, separado de "Guardar", con
reconciliación de estado contra el paquete actual (`_refrescar_boton_
publicar()`) para habilitarlo solo cuando hay un `poi_codigo` confirmado por
UBIGUIA. 357 líneas de tests (`test_oct3c_publicacion.py`).

**Archivos responsables:** `ubiguia_client.py` (`publicar_poi`,
`ResultadoPublicacion`), `ui_investigacion.py`.

---

## 2. Diferencias respecto del paquete entregado a Octavio

`poi_packages/bosque.json` tiene exactamente 20 campos de nivel superior:
`schema_version`, `package`, `poi`, y las 17 colecciones (`obras` [9],
`elementos` [11], `subelementos` [0], `personas` [14], `historias` [0],
`acontecimientos` [0], `simbolos` [1], `relaciones` [12], `fuentes` [24],
`evidencias` [28], `afirmaciones` [24], `discrepancias` [2], `contenidos`
[8], `imagenes` [1], `zonas_imagen` [0], `juegos_observacion` [2], `audios`
[2]).

El `ESQUEMA_POI_PACKAGE` del Editor (`contrato.py:470-501`) **ya tiene
exactamente esos mismos 20 campos** de nivel superior — estructuralmente el
exportador puede producir el shape completo con colecciones vacías donde
corresponde (`subelementos`, `historias`, `acontecimientos`, `zonas_imagen`
vacíos en el propio Bosque real: coincide). Las diferencias reales no están
en el conteo de campos sino en el **contenido** de dos de ellos:

| Campo | Bosque (Octavio) | Editor hoy | Motivo |
|---|---|---|---|
| `poi.geodata` | `{latitud, longitud}` presente | Ausente siempre (ni en el schema ni en el ensamblado) | `contrato._POI` nunca sincronizado con OCT-1A |
| `poi.destino_ref` | Presente (código de ciudad) | Ausente siempre | Mismo motivo; no hay selector de destino en el Editor |
| `imagenes` | 1 entrada real (REMOTE_URL + autor + derechos) | `[]` siempre, incondicional | No existe ningún mecanismo de entrada (ni manifiesto ni UI) |
| `audios` | 2 entradas, duración verificada con `ffprobe` | 0-N entradas si existe `_research/audios.json` escrito a mano; duración nunca verificada contra el binario | Falta UI de autoría del manifiesto; falta verificación de duración |

El resto de las colecciones (`obras`, `elementos`, `personas`, `simbolos`,
`relaciones`, `fuentes`, `evidencias`, `afirmaciones`, `discrepancias`,
`contenidos`, `juegos_observacion`) se generan hoy con la misma forma y
calidad que las del Bosque real — no hay diferencia estructural ahí,
confirmado por los 4 POI reales ya guardados en UBIGUIA con 0 errores de
contrato.

---

## 3. Funcionalidades faltantes (resumen)

1. `poi.geodata` (latitud/longitud) y `poi.destino_ref` en el `poi_package`
   ensamblado — campos muertos ya existentes (`lat`/`lng` en `poi.json`) sin
   wiring, y selector de destino inexistente.
2. Entrada de datos para `imagenes[]` (asset REMOTE_URL + autor + derechos +
   fuente_ref + entidad_ref) — el contrato y el validador ya están listos,
   falta exclusivamente la captura.
3. Edición manual de contenidos/entidades ya generados, sin tener que
   volver a investigar con Anthropic.
4. UI para autoría de `_research/audios.json` (reemplaza la edición manual
   de JSON) y verificación de duración contra el binario real.
5. Un exportador de "paquete de entrega" (POI_PACKAGE + audios + imágenes +
   manifiesto con SHA-256 + documentación), equivalente a
   `delivery/recorrido_02/` de Octavio — `zip_export.py` no es reutilizable
   para esto.

---

## 4. Plan mínimo de implementación, ordenado por dependencias

```text
Tarea 1: poi.geodata + poi.destino_ref         (sin dependencias)
Tarea 2: imagenes[] por manifiesto             (sin dependencias, en paralelo con 1)
Tarea 3: exportador de paquete de entrega       (depende de 1 y 2 para un paquete completo;
                                                  se puede construir antes y exportar lo
                                                  que exista en cada momento)
Tarea 4: UI de autoría de audios.json           (independiente; mejora 1.3, no bloquea nada)
Tarea 5: edición de contenidos/entidades         (independiente, la más grande; puede ir en
                                                  paralelo con cualquiera de las anteriores)
```

No hay ninguna dependencia hacia UBIGUIA (backend): las 5 tareas son
enteramente del lado del Editor, reutilizando endpoints y campos ya
existentes (`GET /api/v1/recorridos/admin/ciudades` para destino,
`poi.geodata`/`poi.destino_ref` ya aceptados por el backend desde OCT-1A).
No requieren tocar el contrato POI v1.0.

### Tarea 1 — `poi.geodata` + `poi.destino_ref`

- Agregar un campo editable de latitud/longitud al crear/editar un POI en
  `ui_main.py` (los campos `lat`/`lng` de `poi.json` ya existen, solo hace
  falta leerlos/escribirlos desde la UI en vez de dejarlos siempre vacíos).
- Agregar `UbiguiaApiClient.listar_ciudades()` (mismo patrón que
  `listar_pois()`, contra `GET /api/v1/recorridos/admin/ciudades`, ya
  existente en UBIGUIA) y un selector de destino en `ui_main.py` reutilizando
  el patrón de `ask_poi_padre()` (M7.5): combo poblado en vivo, sin texto
  libre.
- En `ensamblador.ensamblar_poi_package()`, fusionar `geodata`/`destino_ref`
  desde `poi.json` dentro de `paquete["poi"]` **después** del ensamblado
  determinista (mismo patrón que `audios.py`: el LLM nunca ve ni produce
  estos campos, se agregan localmente en ETAPA 3).
- Actualizar `contrato._POI` para documentar los campos opcionales (no se
  envían a Claude, pero deben aceptarse en la validación local).
- Actualizar `validador.py` si corresponde verificar rango de
  latitud/longitud localmente (el backend ya lo hace, pero fallar rápido en
  el Editor es preferible).

**Archivos a modificar:** `ui_main.py`, `ubiguia_client.py`, `poi_manager.py`
(si se decide persistir el destino en `poi.json`), `ensamblador.py`,
`contrato.py`, `validador.py`. **Tests:** nuevos en
`test_poi_package_ensamblador.py` o similar (mirroring
`test_poi_package_audios.py`), más smoke test de UI.

### Tarea 2 — `imagenes[]` por manifiesto

- Crear `src/motor_investigacion/poi_package/imagenes.py`, mismo patrón que
  `audios.py` pero más simple (no hay archivo que copiar: solo
  `REMOTE_URL`): lee `_research/imagenes.json`, normaliza al shape de
  `contrato._IMAGEN`.
- Wiring en `ensamblador.ensamblar_poi_package()` (parámetro `imagenes`
  opcional, mismo criterio que `audios`) y en `motor.ejecutar_etapa3_
  ensamblado()`.
- UI mínima opcional en esta misma tarea (puede diferirse): un formulario
  simple para agregar una entrada (URL, autor, derechos, fuente_ref,
  entidad_ref) sin tocar las pestañas de solo lectura existentes.

**Archivos a modificar:** nuevo `imagenes.py`, `ensamblador.py`, `motor.py`.
**Tests:** nuevo `test_poi_package_imagenes.py`, mismo estilo que el de
audios.

### Tarea 3 — Exportador de paquete de entrega

- Nuevo `tools/exportar_entrega.py` (o acción de UI): dado un `poi_dir`,
  copia `_research/poi_package.json` a `poi_packages/<nombre>.json`, resuelve
  y copia los MP3/imágenes referenciados, genera `MANIFEST.json` con
  SHA-256 y tamaños (mismo criterio ya usado para `delivery/recorrido_02/`),
  y arma el ZIP final.
- No reescribir `zip_export.py` existente (es de otro flujo, se deja
  intacto) — este es un exportador nuevo y específico de POI_PACKAGE.

**Archivos a modificar:** nuevo `tools/exportar_entrega.py`. **Tests:**
nuevo `test_exportar_entrega.py` contra un `poi_dir` de fixture.

### Tarea 4 — UI de autoría de `audios.json`

- Formulario simple en la ventana de revisión (nueva pestaña o diálogo):
  lista de contenidos del POI actual (ya disponibles en el `poi_package`
  ensamblado) + campo para asociar un MP3 local y su duración declarada.
  Escribe/actualiza `_research/audios.json` con el mismo shape que ya
  consume `audios.cargar_audios()` — sin cambiar ese módulo.
- Opcional en la misma tarea: verificar duración real del MP3 con una
  librería ligera (`mutagen` o invocar `ffprobe` si está disponible) y
  advertir si no coincide con lo declarado — mismo criterio usado a mano
  para validar los 4 MP3 de Octavio.

**Archivos a modificar:** `ui_investigacion.py` (nueva pestaña/diálogo).
**Tests:** nuevos, estilo `test_ui_investigacion.py`.

### Tarea 5 — Edición de contenidos/entidades

- Alcance mínimo recomendado (evitar un editor JSON genérico): permitir
  editar in-place el texto de `contenidos[].texto.es`/`titulo.es` y el
  `nombre` de `poi`/`obras`/`elementos`/`personas` desde la pestaña
  "POI_PACKAGE" existente (reemplazar el widget de solo lectura por uno
  editable en esos campos puntuales), persistiendo el resultado en
  `_research/poi_package.json` antes de validar/guardar.
- Los campos editoriales más propensos a necesitar corrección manual son
  justamente texto/nombre (confirmado por el caso real de M7.4B, donde hubo
  que corregir `poi.nombre` a mano con `migracion.py`) — no es necesario
  habilitar edición de `afirmaciones`/`evidencias`/`relaciones` en esta
  primera vuelta.

**Archivos a modificar:** `ui_investigacion.py` (pestaña "POI_PACKAGE"),
posiblemente un nuevo módulo de escritura segura en
`poi_package/editor_manual.py`. **Tests:** nuevos.

---

## 5. Criterios de aceptación

- **Tarea 1:** un POI nuevo creado desde cero, con solo investigación
  real (sin tocar el package a mano), produce `poi.geodata` y
  `poi.destino_ref` poblados; `Validar en UBIGUIA` pasa sin
  `UNKNOWN_DESTINO_CODE`; el POI aparece con coordenadas correctas al
  consultarlo por la API pública de UBIGUIA tras publicar.
- **Tarea 2:** un `_research/imagenes.json` con una entrada `REMOTE_URL` +
  `autor` + `derechos` produce exactamente esa entrada en
  `poi_package.imagenes`, pasa validación local y remota, y aparece en la
  respuesta pública del POI tras publicar.
- **Tarea 3:** ejecutar el exportador sobre un POI ya guardado en UBIGUIA
  (ej. Rufina Cambaceres) produce una carpeta/ZIP con la misma estructura
  que `delivery/recorrido_02/` (poi_packages/, audios/, imagenes/,
  MANIFEST.json con SHA-256 correctos verificables con `Get-FileHash`/
  `sha256sum`).
- **Tarea 4:** un operador sin editar ningún JSON a mano puede asociar un
  MP3 existente a un contenido y obtener un `poi_package.audios` idéntico al
  que hoy requiere edición manual.
- **Tarea 5:** corregir el texto de un `contenido` o el `nombre` de una
  entidad desde la ventana de revisión, sin volver a llamar a Anthropic,
  persiste correctamente y se refleja en `Validar en UBIGUIA`.

En todos los casos: regresión completa de la suite existente sin romper
ningún test actual (291+ tests a la fecha del último conteo confirmado,
más los agregados por OCT-3C/audios no recontados en este análisis).

---

## 6. Estimación de esfuerzo

| Tarea | Esfuerzo | Riesgo |
|---|---:|---|
| 1. `geodata`/`destino_ref` | 0.5–1 día | Bajo (mismo patrón ya probado en M7.5 y en `audios.py`) |
| 2. `imagenes[]` por manifiesto | 0.5–1 día | Bajo (subconjunto más simple de la Tarea de audios ya resuelta) |
| 3. Exportador de entrega | 1–1.5 días | Bajo-medio (lógica ya validada a mano en UBIGUIA, solo falta generalizarla a script) |
| 4. UI de autoría de audios | 1–2 días | Medio (UI nueva + posible dependencia de `mutagen`/`ffprobe`) |
| 5. Edición de contenidos | 2–4 días | Medio-alto (la única que toca UI de edición real; alcance debe mantenerse acotado para no derivar en un editor JSON genérico) |
| **Total** | **5–9.5 días** | — |

---

## 7. Primera tarea concreta de implementación

**Tarea 1 — `poi.geodata` + `poi.destino_ref`.**

Motivo de la priorización:

- Es la laguna de mayor impacto funcional real: sin coordenadas, un POI
  nuevo no puede aparecer en "cerca de mí" ni en el mapa de la app, aunque
  todo el resto del contenido esté perfecto.
- Es la de menor riesgo y menor esfuerzo: reutiliza un campo que ya existe
  en `poi.json` (`lat`/`lng`, hoy muerto) y un patrón de UI ya construido y
  probado en producción (`ask_poi_padre()`, M7.5) para el selector de
  destino.
- No requiere ningún cambio en el contrato real de UBIGUIA (los campos ya
  existen desde OCT-1A) ni en el prompt de Claude (se fusiona
  deterministamente en ETAPA 3, igual que los audios) — cero riesgo de
  romper la generación estructurada existente.
- Desbloquea parcialmente la Tarea 3 (exportador), que de lo contrario
  produciría paquetes de entrega sistemáticamente incompletos frente al
  estándar ya fijado por Octavio.

Primer paso concreto, acotado a una sola sesión de trabajo: implementar la
fusión en `ensamblador.py` (leer `poi.json` del `poi_dir`, agregar
`geodata`/`destino_ref` a `paquete["poi"]` si están presentes y no vacíos) +
su test dedicado con un `poi.json` de fixture — sin tocar todavía la UI de
captura. Esto permite validar el wiring de punta a punta (incluyendo una
prueba real de `Validar en UBIGUIA` contra el backend) antes de construir
los formularios de entrada.
