# Informe de ejecución nocturna — Cierre del circuito de producción POI v1.0

**Repositorio:** `C:\Proyectos\Editor_Ubiguia`
**Rama:** `main`
**Fecha:** 2026-11-28/29 (sesión nocturna autónoma)
**Documento rector:** `Docs/PLAN_CIERRE_PRODUCCION_POI_V1.md`
**Checkpoint detallado (por bloque):** `Docs/CHECKPOINT_CIERRE_PRODUCCION_POI_V1.md`

Este informe resume la ejecución. El detalle técnico completo (archivos
exactos, pruebas una por una, hallazgos) está en el checkpoint; este
documento no lo repite íntegro.

---

## 1. Bloques completados

| Bloque | Estado | Resumen |
|---|---|---|
| A — geodata/destino_ref | **Completo** | `poi.geodata`/`poi.destino_ref` fusionados localmente en ETAPA 3 (nunca el LLM). Botón "Ubicación". |
| B — gestión de imágenes | **Completo** | `imagenes[]` real (antes `[]` fijo). Módulo `imagenes.py`. Botón "Imágenes POI v1.0" (agregar/previsualizar/editar metadata/eliminar asociación). |
| C — exportador de entrega | **Completo** (prioritario) | `tools/exportar_entrega.py`: carpeta/ZIP equivalente a la entrega real de Octavio. Smoke test contra los 3 paquetes reales (Bosque/Observatorio/Museo). |
| D — edición manual | **Completo** (D1 + D2) | D1: título/texto de CONTENIDO. D2: nombre/observable/alternativo/resumen de obras-elementos-personas. Dos pestañas nuevas en la ventana de revisión. |
| E — integración real | **Completo** | Circuito completo (A+B+C+D) verificado contra un backend aislado real, 2 POI de prueba, 0 errores, idempotencia confirmada, publicación y API pública real. |
| F — pruebas visuales | **Completo dentro de lo viable** | 1 captura real de la ventana principal; guía manual paso a paso; proyecto de prueba preparado en `TURISMO/_PRUEBAS/`. |
| G — cierre | **Este informe** | `PROJECT_STATUS.md` actualizado, checkpoint final, commit y push. |

## 2. Bloques parciales o pendientes

- **Tarea 4 del plan (UI de autoría de `audios.json`)**: no se implementó
  por priorización explícita de tiempo/tokens (sección 5 del documento de
  ejecución nocturna la ubicaba después de 1-3 y 5). Sigue siendo edición
  manual de JSON.
- **D2 acotado**: `subelementos`/`simbolos`/`relaciones` no tienen edición
  manual todavía (solo `obras`/`elementos`/`personas`, las priorizadas
  para Recoleta).
- **`USAR_PROVEEDOR_REAL=True`** en `src/motor_investigacion/
  proveedor_activo.py`: cambio ajeno, sin commitear, detectado al inicio
  de esta sesión. No se tocó, no se commiteó, y es la causa 100%
  confirmada de los 10 fallos preexistentes en la regresión completa.

## 3. Funcionalidades nuevas disponibles

- Botón **"Ubicación"** (coordenadas + destino, con selector en vivo
  contra UBIGUIA).
- Botón **"Imágenes POI v1.0"** (gestión completa de `imagenes[]`
  REMOTE_URL con metadata/atribución).
- `tools/exportar_entrega.py` (CLI): exporta un POI investigado a un
  paquete de entrega portable + ZIP.
- Pestaña **"Editar contenido"** (ventana de revisión): título/texto de
  PRINCIPAL/SABER_MAS, con aviso de audio potencialmente desactualizado.
- Pestaña **"Editar entidades"** (ventana de revisión): nombre/
  observable/alternativo/resumen de obras/elementos/personas.

## 4. Archivos modificados/nuevos (ver detalle por bloque en el checkpoint)

