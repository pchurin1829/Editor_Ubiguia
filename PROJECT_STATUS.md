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

### M7.3 / M7.3B — Primer POI nuevo real cerrado: Rufina Cambaceres

Investigación real completa vía el pipeline de 3 etapas (`21-Tumba de Rufina Cambaceres`, `TURISMO/ARGENTINA/CABA/CABA/`) -- **cero cambios de código en el Editor, cero programación específica para Rufina**: solo se usó `poi_manager.create_poi()` (ya existente, genérico) para crear la carpeta del POI. Resultado epistemológicamente sólido: la leyenda de la "catalepsia"/"murió dos veces" quedó correctamente tipada `LEYENDA` (certeza MEDIA, nunca `HECHO_DOCUMENTADO`), con una hipótesis alternativa (necrofilia, Dr. Raffo) y 4 discrepancias abiertas registradas; contenido turístico (1 PRINCIPAL 86 palabras, 3 SABER_MAS, 2 juegos) nunca afirma la leyenda como hecho. `poi.codigo` resuelto correctamente a `poi-cementerio-recoleta` (el real, sin intervención) -- validación local: 0 errores, 0 advertencias. Costo real de investigación: ~USD 0.50 (2 llamadas de ETAPA 1 con 6 búsquedas + 1 de ETAPA 2).

**M7.3 — primer intento**: `Validar en UBIGUIA` rechazó el package con `UNKNOWN_CATALOG_CODE` (`'SUBELEMENTO_ESCULTORICO' no existe en tipos_subelemento`, catálogo vacío desde M5.1B). Hallazgo genérico (no específico de Rufina), documentado, sin autocrear catálogo ni forzar el guardado -- ver UBIGUIA `docs/project/PROJECT_STATUS.md`, sección M7.3B, para la decisión de producto y la migración `0035_add_subelemento_escultorico_catalogo.py` que lo resolvió.

**M7.3B — cierre**: una vez UBIGUIA sembró `SUBELEMENTO_ESCULTORICO` (único código agregado, sin taxonomía preventiva), se reutilizó **exactamente** el `poi_package.json` ya generado -- **sin volver a llamar a Anthropic** (costo adicional: USD 0.00). `Validar en UBIGUIA`: 0 errores. `Guardar en UBIGUIA` (primer ingest real): 110 creados, 0 actualizados, 1 reutilizado (`pois: 1` -- el Cementerio de la Recoleta, correctamente resuelto por código, nunca duplicado). Reenvío inmediato del mismo package: **0 creados, 0 actualizados, 111 reutilizados** -- idempotencia confirmada de punta a punta. Verificado por lectura directa en la base (sin modificar nada): 1 POI (reused) + 1 OBRA + 4 ELEMENTOS + 1 SUBELEMENTO + 4 PERSONAS + 2 SIMBOLOS + 3 RELACIONES + 11 FUENTES + 16 EVIDENCIAS + 17 AFIRMACIONES + 4 CONTENIDOS + 2 JUEGOS + 4 DISCREPANCIAS, cero duplicados; la leyenda de la catalepsia sigue `LEYENDA`/`MEDIA` y la hipótesis de necrofilia sigue `HIPOTESIS`/`BAJA` tal cual se generaron. Estados editoriales tras guardar: entidades `BORRADOR`, afirmaciones `PROPUESTO`, contenidos/juegos `BORRADOR`, discrepancias `ABIERTA` -- nada publicado.

### M7.4 — Tercer POI real (Bartolomé Mitre): DETENIDO por resolución de identidad del POI

