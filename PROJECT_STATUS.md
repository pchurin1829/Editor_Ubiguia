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

## Motor anterior vs. Motor nuevo (M7.2B)

```text
Motor legado (v1.0, PROMPT_MAESTRO_INVESTIGACION_v1.0.md):
Research Agent → POI_MASTER_BORRADOR.md (texto narrativo, sin trazabilidad granular)
(sigue existiendo tal cual, ejecutar_investigacion() / btn "Investigar POI")

Pipeline turístico (M7.2A2, 3 etapas, PROMPT_ETAPA1/2_*.md):
ETAPA 1: Investigación (Anthropic real + Web Search, 2 llamadas HTTP internas)
      ↓ research_knowledge.json
ETAPA 2: Experiencia turística (Anthropic real, sin Web Search)
      ↓ research_experience.json
ETAPA 3: Ensamblado (código local, determinista, sin IA)
      ↓ poi_package.json + POI_MASTER_BORRADOR.md/fuentes.md derivados
validación local básica (motor_investigacion/poi_package/validador.py)
      ↓
revisión humana (pestañas "POI_PACKAGE" y "Validación" en la ventana de revisión)
      ↓
[Validar en UBIGUIA] -- POST /api/v1/internal/poi-packages/validate (M7.2B, ubiguia_client.py)
      ↓
confirmación humana explícita (resumen simple, sin IDs de PostgreSQL)
      ↓
[Guardar en UBIGUIA] -- POST /api/v1/internal/poi-packages (M7.2B)
```

`POI_MASTER.md`/`POI_MASTER_BORRADOR.md` se siguen produciendo (en el flujo legado, redactados por Claude; en el pipeline turístico, derivados deterministamente del `poi_package` ya ensamblado); `poi_package.json` es el resultado estructurado canónico, guardado como artefacto separado de `research.json` (que sigue siendo únicamente metadata de ejecución -- estado, proveedor, fuentes planas, contradicciones).

**M7.2A intentó** que `ProveedorInvestigacionAnthropic` (llamada única) produjera el `poi_package` completo de 17 colecciones en la misma llamada que el borrador narrativo -- revertido en M7.2A2 tras confirmar que la API de Anthropic rechaza ese esquema (`400 "The compiled grammar is too large"`). `ProveedorInvestigacionAnthropic.investigar_entidad()` volvió a su alcance original (solo narrativo, `PROMPT_MAESTRO_INVESTIGACION_v1.0.md` de nuevo operativo); el resultado granular real ahora se obtiene exclusivamente por el pipeline de 3 etapas de abajo.

**Guardar en UBIGUIA NO publica nada en la App** (sección 18 de M7.2B): el contenido queda en los mismos estados editoriales seguros que ya fijaba el backend (`BORRADOR`/`PROPUESTO`) -- ninguna operación de publicación existe todavía en este circuito.

### M7.2B — Editor conectado con la API POI_PACKAGE de UBIGUIA

Implementado (sin tocar UBIGUIA -- el contrato ya implementado en M7.1C fue suficiente):

