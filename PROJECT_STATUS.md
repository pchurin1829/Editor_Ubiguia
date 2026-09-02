# PROJECT STATUS

Este documento refleja únicamente el estado actual del proyecto.

No constituye un historial de cambios. Para el detalle de las implementaciones realizadas deberá consultarse el CHANGELOG del proyecto.

---

# Estado General

Proyecto operativo.

Repositorio sincronizado con GitHub.

La estructura definitiva del Editor UBIGUIA se encuentra establecida.

Actualmente el desarrollo se encuentra dividido en dos grandes áreas:

- Editor de POIs
- Motor de Investigación

---

# Editor de POIs

## Implementado

✔ Organización definitiva de carpetas

✔ Gestión de imágenes

✔ Gestión de videos

✔ Gestión de audios

✔ Configuración local

✔ Alta y edición de POIs

✔ Generación de artículos mediante IA

✔ Sistema de Prompts

✔ Corrección del modal de Categoría

## Validado

✔ Organización de carpetas

✔ Gestión multimedia

✔ Configuración local

✔ Funcionamiento general del Editor

Pendiente únicamente la validación manual definitiva del modal de Categoría.

---

# Motor de Investigación

## Implementado

✔ Arquitectura del Motor de Investigación

✔ Flujo editorial completo

    Investigar → Revisar → Aprobar

✔ Proveedor Simulado

✔ Proveedor Anthropic

✔ Sistema de Prompts externos

✔ Infraestructura para versiones de Prompt

✔ Prompt Maestro de Investigación v1.0 integrado como prompt operativo

✔ Contrato real de salida estructurada (borrador, fuentes, contradicciones, observaciones, nivel de confianza)

✔ Búsqueda web integrada (herramienta oficial `web_search_20250305` del SDK de Anthropic)

✔ Integración con el Editor

✔ Telemetría y costos por intento de investigación

✔ Suite de pruebas automatizadas

✔ POI_PACKAGE v1.0 (M7.2A) -- resultado estructurado granular compatible con el contrato real implementado en UBIGUIA

## Motor anterior vs. Motor nuevo (M7.2A)

```text
Motor anterior (v1.0):
Research Agent → POI_MASTER_BORRADOR.md (texto narrativo, sin trazabilidad granular)

Motor nuevo (v2.0, M7.2A):
Research Agent
      ↓
POI_PACKAGE (conocimiento granular: afirmaciones + evidencia + fuentes tipadas)
      ↓
validación local básica (motor_investigacion/poi_package/validador.py)
      ↓
revisión humana (pestañas "POI_PACKAGE" y "Validación" en la ventana de revisión)
      ↓
(futuro M7.2B) Backend UBIGUIA -- POST /api/v1/internal/poi-packages
```

`POI_MASTER.md`/`POI_MASTER_BORRADOR.md` se siguen produciendo en paralelo durante la transición (no se eliminaron); `poi_package.json` es, desde M7.2A, el resultado estructurado canónico de una investigación, guardado como artefacto separado de `research.json` (que sigue siendo únicamente metadata de ejecución -- estado, proveedor, fuentes planas, contradicciones).

## Estado actual

Motor completamente operativo para la etapa actual.

El Prompt Maestro de Investigación v1.0 (`Docs/prompts/PROMPT_MAESTRO_INVESTIGACION_v1.0.md`) es la única fuente operativa del prompt utilizado por `ProveedorInvestigacionAnthropic`. El placeholder `PROMPT_INVESTIGACION_v1.md` fue retirado.

`ProveedorInvestigacionAnthropic` ya solicita búsqueda web real (herramienta oficial del SDK) en la misma llamada que genera la respuesta estructurada, y valida los errores propios de esa herramienta. La investigación completa (POI_MASTER definitivo con contenido verificado, contradicciones reales, nivel de confianza calculado a partir de fuentes reales) todavía está pendiente de integración — queda para el Paso 5B.

Cada intento de investigación (exitoso o fallido, en cualquier fase) genera una `MetricasInvestigacion` — modelo, duración, llamadas lógicas a la API, tokens de entrada/salida/caché, uso de Web Search y costo estimado (`src/motor_investigacion/costos.py`, tarifas oficiales versionadas, cálculo con `Decimal`) — que el Motor persiste en `_research/metricas.json` (acumulativo, escritura atómica), tanto en éxito como en error (`ANTES_DE_LLAMAR`, `LLAMADA_HTTP`, `VALIDACION_BUSQUEDA_WEB`, `RESPUESTA_VACIA`, `PARSEO_JSON`, `VALIDACION_ESTRUCTURA`). El proveedor simulado reporta la misma telemetría con costo determinístico en cero.

### M7.2A — POI_PACKAGE v1.0 en el Motor de Investigación

Implementado (sin enviar nada a ningún backend -- ver `Docs/prompts/PROMPT_MAESTRO_INVESTIGACION_v2.0.md` y `src/motor_investigacion/poi_package/`):