Investigación real completa (`22-Tumba de Bartolome Mitre`, `TURISMO/ARGENTINA/CABA/CABA/`), cero cambios de código. Primer intento de ETAPA 1 sufrió corrupción de texto transitoria en varios `codigo`/`nombre` (espacios insertados dentro de palabras, ej. `" ob ra -m ause ole o-m itre"` en vez de `"obra-mausoleo-mitre"`) -- el ensamblador (`ReferenciaEtapaInvalidaError`) lo detectó y rechazó correctamente, sin escribir ningún `poi_package.json` corrupto. Un reintento de ETAPA 1 (misma herramienta genérica, sin cambio de código) produjo un resultado limpio. Investigación resultante sólida: 5 ELEMENTOS, 6 PERSONAS, 8 AFIRMACIONES (todas con evidencia), 1 discrepancia bien fundamentada que desmiente el mito turístico de que Dardo Rocha está sepultado en el mausoleo de Mitre; contenido turístico apropiadamente breve (1 PRINCIPAL 87 palabras, 1 SABER_MAS -- el Editor decidió correctamente no forzar más, 2 juegos). Validación local: 0 errores, 0 advertencias. Costo real: ETAPA 1 se pagó dos veces por el reintento (~USD 0.35 c/u) + ETAPA 2 (~USD 0.05); el intento corrupto no llegó a facturarse más que su propia llamada fallida.

**`Validar en UBIGUIA` detectó un problema real de identidad, no un error de contrato**: el Research Agent generó `poi.codigo = "poi-tumba-mitre-recoleta"` -- un código nuevo, propio, que NO coincide con el POI real ya existente `poi-cementerio-recoleta` (creado en M6.2/M6.3B, reutilizado correctamente por Sarmiento y por Rufina en M7.3B). La respuesta de UBIGUIA lo confirmó sin ambigüedad: `created_by_type: {"pois": 1, ...}` -- guardar este package habría creado un SEGUNDO POI representando el mismo Cementerio de la Recoleta. A diferencia de M7.3 (Rufina), donde el Research Agent coincidió por casualidad con el código real, acá no coincidió -- confirmando empíricamente que la resolución de identidad de entidades ya existentes es **estructuralmente no confiable**: ETAPA 1 no tiene ninguna forma de conocer qué códigos ya existen en UBIGUIA antes de proponer los suyos. No es específico de Mitre ni de este POI -- afecta a cualquier investigación futura dentro de un POI/entidad ya cargado. Por regla explícita del incremento, **no se corrigió el código a mano, no se guardó el package, no se modificó código ni prompt** -- la investigación completa de Mitre se conservó (incluye `poi_package.json`) hasta M7.4B, ver esa sección para el cierre real.

### M7.4B — Identidad explícita del POI padre + migración de artefactos legados: cierre real de Mitre

**Análisis de causa raíz** (sin tocar código): comparando Rufina (M7.3B, coincidió con `poi-cementerio-recoleta`) contra Mitre (M7.4, no coincidió), se confirmó con evidencia concreta que la coincidencia de Rufina fue una **inferencia fortuita del modelo**, no un mecanismo del sistema -- ambos recibían el mismo tipo de input (`contexto.nombre`, sin ningún código conocido), y `normalizar_codigo()`/`hacer_codigo_unico()` (`normalizacion.py`) nunca se llaman en el pipeline real (solo en los proveedores simulados de test): `poi.codigo` es exactamente lo que Claude devuelve, sin ningún filtro determinista de por medio.

**Mecanismo implementado** (genérico, sin hardcodear Recoleta ni Mitre):