- `motor_investigacion/ubiguia_client.py` (nuevo, aislado de `proveedor_anthropic.py`): `UbiguiaApiClient` (`validar_poi_package()`/`guardar_poi_package()`, síncrono, mismo estilo que el cliente de Anthropic), login JWT reutilizando `POST /api/v1/admin/login` (mismo mecanismo `get_current_admin` que ya protege `/admin` -- deuda de rol editorial dedicado documentada en UBIGUIA, no resuelta acá), token cacheado por instancia con un único reintento de login ante 401. `ResultadoIngesta`/`ErrorIngesta` espejan `IngestionResult`/`IngestionError` reales; `ErrorIngesta.mensaje_legible()` traduce los códigos de error conocidos (`UNKNOWN_CATALOG_CODE`, `CLAIM_WITHOUT_EVIDENCE`, `UNKNOWN_REFERENCE`, `IMMUTABLE_STRUCTURE_CONFLICT`, etc.) a mensajes humanos sin ocultar `path`/`code`/`message` técnicos.
- Configuración en `.env.local` (gitignored, mismo archivo que ya usaba `ANTHROPIC_API_KEY`): `UBIGUIA_API_URL`, `UBIGUIA_ADMIN_EMAIL`, `UBIGUIA_ADMIN_PASSWORD`. Sin ellas, `crear_cliente_desde_env()` lanza `ErrorConfiguracionUbiguia` con un mensaje claro -- nunca las pide de forma interactiva ni inventa un valor.
- UI (`ui_investigacion.py`, ventana de revisión): botones **"Validar en UBIGUIA"** / **"Guardar en UBIGUIA"** + estado simple (`No validado`/`Validado`/`Guardado`/`Error`). Validación LOCAL primero (si hay errores, nunca llama al backend); "Guardar" pide confirmación humana explícita con un resumen simple (POI, cantidad de Principal/Saber Más/juegos, cantidad de fuentes/afirmaciones -- sin IDs de PostgreSQL) antes de validar remoto + persistir.
- **Bug real encontrado y corregido al conectar con la API real**: el `poi_package.json` que arma `ensamblador.py` desde M7.2A/M7.2A2 no incluía el campo `package` (`PackageMetadata`: `source_type`/`actor`/`generated_at`), OBLIGATORIO en el contrato real de UBIGUIA -- ningún test offline lo detectó porque ninguno construye el payload real contra el schema HTTP del backend. UBIGUIA rechazaba cualquier package del Editor antes de llegar siquiera al servicio de ingesta. Corregido en `ensamblador.ensamblar_poi_package()`; `contrato.py` y `validador.py` (`_validar_package_metadata`) actualizados para reflejarlo.
- **Segundo bug real de fidelidad, encontrado en la misma prueba**: el golden case Sarmiento (`test_poi_package_golden_case.py`, escrito a mano en M7.2A) apuntaba `evidencia-sarmiento-piso-visual` a la fuente oficial en vez de a la fuente física real (`fuente-fotos-aportadas-sarmiento-m61c`) -- un `IMMUTABLE_STRUCTURE_CONFLICT` real contra UBIGUIA lo reveló; corregido con el dato verificado directamente en la base.
- Tests offline nuevos: `test_ubiguia_client.py` (login, token cacheado/reintento en 401, error remoto de negocio vs. excepción de transporte, error de autenticación, backend no disponible, traducción de errores, configuración faltante) + 9 pruebas de UI (`PruebasIntegracionUbiguia` en `test_ui_investigacion.py`: validar exitoso/con error, guardar con confirmación/cancelación/rechazo remoto) -- **29 pruebas nuevas**, ninguna requiere UBIGUIA levantado.
- **Prueba real de integración** (UBIGUIA local, `uvicorn` + Postgres real puerto 5433, admin sembrado con `tools/seed_admin.py`, golden case Sarmiento -- ya existente en la base real desde M6.3B/M7.1C):
  - `validate` (dry-run): éxito, 0 errores.
  - **Primer `ingest` real**: éxito -- 1 creado (un vínculo `contenido_afirmaciones` genuinamente nuevo, aditivo, no un duplicado), 12 actualizados (texto editorial del fixture del Editor, representativo/parafraseado desde M7.2A, difiere del texto real ya guardado en varios campos), 27 reutilizados. **0 duplicados** en todos los casos (POI/OBRA/ELEMENTO/FUENTE/EVIDENCIA/AFIRMACION resueltos correctamente por `codigo`).
  - **Segundo `ingest` real** (mismo package, sin cambios): **0 creados, 0 actualizados, 27 reutilizados** -- idempotencia confirmada de punta a punta a través del cliente del Editor.
  - **Update controlado**: 1 campo editorial de `simbolo-damero` modificado → exactamente 1 `UPDATE` (`{"simbolos": 1}`), 0 duplicados; revertido y reingresado para dejar la base igual que antes de la prueba.
  - Estados editoriales verificados directamente en la base tras las tres pruebas: POI en `BORRADOR`, `contenido-sarmiento-principal` en `BORRADOR`, todas las afirmaciones de Sarmiento en `PROPUESTO` -- nada se publicó.