**Nuevos:** `src/motor_investigacion/poi_package/imagenes.py`,
`src/motor_investigacion/poi_package/ediciones_manuales.py`,
`tools/exportar_entrega.py`, `tests/test_poi_geodata_destino.py`,
`tests/test_poi_package_imagenes.py`, `tests/test_exportar_entrega.py`,
`tests/test_ediciones_manuales.py`, `Docs/PLAN_CIERRE_PRODUCCION_POI_V1.md`,
`Docs/CHECKPOINT_CIERRE_PRODUCCION_POI_V1.md`,
`Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md`, este informe,
`Docs/evidencias/cierre_produccion_poi_v1/01_ventana_principal_con_botones_nuevos.png`,
`TURISMO/_PRUEBAS/_PRUEBAS/_PRUEBAS/01-POI de Prueba Visual (Bloques A-D)/`.

**Modificados:** `src/poi_manager.py`,
`src/motor_investigacion/entidades/poi/adaptador.py`,
`src/motor_investigacion/poi_package/contrato.py`,
`src/motor_investigacion/poi_package/ensamblador.py`,
`src/motor_investigacion/motor.py`,
`src/motor_investigacion/poi_package/validador.py`,
`src/motor_investigacion/ubiguia_client.py`, `src/ui_main.py`,
`src/ui_investigacion.py`, `tests/test_ubiguia_client.py`,
`tests/test_ui_investigacion.py`, `requirements.txt`,
`PROJECT_STATUS.md`.

**No modificados a propósito** (ajenos a esta tarea, ver sección 6):
`src/motor_investigacion/proveedor_activo.py`,
`TURISMO/ARGENTINA/BUENOS AIRES/LA PLATA/09-Bosque de La Plata (Paseo del Bosque)/_research/`,
`TURISMO/ARGENTINA/CABA/CABA/23-Prueba visual OCT-3C/`.

## 5. Pruebas ejecutadas y resultados

- **Pruebas unitarias/UI nuevas:** 104 pruebas nuevas, todas aprobadas
  (29 Bloque A, 20 Bloque B, 14 Bloque C, 41 Bloque D).
- **Regresión completa** (`python -m unittest discover -s tests`),
  ejecutada varias veces a lo largo de la noche: **430 pruebas, 420
  aprobadas, 10 fallos** -- los mismos 10 en cada corrida, **100%
  atribuibles** al cambio ajeno `USAR_PROVEEDOR_REAL=True` (verificado
  forzando el valor a `False` en memoria sin tocar el archivo: los
  mismos 10 tests pasan). **Cero regresiones introducidas por este
  cierre.**
- **Integración real contra backend aislado** (Bloque E, fuera de la
  suite automática, igual que las pruebas reales ya documentadas para
  M7.2B/M7.3/M7.4): 2 POI de prueba (sencillo y complejo), circuito
  completo, 0 errores, idempotencia confirmada (segundo envío: 0
  creados/0 actualizados/todo reutilizado), publicación real,
  verificación por API pública real (`GET /api/v1/pois/{codigo}`: 200,
  geodata correcta, texto editado manualmente visible, SABER_MAS visible
  bajo la obra). Resultado completo en
  `C:\UBIGUIA_aislado\recorrido02\logs\pruebas_integracion\
  resultado_integracion.json`.

## 6. Pruebas visuales realmente realizadas

- **1 captura real** (no fabricada) de la ventana principal recién
  abierta, con los botones nuevos "Ubicación" e "Imágenes POI v1.0"
  visibles: `Docs/evidencias/cierre_produccion_poi_v1/
  01_ventana_principal_con_botones_nuevos.png`.
- No se generaron capturas de cada pestaña/diálogo individual: la app
  es de escritorio (Tkinter), no hay navegador que automatizar, y
  simular clics a ciegas sobre coordenadas de pantalla sin ninguna
  herramienta de automatización instalada arriesgaba un clic accidental
  sobre "Investigar POI" -- con `USAR_PROVEEDOR_REAL=True` (cambio
  ajeno detectado al inicio), eso dispara una llamada **real y paga** a
  Anthropic. Se decidió no asumir ese riesgo. La verificación profunda
  de cada pantalla se hizo por otra vía, igualmente real: directamente
  contra los widgets de Tkinter desde las pruebas automatizadas
  (`test_ui_investigacion.py`, sección 5) y contra el backend real
  (Bloque E, sección 5) -- ambas son verificación genuina, no
  simulada, solo que no producen una imagen.