- `poi_padre_codigo` (opcional, nullable) en `poi.json` -- persiste el `codigo` real ya existente en UBIGUIA del POI contenedor, cuando la carpeta investigada en realidad representa una OBRA/ELEMENTO dentro de un POI ya cargado. Compatible con `poi.json` viejos sin el campo.
- `ContextoEntidad.poi_padre_codigo` (`entidad.py`), poblado por `construir_contexto()` (`adaptador.py`).
- `_prompt_etapa1()` (`proveedor_anthropic_etapas.py`) inyecta, cuando está presente, una instrucción explícita e inequívoca ("el POI YA EXISTE, codigo EXACTO, NUNCA inventes otro") -- mismo mecanismo de contexto dinámico ya usado para `estructura_previa`; el prompt maestro `.md` no se tocó.
- Validación determinista nueva en `validador.py` (`POI_PARENT_IDENTITY_MISMATCH`, `NIVEL_ERROR`): si `poi_padre_codigo` está informado, `poi.codigo` del package ensamblado DEBE coincidir exactamente -- nunca se confía solo en que el LLM siguió la instrucción del prompt, nunca se corrige nada en silencio.
- UI mínima (`ui_main.py`): campo opcional al crear un POI + botón "POI padre" para editar/informar el código en un POI ya existente. Semántica documentada: vacío = POI nuevo, informado = OBRA dentro de POI existente. Deuda de UX (selector/buscador contra UBIGUIA) documentada, deliberadamente no implementada.
- **Utilidad de migración para artefactos LEGADOS** (`poi_package/migracion.py`, `migrar_identidad_poi_package()`): NO forma parte del pipeline (ni `motor.py` ni `ensamblador.py` la invocan), es una operación explícita para reconciliar un `poi_package.json` ya generado ANTES de que existiera `poi_padre_codigo`. Cambia únicamente `poi.codigo`, las referencias `_ref` que apuntan exactamente a él (en los 10 campos del contrato que pueden resolver contra el espacio de nombres de entidades), y -- de forma igualmente genérica -- opcionalmente otros campos editables del propio POI (`campos_poi_canonicos`, ej. `nombre`) cuando divergen del valor real ya persistido en UBIGUIA (necesario para que la ingesta resuelva REUSE puro y no UPDATE de una entidad compartida). Nunca toca códigos de otras entidades, textos, ni agrega/elimina contenido. Trabaja sobre dicts (nunca search/replace textual), nunca muta el package de entrada, y aborta con `MigracionIdentidadError` (sin aplicar nada) ante codigo_anterior incorrecto, codigo_anterior==canónico, colisión de código, campo de POI no corregible, referencias sin migrar remanentes, o resultado que deja de validar estructuralmente.

**Tests nuevos**: `test_poi_padre_identidad.py` (13) + `test_migracion_identidad_poi.py` (16) -- **285/285 passed** en total, sin regresiones.

**Cierre real de Mitre** (sin reinvestigar, sin llamar a Anthropic de nuevo salvo un experimento controlado): se repitió *solo* ETAPA 1A con `poi_padre_codigo` ya seteado para confirmar el mecanismo -- `poi.codigo` resolvió correctamente a `poi-cementerio-recoleta`, pero el contenido estructural de esa corrida (elementos/personas) fue sustancialmente distinto del original (perdía a Calandra, Gianotti y la discrepancia de Dardo Rocha) -- confirmando que ETAPA 1A no es determinista entre corridas independientes, más allá de los `codigo`. Se descartó esa corrida (costo: USD 0.0999, conservado en `metricas.json`, nunca ocultado) y en su lugar se aplicó `migrar_identidad_poi_package()` sobre los artefactos ORIGINALES de M7.4 (`poi.codigo` + `poi.nombre`, único campo del POI que también divergía del valor real: "Tumba de Bartolomé Mitre, Cementerio de la Recoleta" → "Cementerio de la Recoleta"), verificado con doble chequeo de consistencia interna (`ensamblar(conocimiento, experiencia)` reproduce el package migrado y viceversa) antes de escribir nada.

Validación local: 0 errores, 0 advertencias. **Primera validación remota** (antes de corregir `nombre`): `created_by_type["pois"]=0` pero `updated_by_type["pois"]=1` -- no cumplía la condición de REUSE puro (hubiera sobreescrito el nombre real de Recoleta con texto específico de Mitre). Corregido `nombre`, **segunda validación remota**: `created_by_type["pois"]=0`, `updated_by_type={}`, `reused_by_type["pois"]=1` -- condición cumplida. **Primer `guardar` real**: 80 creados (todo el contenido propio de Mitre: 6 personas, 5 elementos, 2 símbolos, 4 relaciones, 10 fuentes, 12 evidencias, 8 afirmaciones, 1 discrepancia, 2 contenidos, 2 juegos), 0 actualizados, 1 reutilizado (Recoleta, correctamente resuelto por código, nunca duplicado). **Segundo `guardar`** (mismo package, sin cambios): 0 creados, 0 actualizados, 81 reutilizados -- idempotencia confirmada de punta a punta. Alcance original 100% preservado (Calandra, Gianotti y Dardo Rocha con su discrepancia siguen presentes, verificado antes de guardar). Guardado exclusivamente vía API (`POST /internal/poi-packages`), sin SQL ni migración de contenido. Cero cambios en el backend de UBIGUIA.

