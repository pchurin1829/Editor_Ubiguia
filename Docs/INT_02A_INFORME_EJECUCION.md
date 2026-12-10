# INT-02A — Informe de ejecución

## Rama y alcance

- Rama `integracion/int-01b` en `C:/Proyectos/UBIGUIA_int_01b`. El destino estaba disponible. Estado final del worktree limpio, sin cambios pendientes en el índice ni en archivos versionados.
- Base `origin/main@6e2995f4418cf3a64f6e8566778a46fd8457299a`. Fuente `pablo-v3@dbd080310297fffae50f55a96a1ce33fb08e3e35`, con comportamiento de audio de `327c75d935fb15118550b3887dc48addbc5b82ba`.
- Corrección funcional `f82052e6ad792bb3541cb4f3f5c92e2d86b0f3fd`.
- Contenidos y guía `4e98ff8bdcd857671cea112337843e4c15b27e58`.

En `C:/Proyectos/UBIGUIA`, HEAD y `pablo-v3` siguen en `dbd0803`, el diff versionado y staged está vacío y el estado de los archivos locales no rastreados coincide con el observado al inicio. Las escrituras de integración se hicieron en el worktree independiente. El ZIP de ese directorio original conserva su hash. `main` y `origin/main` conservaron sus referencias; no se hizo push ni PR.

## Corrección funcional y pruebas

Cambios bajo `ubiguia_frontend/ubiguia_app/`:

- `lib/utils/audio_url.dart` incorpora la selección de GENERAL seguido de COMPLEMENTARIOS, con los selectores de idioma y fallback existentes, complementarios ordenados por `orden` y deduplicación por código.
- `lib/widgets/audio_player_card.dart` consume la lista combinada, conservando la etiqueta del idioma efectivo de cada pista, el resolvedor, el controlador y el coordinador vigentes. `lib/widgets/saber_mas_card.dart` actualiza el comentario.
- `test/utils/audio_url_test.dart` y `test/widgets/audio_player_card_test.dart` cubren tipos, orden, fallback, duplicados, listas vacías, etiqueta y URL de reproducción con controlador falso. Incluyen el GENERAL en Saber Más de ficha y obra.

Se ejecutó `flutter test --no-pub --reporter expanded test/utils/audio_url_test.dart test/widgets/audio_player_card_test.dart` con **33 pruebas aprobadas** en la última corrida. La preparación de dependencias fue offline, desde caché local. El lockfile generado por esa preparación se restauró antes de los commits. Se mantuvieron las mejoras de Octavio.

Por inspección de código, el detalle de recorrido y el tour virtual abren `PoiPublicoScreen` mediante `lugarCodigo` cuando está presente. La ficha de POI abre la obra desde `poi_publico_screen.dart`. La incorporación usa los widgets compartidos de ficha y obra, sin cambios en navegación ni en la narración propia de parada. Los widgets de POI y obra se probaron con datos simulados. Queda pendiente verificar en dispositivo el recorrido virtual abriendo la ficha, escuchando el GENERAL de Estancia Iraola y regresando al tour, incluida una posible superposición entre el reproductor del tour y el de la ficha. No se ejecutó la suite general ni un build integral.

## Contenidos preservados

El commit de contenidos incorpora 30 archivos, 29 blobs históricos verificados por identidad con `dbd0803` y una guía nueva.

- En `delivery/recorrido_02/`: `poi_packages/bosque.json`, `poi_packages/observatorio.json`, `poi_packages/museo.json`, `recorrido.json`, `imagenes/bosque-lago.jpg`, `imagenes/observatorio-fachada.jpg`, `imagenes/museo-fachada.jpg`, `ATRIBUCIONES.md`, `MANIFEST.json`, `INFORME_VALIDACION.md`, `INSTRUCCIONES_OCTAVIO.md` y `README.md`.
- En `docs/architecture/recorrido-la-plata/`: `guiones.md`, `recorrido.json`, `README.md`, `bosque/INVESTIGACION_COMPLEMENTARIA.md` y los archivos `_research/audios.json` y `_research/poi_package.json` de `bosque/`, `observatorio/` y `museo/`.
- En el mismo árbol editorial: `AUDITORIA_INTEGRACION_BOSQUE_2026-11.md`, `CHECKPOINT_RECORRIDO_02.md`, `INFORME_CIERRE_RECORRIDO_02.md`, `INFORME_EJECUCION_NOCTURNA_2026-11-24.md`, `RECORRIDO_02_PLAN_HABILITACION.md` y `UBIGUIA_CONTINUIDAD_2026-11-20.md`. También se preservó `docs/architecture/INTEGRACION_EDITOR_POI_AUDIO_ESTADO_2026-11.md`. Se conservaron los espacios Markdown usados como saltos de línea en cuatro informes históricos, verificados contra sus blobs fuente.
- La guía activa `delivery/RECORRIDO_02_IMPORTACION_VIGENTE.md` documenta el flujo lugar/parada, la verificación del manifiesto y el carácter histórico del puente multimedia y de los procedimientos anteriores.
- Los cuatro MP3 permanecen en el ZIP original y en el historial de Pablo: `audio-bosque-principal-es.mp3`, `audio-bosque-saber-mas-es.mp3`, `audio-observatorio-principal-es.mp3` y `audio-museo-principal-es.mp3`. La nueva rama registra su procedencia sin duplicar esos binarios.

## ZIP original

Localizado en `C:/Proyectos/UBIGUIA/delivery/recorrido_02_entrega_20261128.zip`. Búsqueda puntual por nombre en `C:/Proyectos`, `C:/UBIGUIA_aislado` y `C:/Users/Usuario/Documents`. SHA-256 verificado al localizarlo y al comprobar el directorio fuente:

`f5823107ff3d9299b61c9afe2060ce318a0332b705bff8e6e6a5563e65527907`

ZIP legible con 16 entradas. Coincidieron los tamaños y hashes de los 15 archivos inventariados por el manifiesto. Los JSON de distribución conservan los bytes CRLF originales en el ZIP. Los blobs Git preservados mantienen su representación histórica LF. El ZIP quedó intacto, sin extracción al repositorio, reconstrucción ni agregado a Git.

## Cierre y pendientes

Sin bloqueos para los dos commits locales. Pendientes de aceptación humana: viaje de ida y vuelta entre tour virtual y ficha en un dispositivo, comprobación de reproducción simultánea entre contextos y revisión editorial de voces del Observatorio y Museo antes de publicar. El ZIP local verificado y el historial de Pablo respaldan los MP3; sigue pendiente acordar con Octavio el canal permanente de artefactos para compartir la entrega.

No se ejecutaron migraciones, se tocaron bases, se implementó el puente 0049, se consumieron APIs externas ni se accedió a producción o VPS. INT-02B queda pendiente de autorización.
