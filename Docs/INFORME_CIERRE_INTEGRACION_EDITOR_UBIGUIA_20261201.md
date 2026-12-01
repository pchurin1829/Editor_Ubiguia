# Informe de cierre de integración Editor UBIGUIA → UBIGUIA (2026-12-01)

## 1. Objetivo y alcance

Prueba final de integración Editor UBIGUIA → entrega POI v1.0 → backend
UBIGUIA → PostgreSQL → API pública, usando exactamente el ZIP generado por
el usuario en las pruebas manuales del 01/12/2026. Verifica backend y
archivos servidos; **no** verifica la experiencia real en Flutter.

## 2. ZIP utilizado

- Ruta: `C:\Proyectos\Editor_Ubiguia\export\entregas_poi_v1\20261201-193700\poi-paseo-del-bosque-la-plata.zip`
- Tamaño: 3.369.852 bytes (generado 01/12/2026 19:37:00)
- **SHA-256: `0e5c3305aabe8e217dc404ceba4a9b8458c0032235d26fcbf7b6a83e527bbc0a`**
- No se regeneró ni se modificó: se extrajo a una carpeta de trabajo
  (`C:\UBIGUIA_aislado\integracion_final_20261201\zip_extraido`).
- POI de origen: `04-Paseo del Bosque (copia limpia idiomas)`.

## 3. Entorno y aislamiento

| Componente | Usado | Verificación |
|---|---|---|
| PostgreSQL | `127.0.0.1:55432`, base `ubiguia_editor_integracion_test`, `data_directory = C:/UBIGUIA_aislado/recorrido02/pgdata` | Consulta SQL `current_database()/inet_server_port()/data_directory` |
| Backend | `127.0.0.1:8001` (`iniciar_backend_aislado.ps1`, `DEBUG=true`) | Proceso uvicorn `--host 127.0.0.1 --port 8001`; el cliente del Editor afirma `_base_url == http://127.0.0.1:8001` antes de cualquier escritura |
| Uploads | `C:\UBIGUIA_aislado\recorrido02\uploads\poi-audios` | Configurado en el script de inicio |
| Producción | PostgreSQL 5432 (PID 5076) sin cambios; backend 8000 sin escuchar en toda la tarea; sin conexión al VPS | `Get-NetTCPConnection` al inicio y al cierre |

## 4. Respaldo

`pg_dump -Fc` de la base aislada antes de cualquier escritura:
`C:\UBIGUIA_aislado\integracion_final_20261201\respaldo_ubiguia_editor_integracion_test_antes.dump`
(185.947 bytes, SHA-256 `7069f2f3bb442e50d41e246ccd7460abae8509e3454366ebd9950e108b6c48dd`,
48 tablas listables con `pg_restore --list`). No se versiona en Git.

## 5. Pruebas manuales previamente aprobadas por el usuario

Edición y persistencia por idioma; cambio de idioma con Cancelar/No/Sí;
ausencia de escritura cruzada; persistencia de ubicación sin backend;
creación de obra; eliminación de obra sin referencias; bloqueo de
eliminación de entidades referenciadas; reproducción de audio local;
incorporación de audio complementario; medición automática de duración;
control de orden duplicado; ruta estándar de UBIGUIA; persistencia de
audios; generación de la entrega POI v1.0. No se repitieron.

## 6. Validación e importación

**Inspección local del ZIP (sin modificarlo):** `testzip` OK; MANIFEST sin
hashes/tamaños incorrectos, sin huérfanos ni faltantes; estado
`LISTA_PARA_IMPORTAR`; JSON UTF-8 válido; **20 campos**; validación local
0 errores, 0 advertencias. Inventario (coincide con el informado): 9
obras, 11 elementos, 14 personas, 1 símbolo, 12 relaciones, 22 fuentes,
27 evidencias, 23 afirmaciones, 2 discrepancias, 8 contenidos, 1
imagen, 2 juegos, 3 audios. Los 3 MP3 presentes, cada uno con nombre
igual a su ruta de publicación; imagen y `ATRIBUCIONES.md` presentes.

**Validación remota** (`POST /api/v1/internal/poi-packages/validate`):
`success: true`, sin errores; el backend informa dry-run con rollback.
Verificación independiente: la foto completa de la base antes y después
de validar es **idéntica** (incluidos `updated_at`) → sin escrituras.

**Instalación de MP3** (`INSTRUCCIONES_IMPORTACION.md`, paso 2): los dos
audios GENERAL ya existían con SHA-256 idéntico (no se tocaron); el
complementario `audio-principal-bosque-es-01.mp3` se copió (no existía).
Ningún archivo distinto fue sobrescrito.

**Importación** (`POST /api/v1/internal/poi-packages`): `success: true`,
0 errores, 0 advertencias.

## 7. Registros creados, actualizados y reutilizados

Estado previo: el POI ya existía (id 460, `PUBLICADO`) por la
integración del 30/11; 48/48 entidades presentes; 2 audios; sin
registros residuales colgados del árbol del POI.

| Importación | Creados | Actualizados | Reutilizados |
|---|---|---|---|
| Primera | 1 (`audios`: el complementario) | 1 (`contenidos`: `cont-principal-bosque`, título/texto en inglés) | 190 |
| Segunda (mismo paquete) | 0 | 0 | 192 |

Reutilizados de la primera, por tipo: pois 1, obras 9, elementos 11,
personas 14, símbolos 1, relaciones 12, fuentes 22, evidencias 27,
afirmaciones 23, afirmacion_evidencias 31, discrepancias 2,
discrepancia_afirmaciones 3, contenidos 7, contenido_afirmaciones 22,
audios 2, imágenes 1, juegos 2. Coincide con la predicción del dry-run.