### M7.5 — Selector de POI padre contra UBIGUIA (cierre de la deuda de UX de M7.4B)

M7.4B había dejado deliberadamente sin resolver la deuda de UX: `poi_padre_codigo` se cargaba como texto libre, el editor debía conocer el `codigo` real de antemano. M7.5 la cierra con consulta en vivo, sin backend hardcodeado a Recoleta ni a ningún POI puntual:

- **UBIGUIA** (`ubiguia_backend`): nuevo endpoint de solo lectura `GET /api/v1/internal/pois` (`app/api/v1/routes/pois.py`, `app/api/v1/schemas/poi_listing.py`) -- lista `codigo`/`nombre`/`tipo` de los POIs ya existentes (`entidades` + `pois` + `tipos_poi`), filtro opcional `q` por substring de `nombre`. Mismo mecanismo de protección que `poi_packages.py` (`get_current_admin`), misma deuda ya documentada de rol editorial propio. Consulta separada en `listar_pois_query()` para poder testearla contra la base real sin pasar por la capa HTTP (mismo criterio que `test_poi_package_ingestion.py`). Tests nuevos: `tests/test_pois_listing.py` (4).
- **Editor** (`ubiguia_client.py`): `UbiguiaApiClient.listar_pois(q=None)` (`GET /internal/pois`, mismo patrón de login/reintento de token que `validar_poi_package()`/`guardar_poi_package()`) + `PoiResumen`. Tests nuevos: 5 en `test_ubiguia_client.py` (mockeados, sin red real).
- **UI** (`ui_main.py`): `ask_poi_padre()` reemplaza el campo de texto libre en `new_poi()` y en el botón "POI padre" (`edit_poi_padre_codigo()`) -- radio "POI nuevo" / "Contenido dentro de un POI existente" + desplegable poblado EN VIVO desde UBIGUIA (consulta en un hilo de fondo, mismo patrón que `ui_investigacion.py`, para no congelar la ventana). Semántica sin cambios: vacío = POI nuevo.

**Verificación end-to-end real** (backend real levantado, sin datos inventados): `listar_pois()` devuelve 6 filas reales de la base de test (`poi-cementerio-recoleta` + 5 residuos de fixtures de otras suites, ya documentados como característica conocida de `ubiguia_poi_test` -- no filtrados, el endpoint refleja la tabla tal cual, sin heurísticas de exclusión). Dos escenarios confirmados contra el backend real: (a) `ask_poi_padre(valor_inicial="poi-cementerio-recoleta")` -- el desplegable precarga y preselecciona "Cementerio de la Recoleta" automáticamente; (b) selección manual -- el usuario cambia a "existente", el combo se puebla en vivo, elige "Cementerio de la Recoleta", confirma -- ambos devuelven `poi-cementerio-recoleta` correctamente. Persistencia confirmada de punta a punta: `edit_poi_padre_codigo()` real sobre un POI de prueba temporal escribe `poi_padre_codigo` correcto en `poi.json` sin tocar ningún otro campo.

**Regresión**: Editor **291/291**, UBIGUIA (`test_pois_listing.py`) **4/4**, ambos sin regresiones.

**Incidente durante la verificación (documentado, no oculto)**: un script de prueba end-to-end sobreescribió transitoriamente `config.local.json` (gitignored, no versionado) con un `turismo_root` temporal al llamar `refresh_pois()`/`save_config()` fuera de contexto de test aislado -- detectado y corregido de inmediato (restaurado a la ruta real). No afectó ningún dato de POIs (el POI de prueba vivía en un directorio temporal, nunca dentro de `TURISMO/`). Lección: las pruebas de humo de `ui_main.py` que tocan `self.cfg`/`save_config()` deben aislar la configuración real en el futuro (no se automatizaron como parte de la suite por este motivo -- quedaron como scripts manuales de verificación, no como tests permanentes).

Deuda de UX restante: el filtro `q` no se usa todavía desde la UI (el combo carga la lista completa) -- aceptable mientras el catálogo de POIs sea chico; si crece, agregar un campo de búsqueda que use `q` es la extensión natural, no un rediseño.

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