- Guía completa para que el usuario complete la verificación visual a
  mano: `Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md`.

## 7. Commits y push

| Commit | Bloque |
|---|---|
| `f39d0c4` | A — geodata/destino_ref |
| `c7a1e15` | B — gestión de imágenes |
| `2190b9a` | C — exportador de entrega |
| `3d51e52` | D — edición manual |
| `3f49927` | G — documentación de cierre (este informe incluido) |

Push normal a `origin/main` (rama de desarrollo del Editor):
`2505ab6..3f49927 main -> main`. **HEAD local y remoto coinciden**:
`3f49927c6334ee2d211e5a35b84a363fd5c0237f`. Sin force push, sin merges
con otras ramas.

El Bloque E (integración real) no generó commit propio: es
verificación contra un backend aislado, sin cambios de código.

## 8. Ubicación de los proyectos de prueba

- `C:\UBIGUIA_aislado\recorrido02\logs\pruebas_integracion\` -- script
  de integración real (`script_integracion.py`), resultado
  (`resultado_integracion.json`), proyectos de prueba usados en el
  Bloque E (`poi_sencillo/`, `poi_complejo/`), ZIPs exportados
  (`exportados/`), script de preparación del POI visual
  (`preparar_poi_prueba_visual.py`), captura de pantalla original
  (`captura_editor_main.png`, copiada también a `Docs/evidencias/`).
- `TURISMO\_PRUEBAS\_PRUEBAS\_PRUEBAS\01-POI de Prueba Visual (Bloques A-D)\`
  (dentro del repositorio) -- proyecto de prueba reutilizable para el
  Bloque F, con los 4 bloques ya ejercitados.

## 9. Comando de inicio del Editor

```powershell
cd C:\Proyectos\Editor_Ubiguia
python src\main.py
```

No requiere URL ni servidor (app de escritorio). Ver
`Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md` sección 5 para levantar
opcionalmente el backend aislado (combos de destino/POI padre en vivo).

## 10. Bloqueos y decisiones adoptadas

- **`UBIGUIA_ADMIN_EMAIL`/`PASSWORD` persistentes a nivel de usuario de
  Windows** (de una prueba manual de OCT-3C) tienen prioridad sobre
  `.env.local` -- causó un primer intento de login fallido en el Bloque
  E. No se modificó esa variable (está fuera de alcance tocar
  configuración general de Windows); se creó, en la base de prueba
  nueva, un admin con exactamente esas credenciales. Documentado en
  `.env.local` (gitignored) y en el checkpoint.
- **Migración 0017 de UBIGUIA** (ajena) tiene un `print()` con emoji que
  rompe en consola Windows no UTF-8 -- resuelto para la sesión con
  `PYTHONIOENCODING=utf-8`, sin tocar el archivo (es código de UBIGUIA,
  fuera de alcance).
- **`asset.url` vacío en `imagenes[]`**: se decidió que NO bloquee la
  exportación (Bloque C), aunque sí sea `ERROR` en la validación local
  -- es exactamente el estado esperado de "imagen incorporada pero
  todavía no publicable" (ver checkpoint, Bloque C).
- **No se tocó** `proveedor_activo.py`, ni las carpetas ajenas de
  `TURISMO/` detectadas al inicio, ni la base `ubiguia_recorrido02_test`
  (contenido ya entregado a Octavio), ni ninguna configuración general
  de Windows, ni UBIGUIA ni Flutter.

## 11. Próximo paso exacto

1. Decidir sobre `USAR_PROVEEDOR_REAL=True` (¿commitear, revertir, o
   dejarlo para una investigación real intencional?) -- es lo único que
   impide una regresión 100% verde.
2. Si se quiere seguir cerrando el plan original: Tarea 4 (UI de
   autoría de `audios.json`) es la única de las 5 que no se tocó.
3. Seguir `Docs/GUIA_PRUEBAS_VISUALES_POI_V1.md` para la validación
   visual manual del usuario.
