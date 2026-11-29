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