Total de pruebas automatizadas (al cierre de M7.2B):

256 pruebas — todas aprobadas (156 previas a M7.2A + 45 de M7.2A + 26 de M7.2A2 + 29 de M7.2B).

---

### M7.5 — Selector de POI padre contra UBIGUIA

Ver sección correspondiente más arriba (antes de "Estado actual"):
`GET /internal/pois`, `UbiguiaApiClient.listar_pois()`, `ask_poi_padre()`
en `ui_main.py`. 291/291 tests.

### OCT-3C — Publicación de POIs desde el Editor

**Este incremento no quedó documentado en este archivo cuando se hizo**
(commit `7cdcefc`) -- se registra ahora, al cerrar el circuito de
producción POI v1.0.

Implementado: `UbiguiaApiClient.publicar_poi(codigo)`
(`POST /api/v1/internal/pois/{codigo}/publicar`, maneja el caso
"archivado" con HTTP 409) + botón **"Publicar en UBIGUIA"** en la
ventana de revisión (`ui_investigacion.py`), separado de "Validar"/
"Guardar", habilitado solo tras un guardado exitoso con `poi_codigo`
confirmado por UBIGUIA y que se invalida si el package cambia o se
cambia de investigación. 357 líneas de tests nuevos
(`test_oct3c_publicacion.py`).

Con esto, el circuito editorial completo (`Investigar → Validar →
Guardar → Publicar`) queda operativo de punta a punta desde el Editor,
sin intervención manual en la base ni en el backend de UBIGUIA.

### Integración de audios MP3 en POI_PACKAGE

**Tampoco quedó documentado cuando se hizo** (commit `2505ab6`).

`imagenes[]` seguía hardcodeado a `[]` en el ensamblador, pero
`audios[]` pasó a poblarse desde `_research/audios.json`
(`motor_investigacion/poi_package/audios.py`, nuevo):
`cargar_audios()` lee el manifiesto (o lo busca por convención de
nombre de archivo dentro de la carpeta del idioma), lo normaliza al
contrato real, y `ensamblador.ensamblar_poi_package()` lo incluye sin
que ninguna etapa de IA lo produzca. `tools/copiar_audios_ubiguia.py`
(nuevo, dev-only): copia los MP3 locales al `uploads/poi-audios/` real
de una instancia de UBIGUIA y reescribe `archivo` a la URL servible.
234 líneas de tests nuevos (`test_poi_package_audios.py`).

Seguía sin UI de autoría del manifiesto (edición manual de JSON) ni
verificación de duración contra el binario real -- ver Bloque D del
cierre de producción (no se resolvió ahí tampoco; queda documentado
como pendiente en `Docs/PLAN_CIERRE_PRODUCCION_POI_V1.md`).

---

## Cierre del circuito de producción POI v1.0 (Bloques A-F, sesión nocturna autónoma)

Ejecutado siguiendo `Docs/PLAN_CIERRE_PRODUCCION_POI_V1.md` (análisis
previo) y `Docs/CHECKPOINT_CIERRE_PRODUCCION_POI_V1.md` (detalle
completo por bloque, incluyendo archivos modificados, pruebas y
hallazgos reales). Resumen:

- **Bloque A** -- `poi.geodata`/`poi.destino_ref`: fusión local y
  determinista en ETAPA 3 (nunca el LLM, mismo criterio que audios),
  reutilizando `lat`/`lng` de `poi.json` (existían, sin uso) y el
  patrón de selector en vivo de M7.5 para el destino (`GET
  /recorridos/admin/ciudades`, ya existente en UBIGUIA). Botón
  "Ubicación" en `ui_main.py`.
- **Bloque B** -- `imagenes[]` real: nuevo módulo `imagenes.py` (mismo
  patrón que `audios.py`, solo `REMOTE_URL`), validación nueva de
  `asset.url` no vacío, botón "Imágenes POI v1.0" (agregar/
  previsualizar con Pillow/editar metadata/eliminar asociación).