- Regresión completa del Editor: **256/256**, estable en corridas consecutivas.

### M7.3 — Primer POI nuevo real (Rufina Cambaceres): DETENIDO por catálogo faltante

Investigación real completa vía el pipeline de 3 etapas (`21-Tumba de Rufina Cambaceres`, `TURISMO/ARGENTINA/CABA/CABA/`) -- **cero cambios de código, cero programación específica para Rufina**: solo se usó `poi_manager.create_poi()` (ya existente, genérico) para crear la carpeta del POI. Resultado epistemológicamente sólido: la leyenda de la "catalepsia"/"murió dos veces" quedó correctamente tipada `LEYENDA` (certeza MEDIA, nunca `HECHO_DOCUMENTADO`), con una hipótesis alternativa (necrofilia, Dr. Raffo) y 4 discrepancias abiertas registradas; contenido turístico (1 PRINCIPAL 86 palabras, 3 SABER_MAS, 2 juegos) nunca afirma la leyenda como hecho. `poi.codigo` resuelto correctamente a `poi-cementerio-recoleta` (el real, sin intervención) -- validación local: 0 errores, 0 advertencias. Costo real: ~USD 0.50 (2 llamadas de ETAPA 1 con 6 búsquedas + 1 de ETAPA 2).

**Validar en UBIGUIA rechazó el package**: `UNKNOWN_CATALOG_CODE` -- `'SUBELEMENTO_ESCULTORICO' no existe en tipos_subelemento`. Causa raíz confirmada: `tipos_subelemento` está **vacío** en la base real (0 códigos reales sembrados desde M5.1/M5.2, solo un residuo de test) y `PROMPT_ETAPA1_INVESTIGACION_v1.0.md` no da ninguna guía sobre qué código usar para SUBELEMENTO -- el Research Agent, sin nada que reutilizar, inventó uno razonable pero inexistente. Esto **no es específico de Rufina**: cualquier investigación real que legítimamente necesite un nivel SUBELEMENTO tropieza con lo mismo hasta que se tome una decisión de producto (qué tipos de subelemento sembrar, o instruir al prompt a no proponer subelementos todavía). Por regla explícita del incremento, **no se autocreó el catálogo, no se guardó el package, no se modificó el prompt ni la base** -- el hallazgo queda documentado para resolverse aparte. La carpeta de investigación de Rufina se conserva completa (incluye `poi_package.json`) para reutilizarse sin re-investigar en cuanto el catálogo se resuelva.

## Estado actual

Motor completamente operativo para la etapa actual.

El Prompt Maestro de Investigación v1.0 (`Docs/prompts/PROMPT_MAESTRO_INVESTIGACION_v1.0.md`) es la única fuente operativa del prompt utilizado por `ProveedorInvestigacionAnthropic`. El placeholder `PROMPT_INVESTIGACION_v1.md` fue retirado.

`ProveedorInvestigacionAnthropic` ya solicita búsqueda web real (herramienta oficial del SDK) en la misma llamada que genera la respuesta estructurada, y valida los errores propios de esa herramienta. La investigación completa (POI_MASTER definitivo con contenido verificado, contradicciones reales, nivel de confianza calculado a partir de fuentes reales) todavía está pendiente de integración — queda para el Paso 5B.

Cada intento de investigación (exitoso o fallido, en cualquier fase) genera una `MetricasInvestigacion` — modelo, duración, llamadas lógicas a la API, tokens de entrada/salida/caché, uso de Web Search y costo estimado (`src/motor_investigacion/costos.py`, tarifas oficiales versionadas, cálculo con `Decimal`) — que el Motor persiste en `_research/metricas.json` (acumulativo, escritura atómica), tanto en éxito como en error (`ANTES_DE_LLAMAR`, `LLAMADA_HTTP`, `VALIDACION_BUSQUEDA_WEB`, `RESPUESTA_VACIA`, `PARSEO_JSON`, `VALIDACION_ESTRUCTURA`). El proveedor simulado reporta la misma telemetría con costo determinístico en cero.