## 8. Idempotencia

Segunda importación: 0 creados / 0 actualizados / 192 reutilizados.
Foto completa de la base idéntica antes y después (incluidos todos los
`updated_at`), 62 identificadores comparados sin cambios, sin duplicados
de audio (`contenido, idioma, tipo, orden`), asociaciones estables.

## 9. Persistencia por idioma (comparación campo a campo con el ZIP)

- POI `poi-paseo-del-bosque-la-plata`: lat −34.909722, lng −57.933611,
  destino `destino.argentina.buenos-aires.la-plata`.
- 48 entidades (POI 1, obras 9, elementos 11, personas 14, relaciones 12,
  símbolo 1); 61 identificadores previos conservados; único registro
  nuevo: `audio-principal-bosque-es-01`.
- Los 8 contenidos (3 PRINCIPAL, 5 SABER_MAS) tienen `titulo` y `texto`
  **idénticos** al paquete en cada idioma.
- `cont-principal-bosque`: `titulo = {"en": "English test"}`, textos ES y EN.
- **Ningún contenido tiene clave `pt`** (sin contaminación del portugués).
- Español conservado en los 8 contenidos.
- Imagen `img-recorrido-la-plata-bosque`: URL Wikimedia, autor, derechos,
  descripción, alt y entidad iguales al paquete; `fuente_id` nulo.
- Juegos: `juego-identificar-sabios`, `juego-encontrar-nichos-vacios`.
- Sin registros residuales de pruebas anteriores en el árbol del POI.

## 10. Los tres audios

| Código | Contenido | Tipo | Orden | Duración (decl./real) | Servido |
|---|---|---|---|---|---|
| `audio-bosque-principal-es` | `cont-principal-bosque` | GENERAL | 0 | 112 / 111,67 s | 200, `audio/mpeg`, 1.341.066 B, SHA-256 = MANIFEST |
| `audio-principal-bosque-es-01` | `cont-principal-bosque` | COMPLEMENTARIO | 1 | 60 / 60,00 s | 200, `audio/mpeg`, 480.462 B, SHA-256 = MANIFEST |
| `audio-bosque-saber-mas-es` | `cont-saber-mas-estancia-iraola` | GENERAL | 0 | 173 / 173,23 s | 200, `audio/mpeg`, 2.079.913 B, SHA-256 = MANIFEST |

El complementario: idioma `es`, ruta `/uploads/poi-audios/audio-principal-bosque-es-01.mp3`,
nombre exportado igual a la ruta de publicación.

## 11. Publicación y API pública

**Antes de publicar** se calculó por SQL (mismo alcance que
`poi_publication_service`) qué pasaría a `PUBLICADO`: **una sola fila**,
el audio complementario (en `BORRADOR`). Nada ajeno a esta prueba.

**Publicación** (base aislada): `ya_estaba_publicado: true`; 0 entidades,
0 contenidos, 0 juegos; la cascada de audio publicó el complementario
(audios publicados en la base: 4 → 5). Después, nada pendiente en el árbol.

**API pública** `GET /api/v1/pois/poi-paseo-del-bosque-la-plata`: HTTP 200;
identidad, geodata y 9 obras correctas; `resumen_visitante` con ES y EN
iguales al paquete; sin `pt`; audios del PRINCIPAL en orden GENERAL (0)
→ COMPLEMENTARIO (1); SABER_MAS con su GENERAL; los 3 MP3 servidos
íntegros (tabla de la sección 10).

## 12. Limitaciones, defectos y pendientes

Sin defectos que comprometan importación, integridad, persistencia,
idempotencia o audios. Limitaciones (no invalidan la entrega):

1. **Imágenes en la API pública:** la proyección pública del POI no
   expone imágenes (claves: `id, tipo, nombre, contenido, obras,
   experiencias, geodata, ubicacion`). La imagen está persistida.
   Limitación previamente identificada; no se modificó el backend.
2. **Título del contenido PRINCIPAL del POI en la API pública:** la
   proyección expone `resumen_visitante` (texto) pero no el título;
   `English test` está persistido en la base pero no aparece en la
   respuesta pública. Nueva observación; corresponde a UBIGUIA decidir.
3. `ResultadoPublicacion` no informa la cantidad de audios publicados
   por la cascada (se verificó por SQL).
4. Reproducción en Flutter: no verificada (fuera de alcance).

Pendientes anteriores: VIS-08 sin definición; funcionalidades
pendientes de VIS-12; hosting definitivo de imágenes; proyección de
imágenes en la API pública; integración y aceptación real en Flutter.

## 13. Evidencias reproducibles (sin secretos)

`Docs/evidencias/integracion_final_20261201/`: inspección local
(`etapa_b_inspeccion_local.json`), resultados por etapa (`etapa_*.json`),
fotos de la base antes/después de cada paso (`foto_*.json`), árbol de
publicación (`etapa_F_*.txt`, `arbol_publicacion.sql`), respuesta de la
API (`api_publica_poi.json`) y los scripts usados. Las credenciales se
leen de archivos locales y no figuran en ninguna evidencia (verificado).
No se versionan MP3, ZIP ni el dump.

## 14. Dictamen

**APROBADO CON LIMITACIONES.** El ZIP original es importable, persiste
correctamente en todos los idiomas sin contaminación, no genera
duplicados, es idempotente y los tres audios se sirven íntegros con el
orden y tipo correctos. Las limitaciones (imágenes y título PRINCIPAL no
proyectados por la API pública; Flutter no verificado) son del alcance
de UBIGUIA/Flutter y no invalidan la entrega.

Producción no fue afectada. No hubo llamadas a APIs externas de IA,
traducción, investigación ni TTS.