- **Bloque C** (prioritario) -- `tools/exportar_entrega.py`: genera un
  paquete de entrega portable (poi_packages/ + audios/ + imagenes/ +
  MANIFEST.json con SHA-256 + README/ATRIBUCIONES) equivalente al
  armado a mano para Octavio en el repo UBIGUIA. Smoke test real
  contra los 3 paquetes reales de Octavio (Bosque/Observatorio/Museo),
  sin error.
- **Bloque D** -- edición manual, sin volver a investigar con
  Anthropic: `ediciones_manuales.py` (`aplicar_edicion_contenido()`
  para título/texto de CONTENIDO, con aviso local no-contractual si
  afecta un audio ya grabado; `aplicar_edicion_entidad()` para
  nombre/observable/alternativo/resumen de obras-elementos-personas).
  Dos pestañas nuevas en la ventana de revisión: "Editar contenido",
  "Editar entidades".
  *Corrección (pruebas visuales, 2026-11-30):* el guardado usa
  validación incremental -- solo rechaza errores **nuevos** que
  introduzca la edición; los errores preexistentes ajenos (audio sin
  URL servible, imagen sin REMOTE_URL) ya no bloquean el guardado
  local y se muestran como pendientes. Exportación/importación/
  publicación mantienen la validación estricta completa.
- **Bloque E** -- verificación real de los 4 bloques juntos contra un
  backend aislado real (`127.0.0.1:8001`, base
  `ubiguia_editor_integracion_test`, nueva e independiente de la de
  Octavio), con 2 POI de prueba (sencillo y complejo): circuito
  completo `edición → contenido → audios/imágenes → validación local y
  remota → export ZIP → importar → reenvío idéntico (idempotencia real
  confirmada) → publicar → verificar por API pública real`, 0 errores.
  Hallazgo real: una variable de entorno de Windows persistente a
  nivel de usuario (de una prueba manual de OCT-3C) tiene prioridad
  sobre `.env.local` -- documentado, no modificada.
- **Bloque F** -- una captura real de la ventana principal (no se
  automatizó más: es una app de escritorio, no hay navegador que
  automatizar, y simular clics a ciegas arriesgaba disparar
  `Investigar POI` real con el proveedor real activo). Proyecto de
  prueba preparado dentro de `TURISMO/_PRUEBAS/` + guía paso a paso
  (`Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md`).

**Pendiente real, no resuelto en esta sesión** (documentado en el
plan/checkpoint, no se inventó que estuviera resuelto):

- UI de autoría del manifiesto de audios (`_research/audios.json`
  sigue siendo edición manual de JSON) y verificación de duración
  contra el binario real.
- Edición manual de `subelementos`/`simbolos`/`relaciones` (D2 se
  acotó a obras/elementos/personas, las priorizadas para Recoleta).
- Generación de audio por TTS (sigue fuera del MVP, ver `TODO.md`).
- `USAR_PROVEEDOR_REAL = True` en `proveedor_activo.py` sigue sin
  commitear (cambio ajeno a esta tarea, detectado al inicio,
  deliberadamente no tocado ni revertido).

Total de pruebas automatizadas al cierre de este bloque: **430
pruebas** (326 ya existentes al empezar esta sesión -- 256 al cierre
de M7.2B + las de M7.5/OCT-3C/audios, no recontadas por separado en
su momento -- + 104 nuevas de los Bloques A-D de este cierre: 29
Bloque A + 20 Bloque B + 14 Bloque C + 41 Bloque D, 26 de ellas en
`test_ediciones_manuales.py` y 15 en `test_ui_investigacion.py`; ver
el detalle por bloque en `Docs/CHECKPOINT_CIERRE_PRODUCCION_POI_V1.md`).
10 fallos preexistentes en la corrida completa, **100% atribuibles**
al cambio ajeno `USAR_PROVEEDOR_REAL=True` (verificado forzando el
valor a `False` en memoria sin tocar el archivo: los mismos tests
pasan) -- cero regresiones introducidas por este cierre.

## Cierre funcional y visual POI v1.0 (sesión nocturna 2026-11-30)

Detalle completo: `Docs/INFORME_CIERRE_VISUAL_EDITOR_POI_V1.md`.