### M7.2A — POI_PACKAGE v1.0 en el Motor de Investigación

Implementado (sin enviar nada a ningún backend -- ver `src/motor_investigacion/poi_package/`). `PROMPT_MAESTRO_INVESTIGACION_v2.0.md` (mencionado en la implementación original de esta sección) quedó histórico: nunca operativo para una llamada real de punta a punta (ver M7.2A2) -- su metodología unificada sí se reutilizó para escribir `PROMPT_ETAPA1_INVESTIGACION_v1.0.md`/`PROMPT_ETAPA2_EXPERIENCIA_v1.0.md`.

- `motor_investigacion/poi_package/contrato.py`: espejo local, de solo lectura, del contrato real `app/api/v1/schemas/poi_package.py` de UBIGUIA (verificado línea por línea contra el commit `fbbb0304774baeabc01bbe3512bf3e38056d31b0` de la rama `pablo-v1`) -- enums fijos, JSON Schema de las 17 colecciones, y una foto orientativa de los catálogos ya sembrados (`CATALOGOS_CONOCIDOS`, M5.2/M6.2).
- `motor_investigacion/poi_package/normalizacion.py`: punto único de generación de `codigo` (`normalizar_codigo()`, `hacer_codigo_unico()`) -- ningún otro archivo implementa su propia variante.
- `motor_investigacion/poi_package/validador.py`: validación local básica (sin red, sin conocer el estado real de UBIGUIA) -- codigo faltante/duplicado, referencia inexistente (advertencia, no error: puede ser reutilización real contra UBIGUIA), enum inválido, claim sin evidencia, más de un CONTENIDO PRINCIPAL por entidad, autoreferencia en RELACION, `LOCAL_UPLOAD` (rechazado), imagen sin `derechos` (advertencia editorial).
- `entidad.ResultadoInvestigacion.paquete_poi`, `adaptador.escribir_poi_package()`/`leer_poi_package()`: `_research/poi_package.json`, artefacto separado de `research.json`.
- `motor.ejecutar_investigacion()`: escribe `poi_package.json`, corre la validación local y registra un evento `PACKAGE_VALIDATED` (o `PACKAGE_MISSING`) en `historial.json` -- nunca bloquea la investigación por errores de validación (la revisión humana es la instancia que decide).
- `ProveedorInvestigacionSimulado`: produce un POI_PACKAGE mínimo pero íntegramente válido (ejercita toda la tubería sin red).
- `ProveedorInvestigacionAnthropic`: intentó `ESQUEMA_RESPUESTA_ESTRUCTURADA` extendido con `poi_package` en una sola llamada -- **revertido en M7.2A2** (ver esa sección más abajo); `investigar_entidad()` volvió a su alcance narrativo original.
- UI (`ui_investigacion.py`): dos pestañas nuevas en la ventana de revisión -- "POI_PACKAGE" (JSON formateado) y "Validación" (tabla de errores/advertencias) -- sin tocar `ui_main.py`.
- Tests nuevos: `test_poi_package_normalizacion.py`, `test_poi_package_validador.py`, `test_poi_package_golden_case.py` (golden case Sarmiento, guardado/reapertura sin pérdida, `research.json` independiente de `poi_package.json`) -- **45 pruebas nuevas**, más ajustes en 3 archivos existentes (`test_proveedor_anthropic.py`, `test_motor_investigacion.py`, `test_ui_investigacion.py`) cuyos fixtures ahora incluyen `poi_package`.

**Límite real descubierto en la prueba controlada (2026-09-02, cero tokens facturados):** la API de Anthropic rechaza el esquema completo de 17 colecciones en una sola llamada estructurada — `400 invalid_request_error: "The compiled grammar is too large..."`. **Resuelto en M7.2A2** (ver esa sección) dividiendo la generación en un pipeline de 3 etapas más chicas, en vez de seguir intentando que quepan en una sola llamada.

### M7.2A2 — Pipeline turístico de 3 etapas (resuelve el límite de M7.2A)

