# Acta de cierre de etapa — POI v1.0 (2026-12-01)

**Dictamen definitivo: APROBADO CON LIMITACIONES**, aceptado por el usuario.

Cierra la etapa de desarrollo, edición, generación, exportación e
integración de paquetes POI v1.0 del Editor UBIGUIA. El detalle técnico
está en los informes de referencia; esta acta solo consolida.

| Informe | Contenido |
|---|---|
| `Docs/INFORME_CIERRE_VISUAL_EDITOR_POI_V1.md` | Cierre funcional y visual (VIS-01..16, entrega, audios, ventanas, edición) |
| `Docs/INFORME_SEGUNDO_CICLO_VISUAL_20261201.md` | Escritura cruzada entre idiomas y ventana Ubicación (causas, correcciones) |
| `Docs/INFORME_CIERRE_INTEGRACION_EDITOR_UBIGUIA_20261201.md` | Integración real del ZIP original contra el entorno aislado |

## 1. Alcance funcional aprobado

- Edición de contenidos por idioma (ES/EN/PT) sin traducción automática
  ni escritura cruzada; cambio de idioma/contenido con Sí/No/Cancelar.
- Edición de entidades; creación y eliminación controladas (sin cascada).
- Ubicación y destino, también sin conexión a UBIGUIA.
- Imágenes POI v1.0 (incorporación, metadatos, asociación).
- Audios POI v1.0 (MP3 local, duración real, tipos GENERAL/COMPLEMENTARIO,
  orden, ruta estándar de UBIGUIA, revisión).
- Validación POI v1.0 y entrega importable desde la interfaz (modo
  estricto, MANIFEST con SHA-256, informe e instrucciones de importación).
- Protección contra consumo accidental de APIs pagas en las pruebas.

## 2. Pruebas manuales realizadas por el usuario (aprobadas)

Edición y persistencia por idioma; cambio de idioma con Cancelar, No y
Sí; ausencia de escritura cruzada; persistencia de ubicación sin
backend; creación de una obra; eliminación de una obra sin referencias;
bloqueo de eliminación de entidades referenciadas; reproducción de audio
local; incorporación de audio complementario; medición automática de
duración; control de orden duplicado; asignación de ruta estándar de
UBIGUIA; persistencia de audios; generación de la entrega POI v1.0.

## 3. Resultados de integración (entorno aislado 55432/8001)

- **ZIP original sin modificaciones:** `export\entregas_poi_v1\20261201-193700\poi-paseo-del-bosque-la-plata.zip`,
  SHA-256 `0e5c3305aabe8e217dc404ceba4a9b8458c0032235d26fcbf7b6a83e527bbc0a`.
- **Validación** remota OK, sin escrituras persistentes (verificado).
- **Importación:** 1 creado, 1 actualizado, 190 reutilizados.
- **Idempotencia:** segunda importación 0/0/**192 reutilizados**, sin
  duplicados, identificadores y base sin cambios.
- **Persistencia por idioma:** los 8 contenidos idénticos al paquete;
  `English test` persistido; español conservado; sin portugués.
- **Tres audios servidos íntegramente** (HTTP 200, `audio/mpeg`, tamaño y
  SHA-256 iguales al MANIFEST), orden GENERAL → COMPLEMENTARIO correcto.
- Publicación acotada (solo el audio nuevo); API pública HTTP 200.

## 4. Distinción de aceptaciones

| Ámbito | Estado |
|---|---|
| Editor UBIGUIA (funcional y visual) | **Aceptado** por el usuario |
| Integración con el backend UBIGUIA (entorno aislado) | **Aprobada con limitaciones** |
| Experiencia real en Flutter | **Pendiente** (no verificada) |

## 5. Limitaciones conocidas

- La API pública no proyecta imágenes ni atribuciones (la imagen sí se persiste).
- La API pública no proyecta el título del contenido PRINCIPAL del POI.
- Imágenes solo publicables con URL remota: falta hosting definitivo.
- VIS-08 sin definición; VIS-12 incompleto.

Pendientes priorizados: `Docs/PENDIENTES_POST_CIERRE_POI_V1.md`.

## 6. Evidencias y respaldos preservados

- Evidencias versionadas: `Docs/evidencias/cierre_visual_poi_v1/`,
  `Docs/evidencias/segundo_ciclo_20261201/`,
  `Docs/evidencias/integracion_final_20261201/`.
- Fuera de Git (`C:\UBIGUIA_aislado\`): proyecto aislado de pruebas y
  copias 01–04; evidencia de la escritura cruzada
  (`_evidencia_escritura_cruzada_20261201`); respaldo de las pruebas del
  usuario (`_respaldo_evidencia_usuario_20261130`); respaldo de la base
  aislada previo a la integración
  (`integracion_final_20261201\respaldo_ubiguia_editor_integracion_test_antes.dump`);
  configuración de pruebas (`config.local.json.pruebas_aisladas_20261201`).
- ZIP y entregas: `export\entregas_poi_v1\` (ignorado por Git).

## 7. Entorno al cierre

- Configuración habitual restaurada (`config.local.json` idéntico al
  respaldo original del 29/11: TURISMO real del repositorio).
- Editor cerrado; servicios aislados detenidos; PostgreSQL 5432,
  backend 8000 y VPS no fueron tocados.
- `USAR_PROVEEDOR_REAL=True` preservado sin commitear.

## 8. Estado de Git

Rama `main` sincronizada con `origin/main`. Commits de la etapa (desde
`f4734e4`): `666a116` … `07b4a3a`, más el commit documental de esta
acta. Quedan sin versionar, deliberadamente, los cambios ajenos:
`src/motor_investigacion/proveedor_activo.py` y dos carpetas de `TURISMO/`.