- **Protección de APIs pagas en pruebas** (`proteccion_api_real.py`):
  la suite ordinaria usa siempre proveedores simulados, cualquiera sea
  `USAR_PROVEEDOR_REAL` (regla en `CLAUDE.md`).
- **Entrega POI v1.0 desde la interfaz** (botón "Entrega POI v1.0…"):
  exportador existente en modo estricto; bloquea con motivos explícitos
  si el POI no es importable. "ZIP de respaldo (legado)" queda separado.
- **Audios POI v1.0** (Tarea 4 del plan, cerrada): pantalla de gestión
  de `_research/audios.json` con duración real por `ffprobe`.
- **Sincronización local → POI_PACKAGE** (`multimedia.py`): imágenes,
  audios y ubicación/destino se reflejan sin re-ejecutar la ETAPA 3.
- **Ventanas**: centrado y ajuste al área visible, una ventana por POI,
  cambios sin guardar, menú en dos filas adaptable, estado POI v1.0.
- **Edición**: contenidos por idioma (ES/EN/PT, sin traducción
  automática); entidades ampliadas con creación y eliminación controladas.
- **Integración real** (entorno aislado 55432/8001) de una entrega del
  Paseo del Bosque generada desde la interfaz: validación, importación
  (191 registros), idempotencia, publicación, API pública y audios
  servidos con SHA-256 idéntico.
- Regresión final: **515 pruebas, 0 fallos**.

## Segundo ciclo de correcciones visuales (2026-12-01)

Detalle: `Docs/INFORME_SEGUNDO_CICLO_VISUAL_20261201.md`.

- **Escritura cruzada entre idiomas** (confirmada en el JSON: inglés
  guardado en `titulo.pt`/`texto.pt`): el guardado usaba el idioma ya
  seleccionado en el radiobutton en vez del cargado. Corregido; Cancelar
  al cambiar de contenido/entidad ya no descarta lo escrito.
- **Ventana Ubicación** sin botones visibles con UBIGUIA detenido:
  corregida (botones fijos, mensaje comprensible, destino conservado).
- Pruebas relacionadas: 137 + nuevas específicas, 0 fallos; sin
  llamadas reales a proveedores.

## Cierre de integración Editor → UBIGUIA (2026-12-01)

Detalle: `Docs/INFORME_CIERRE_INTEGRACION_EDITOR_UBIGUIA_20261201.md`.
**Dictamen: APROBADO CON LIMITACIONES.** El ZIP real generado por el
usuario (Paseo del Bosque, 3 audios) se validó, importó (1 creado, 1
actualizado, 190 reutilizados), reimportó sin cambios (0/0/192), publicó
y se sirvió por la API pública del entorno aislado con los 3 MP3
íntegros. Limitaciones de UBIGUIA: la API pública no proyecta imágenes
ni el título del contenido PRINCIPAL del POI; Flutter no verificado.

---

# Etapa Actual

FASE 2 — Editor de POIs

FASE 3 — Motor de Investigación

---

# Próxima Tarea

## Editor

- **Etapa POI v1.0 cerrada formalmente el 2026-12-01: APROBADO CON
  LIMITACIONES** (`Docs/ACTA_CIERRE_ETAPA_POI_V1_20261201.md`).
- Pendientes priorizados (P0 imágenes, P1 consolidación, P2 mejoras
  menores) y próxima etapa propuesta — Cementerio de Recoleta, POI
  complejos y experiencias interactivas (no iniciada):
  `Docs/PENDIENTES_POST_CIERRE_POI_V1.md`.
- Próxima tarea recomendada: P0 — circuito de imágenes.
- Validar manualmente el modal de Categoría.
- `USAR_PROVEEDOR_REAL=True` sigue sin commitear (configuración
  operativa del usuario; las pruebas ya no dependen de su valor).

## Motor de Investigación