Implementado, sin enviar nada a UBIGUIA (sección 20 del incremento -- `POST /api/v1/internal/poi-packages[/validate]` sigue sin llamarse):

- **Diagnóstico previo**: medición empírica adicional (preflight, cero tokens) confirmó que ni siquiera subconjuntos de 9-11 colecciones compilan cuando se agrega la herramienta `web_search` (el presupuesto de "compiled grammar" lo comparten el esquema Y la herramienta) -- ver `motor_investigacion/poi_package/contrato_etapas.py` para el detalle exacto de qué combinaciones sí/no compilan.
- **ETAPA 1 (Investigación)**: `motor.ejecutar_etapa1_investigacion()` -- con `web_search` real, hace 2 llamadas Structured Outputs puertas adentro (`ESQUEMA_ETAPA1A_ESTRUCTURA`: poi/obras/elementos/subelementos/personas/simbolos/relaciones -- sin historias/acontecimientos, ver justificación en `contrato_etapas.py`; `ESQUEMA_ETAPA1B_EPISTEMOLOGIA`: fuentes/evidencias/afirmaciones/discrepancias, con el resultado de la 1A inyectado en el prompt para que reutilice los mismos `codigo` -- bug real encontrado y corregido en la primera prueba real, ver más abajo). Persiste `_research/research_knowledge.json`.
- **ETAPA 2 (Experiencia turística)**: `motor.ejecutar_etapa2_experiencia()` -- 1 llamada Structured Outputs, sin `web_search`, recibe el conocimiento de ETAPA 1 completo como contexto y produce `contenidos`/`juegos_observacion` con criterio editorial turístico explícito (80-150 palabras el PRINCIPAL, 60-150 cada SABER_MAS, 0-3 SABER_MAS, 0-2 juegos -- orientativo, no rígido). Persiste `_research/research_experience.json`.
- **ETAPA 3 (Ensamblado)**: `motor.ejecutar_etapa3_ensamblado()` + `poi_package/ensamblador.py` -- código local, determinista, sin IA. Rechaza (`ReferenciaEtapaInvalidaError`) si ETAPA 2 referenció un `codigo` que no existe en el conocimiento de ETAPA 1 (contenido/juego con claim o entidad inexistente). Deriva `POI_MASTER_BORRADOR.md`, `fuentes.md` y las claves legado de `research.json` directamente del `poi_package` ya ensamblado (ya no los redacta Claude en esta vía).
- `ProveedorEtapas` (`proveedor_etapas.py`, contrato agnóstico), `ProveedorAnthropicPorEtapas` (real, reutiliza `_crear_cliente`/`_construir_metricas`/traducción de errores de `ProveedorInvestigacionAnthropic` sin reescribirlos), `ProveedorEtapasSimulado` (offline).
- Prompts nuevos: `PROMPT_ETAPA1_INVESTIGACION_v1.0.md`, `PROMPT_ETAPA2_EXPERIENCIA_v1.0.md` (unifican la metodología de v1.0/v1.1/v2.0, con foco explícito en selección editorial turística -- v2.0 queda histórico).
- UI: botón "Generar experiencia turística", con las 3 fases visibles (`Investigando...`/`Creando experiencia turística...`/`Validando...`).
- Reintentos: `ejecutar_etapa2_experiencia()` nunca vuelve a llamar a ETAPA 1 -- lee `research_knowledge.json` ya persistido (verificado con un proveedor espía que confirma 0 llamadas adicionales).
- Golden case Sarmiento (M7.2A) adaptado: partido en conocimiento+experiencia y reensamblado -- produce **exactamente** el mismo `poi_package` original, sin agregar contenido.

**Bug real encontrado y corregido durante la primera prueba real** (no en tests offline): la llamada 1B (epistemología) no recibía el resultado de la 1A, así que inventaba variantes de `codigo` ligeramente distintas (`elemento-x` en vez de `obra-x`) -- ~9 de 18 afirmaciones quedaban con `entidad_ref` roto. Corregido inyectando el resultado real de la 1A en el prompt de la 1B (mismo criterio que ETAPA 2); confirmado con una segunda corrida real: 0 referencias rotas.