- `motor_investigacion/poi_package/contrato.py`: espejo local, de solo lectura, del contrato real `app/api/v1/schemas/poi_package.py` de UBIGUIA (verificado línea por línea contra el commit `fbbb0304774baeabc01bbe3512bf3e38056d31b0` de la rama `pablo-v1`) -- enums fijos, JSON Schema de las 17 colecciones, y una foto orientativa de los catálogos ya sembrados (`CATALOGOS_CONOCIDOS`, M5.2/M6.2).
- `motor_investigacion/poi_package/normalizacion.py`: punto único de generación de `codigo` (`normalizar_codigo()`, `hacer_codigo_unico()`) -- ningún otro archivo implementa su propia variante.
- `motor_investigacion/poi_package/validador.py`: validación local básica (sin red, sin conocer el estado real de UBIGUIA) -- codigo faltante/duplicado, referencia inexistente (advertencia, no error: puede ser reutilización real contra UBIGUIA), enum inválido, claim sin evidencia, más de un CONTENIDO PRINCIPAL por entidad, autoreferencia en RELACION, `LOCAL_UPLOAD` (rechazado), imagen sin `derechos` (advertencia editorial).
- `entidad.ResultadoInvestigacion.paquete_poi`, `adaptador.escribir_poi_package()`/`leer_poi_package()`: `_research/poi_package.json`, artefacto separado de `research.json`.
- `motor.ejecutar_investigacion()`: escribe `poi_package.json`, corre la validación local y registra un evento `PACKAGE_VALIDATED` (o `PACKAGE_MISSING`) en `historial.json` -- nunca bloquea la investigación por errores de validación (la revisión humana es la instancia que decide).
- `ProveedorInvestigacionSimulado`: produce un POI_PACKAGE mínimo pero íntegramente válido (ejercita toda la tubería sin red).
- `ProveedorInvestigacionAnthropic`: `ESQUEMA_RESPUESTA_ESTRUCTURADA` extendido con `poi_package` (Structured Outputs); prompt operativo cambiado a `PROMPT_MAESTRO_INVESTIGACION_v2.0.md` (unifica la voz editorial de v1.0 con la metodología epistemológica de `PROMPT_MAESTRO_INVESTIGACION_v1.1.md` de UBIGUIA, usando los nombres de campo reales del contrato).
- UI (`ui_investigacion.py`): dos pestañas nuevas en la ventana de revisión -- "POI_PACKAGE" (JSON formateado) y "Validación" (tabla de errores/advertencias) -- sin tocar `ui_main.py`.
- Tests nuevos: `test_poi_package_normalizacion.py`, `test_poi_package_validador.py`, `test_poi_package_golden_case.py` (golden case Sarmiento, guardado/reapertura sin pérdida, `research.json` independiente de `poi_package.json`) -- **45 pruebas nuevas**, más ajustes en 3 archivos existentes (`test_proveedor_anthropic.py`, `test_motor_investigacion.py`, `test_ui_investigacion.py`) cuyos fixtures ahora incluyen `poi_package`.

**Límite real descubierto en la prueba controlada (2026-09-02, cero tokens facturados):** la API de Anthropic rechaza el esquema completo de 17 colecciones en una sola llamada estructurada — `400 invalid_request_error: "The compiled grammar is too large..."`. Confirmado por bisección manual que no es un problema de `MAX_TOKENS_RESPUESTA` sino del tamaño/complejidad del JSON Schema para constrained decoding (el subconjunto de 9 colecciones estructurales solo, ~3200 caracteres, sí compila; agregar el sobre legado de 5 campos, ~4260 caracteres, ya vuelve a fallar). **`ProveedorInvestigacionAnthropic` real todavía no funciona de punta a punta contra la API real con este esquema** -- solo `ProveedorInvestigacionSimulado` (offline) ejercita el flujo completo hoy. Deuda explícita para el próximo incremento: dividir la llamada estructurada en 2-3 pasos secuenciales, o resignar `output_config.format` estricto para el sobre completo y apoyarse más en `poi_package/validador.py`. Ver comentario extenso en `proveedor_anthropic.py` junto a `ESQUEMA_RESPUESTA_ESTRUCTURADA`.

Total de pruebas automatizadas:

201 pruebas — todas aprobadas (156 previas a M7.2A + 45 nuevas).

---

# Etapa Actual

FASE 2 — Editor de POIs

FASE 3 — Motor de Investigación

---

# Próxima Tarea

## Editor

- Validar manualmente el modal de Categoría.

## Motor de Investigación

- **M7.2A.1 (bloqueante para investigación real con POI_PACKAGE):** dividir `ESQUEMA_RESPUESTA_ESTRUCTURADA` en 2-3 llamadas estructuradas secuenciales dentro de `ProveedorInvestigacionAnthropic.investigar_entidad()` -- el esquema completo de 17 colecciones excede el límite de "compiled grammar" de Anthropic (ver hallazgo M7.2A arriba). Sin esto, ninguna investigación real (solo el proveedor simulado) puede producir un `poi_package.json`.
- Repetir la validación real controlada de Casa Curutchet (única llamada, con telemetría y costo ahora registrados en `_research/metricas.json`) -- una vez resuelto M7.2A.1.
- Paso 5B: integrar la búsqueda web ya disponible en una investigación completa (POI_MASTER definitivo, contradicciones reales, nivel de confianza calculado).
- Validarlo utilizando POIs reales.
- M7.2B: integrar el envío real de `poi_package.json` al endpoint `POST /api/v1/internal/poi-packages` de UBIGUIA (fuera de alcance de M7.2A).

---

# Pendiente para etapas futuras

Editor

- Historial
- Versionado
- Validación automática
- Revisión automática
- Administración multimedia
- Exportación
- Sincronización con la App

Motor de Investigación

- Descubrimiento automático de entidades
- Traducción automática
- Generación de audio
- Exportación ZIP
- Integración completa con el flujo editorial

---

# Última actualización

El Editor UBIGUIA se encuentra estable.

El Motor de Investigación se encuentra implementado y listo para comenzar la etapa de validación editorial mediante el Prompt Maestro de Investigación.