- **Resolución de identidad de entidades ya existentes -- CERRADO en M7.4B/M7.5**: `poi_padre_codigo` (opcional) + instrucción explícita en el prompt + validación determinista `POI_PARENT_IDENTITY_MISMATCH` (M7.4B) + selector con consulta en vivo a UBIGUIA (`GET /internal/pois`, M7.5) -- el editor ya no necesita conocer el `codigo` de antemano, lo elige de una lista real. Mitre cerrado con este mecanismo (ver M7.4B). Sigue pendiente, deliberadamente fuera de alcance: pasarle a ETAPA 1 un catálogo de entidades conocidas del contexto geográfico ANTES de investigar (para que el propio Research Agent proponga la reutilización sin intervención humana) -- hoy sigue siendo el editor quien decide manualmente, antes de investigar, si la entidad es nueva o pertenece a un POI existente.
- Administración/sincronización de catálogos entre Editor y UBIGUIA (mencionada como fuera de alcance en M7.2A2/M7.2B/M7.3/M7.3B sección 11) -- sigue sin resolverse como mecanismo genérico; cada catálogo nuevo requiere una migración manual puntual en UBIGUIA (como `0035_add_subelemento_escultorico_catalogo.py`), decisión de producto caso a caso, no automatizable desde el Editor.
- Rol editorial dedicado en UBIGUIA (hoy el Editor se autentica como admin -- deuda documentada desde M7.1C, sigue sin resolverse).
- Repetir la validación real controlada de Casa Curutchet con el flujo legado de una sola llamada (`ejecutar_investigacion()`, sigue intacto) si se lo sigue necesitando en paralelo al pipeline turístico.
- Paso 5B (flujo legado): integrar la búsqueda web en una investigación completa de POI_MASTER definitivo.

---

# Pendiente para etapas futuras

Editor

- Historial
- Versionado
- Revisión automática
- Sincronización con la App
- ~~Administración multimedia~~ -- gestión de imágenes POI v1.0
  (REMOTE_URL + metadata) cerrada en el Bloque B del cierre de
  producción; la gestión de audio/video legados ya existía antes.
- ~~Exportación~~ -- cerrada en el Bloque C (`tools/
  exportar_entrega.py`), equivalente a la entrega real de Octavio.
- ~~Validación automática~~ -- la validación local (`validador.py`) y
  remota (`Validar en UBIGUIA`) ya estaban operativas desde M7.2A/
  M7.2B; lo que faltaba (bloquear export en errores reales,
  distinguir "incorporado" de "publicable") se cerró en el Bloque C.

Motor de Investigación

- Descubrimiento automático de entidades
- Traducción automática
- Generación de audio (TTS; la integración de audio PREGRABADO al
  package ya está resuelta, ver sección de audios más arriba)
- Integración completa con el flujo editorial
- ~~Exportación ZIP~~ -- cerrada en el Bloque C del cierre de
  producción POI v1.0 (`tools/exportar_entrega.py`); `zip_export.py`
  (flujo legado, incompatible) sigue existiendo sin cambios.

---

# Última actualización

Cierre formal de la etapa POI v1.0 (2026-12-01): APROBADO CON
LIMITACIONES. Editor aceptado por el usuario; integración con el backend
UBIGUIA aprobada en entorno aislado; aceptación en Flutter pendiente.
Ver `Docs/ACTA_CIERRE_ETAPA_POI_V1_20261201.md`.

Anterior — cierre funcional y visual POI v1.0 (2026-11-30): entrega importable
desde la interfaz, audios POI v1.0, sincronización local → package,
ventanas y edición por idioma, integración real aislada del Paseo del
Bosque. Ver `Docs/INFORME_CIERRE_VISUAL_EDITOR_POI_V1.md`.

Anterior — cierre del circuito de producción POI v1.0 (Bloques A-F): geodata/
destino, gestión de imágenes REMOTE_URL, exportador de entrega
equivalente a la entrega real de Octavio, edición manual de
contenidos/entidades sin volver a investigar, y verificación real de
los cuatro bloques juntos contra un backend aislado (import + publicar
+ API pública real, 0 errores, idempotencia confirmada). Detalle
completo en `Docs/CHECKPOINT_CIERRE_PRODUCCION_POI_V1.md` e
`Docs/INFORME_EJECUCION_NOCTURNA_EDITOR_POI_V1.md`.

El Editor UBIGUIA se encuentra estable.

El Motor de Investigación se encuentra implementado y listo para comenzar la etapa de validación editorial mediante el Prompt Maestro de Investigación.