**Prueba real (Plaza Moreno, La Plata; en memoria, nunca escrita en ningún POI del repositorio; Claude Sonnet 5 + Web Search real + Structured Outputs real, 2026-09-02):** ETAPA 1 (2 llamadas, 6 búsquedas web exitosas) + ETAPA 2 (1 llamada) completas sin error; ensamblado con **0 errores bloqueantes**, 15 advertencias (todas de catálogo desconocido -- Plaza Moreno no es un cementerio, ningún catálogo real le corresponde todavía). Costo total estimado: **USD 0.59** (ETAPA 1: ~USD 0.53 en 2 llamadas + 6 búsquedas; ETAPA 2: ~USD 0.07). Contenido resultante evaluado como genuinamente turístico: PRINCIPAL de 99 palabras que abre con "Estás parado en el punto exacto donde nació La Plata"; 3 SABER_MAS de 79-89 palabras cada uno con ángulos distintos (una cápsula del tiempo, una estatua ausente 90 años, una leyenda urbana explícitamente desmentida en el propio texto -- "no tiene fundamento de ningún tipo"); 2 juegos de observación simples ("Buscá al Arquero Divino: notarás que le falta algo importante").

Tests nuevos: `test_pipeline_turistico.py` (ensamblador, referencias entre etapas, códigos estables, reintentos, guardar/reabrir, golden case adaptado) + 7 pruebas de UI en `test_ui_investigacion.py` -- **26 pruebas nuevas**. Regresión confirmada: `POI_MASTER_BORRADOR.md` legado sigue existiendo, `research.json` sigue funcionando, `ProveedorInvestigacionSimulado` (flujo legado) sigue funcionando sin cambios, la investigación real preexistente de Casa Curutchet sigue siendo legible sin haberse tocado.

Total de pruebas automatizadas:

256 pruebas — todas aprobadas (156 previas a M7.2A + 45 de M7.2A + 26 de M7.2A2 + 29 de M7.2B).

---

# Etapa Actual

FASE 2 — Editor de POIs

FASE 3 — Motor de Investigación

---

# Próxima Tarea

## Editor

- Validar manualmente el modal de Categoría.

## Motor de Investigación

- **Decidir qué hacer con `tipos_subelemento`** (bloqueante concreto encontrado en M7.3 con Rufina Cambaceres): sembrar al menos un código real (por ejemplo algo como `DETALLE_ESCULTORICO`), o instruir explícitamente a `PROMPT_ETAPA1_INVESTIGACION_v1.0.md` a no proponer SUBELEMENTO hasta que exista catálogo -- decisión de producto, no de código; una vez tomada, Rufina puede guardarse en UBIGUIA sin volver a investigar (queda persistida en `TURISMO/ARGENTINA/CABA/CABA/21-Tumba de Rufina Cambaceres/_research/poi_package.json`).
- **Retomar Rufina Cambaceres** (Validar en UBIGUIA → Guardar en UBIGUIA → probar idempotencia) una vez resuelto el punto anterior -- es el primer POI nuevo real completo pendiente de guardar.
- Administración/sincronización de catálogos entre Editor y UBIGUIA (mencionada como fuera de alcance en M7.2A2 sección 11 y otra vez en M7.2B/M7.3 sección 11) -- sigue sin resolverse; cada POI de un tipo no sembrado todavía sale con advertencias locales y, si se intenta guardar, con `UNKNOWN_CATALOG_CODE` desde UBIGUIA.
- Rol editorial dedicado en UBIGUIA (hoy el Editor se autentica como admin -- deuda documentada desde M7.1C, sigue sin resolverse).
- Cargar Mitre como próximo POI real (explícitamente fuera de alcance de M7.3).
- Repetir la validación real controlada de Casa Curutchet con el flujo legado de una sola llamada (`ejecutar_investigacion()`, sigue intacto) si se lo sigue necesitando en paralelo al pipeline turístico.
- Paso 5B (flujo legado): integrar la búsqueda web en una investigación completa de POI_MASTER definitivo.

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