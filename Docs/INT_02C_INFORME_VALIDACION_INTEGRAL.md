# INT-02C — Validación funcional integral

## Prueba vertical aislada

Base limpia en PostgreSQL 18, cadena canónica `0054` y backend HTTP local. Los tres paquetes originales de Bosque, Observatorio y Museo pasaron validate. Las huellas de las tablas inspeccionadas se mantuvieron tras validar. Se importaron y reimportaron sin cambios en esas huellas. El ZIP original conserva SHA-256 `f5823107ff3d9299b61c9afe2060ce318a0332b705bff8e6e6a5563e65527907`; las 15 entradas del manifiesto se verificaron. Los cuatro MP3 se instalaron y respondieron HTTP 200 con tamaño y SHA-256 del manifiesto.

Publicación y alta de Recorrido 02 por lugar/parada, con códigos durables, paradas 1/2/3, radios de 40 m, coordenadas y audio resuelto desde el lugar. Se comprobó G1 mediante borrador público 404, publicación, despublicación (dos paradas visibles) y republicación (tres paradas). Se verificaron listado y detalle, obras, juegos persistidos, imágenes y atribuciones en DB. Una prueba posterior agregó a la copia un complementario de Saber Más y una imagen local de prueba para comprobar ambos tipos de audio en la API, subida admin y recuperación íntegra por URL relativa. El ZIP y sus paquetes se mantuvieron intactos. Se comprobó favorito por código durable, login de turista, login admin, acceso protegido, renovación y rechazo del refresh rotado.

Atribuciones completas siguen pendientes en la API pública. Las imágenes externas conservan URL y atribución registrada, sin verificación de sus servidores. No se implementó el circuito definitivo.

## Regresión final

| Componente | Resultado |
|---|---|
| Backend | `pytest tests -q --tb=short`: 472 aprobadas, 1 omitida, 24 fallos. Con código de `6e2995f` sobre el mismo estado se reprodujeron 22 (auth, dashboard, emergency, guides y estados del piloto Sarmiento). Las dos de evidencia se reprodujeron en una base canónica limpia de main y pasaron después de la suite de ingesta del caso Sarmiento que instala la evidencia esperada (10 aprobadas). Se mantuvo la suite original. |
| Flutter | 200 pruebas aprobadas, 17 omitidas. Análisis con 228 avisos/informaciones, sin errores. Build APK debug aprobado. El intento web detectó que la app turística no tiene plataforma web configurada. Se usó su destino Android. |
| Panel | 62 pruebas aprobadas, análisis con 82 avisos/informaciones, sin errores, y build web JavaScript aprobado. El diagnóstico de compatibilidad Wasm de `dart:html` es propio del destino actual. Chrome headless montó Flutter con un proxy local del mismo origen. Las operaciones protegidas se comprobaron por API; queda para revisión humana el flujo visual completo del panel. |

Corrección `e8a5759`: el tour pausa su reproductor antes de abrir la ficha por código durable. Los widgets compartidos prueban reproducción simulada, orden, deduplicación, idioma, fallback y etiqueta. La APK arrancó en un AVD Android 34 en modo descartable. Queda pendiente la aceptación auditiva completa en dispositivo físico, incluido regreso al tour y confirmación de ausencia de superposición en uso real.

Se ejecutaron verificaciones generales tras integrar el ajuste de Flutter. Los archivos de configuración y locks que las herramientas modificaron durante la preparación se restauraron antes del commit final. Los logs detallados de pruebas HTTP, migración, analyzers y builds se conservaron fuera de Git en el laboratorio temporal.

## Aceptación observada en Android

En el AVD Android 34 se verificó el login con el backend de prueba, el detalle de Recorrido 02, la entrada al tour, la apertura de la ficha de Bosque por código durable y el regreso al tour. El servidor local registró HTTP 200 de una foto de lugar con URL relativa y del detalle de Observatorio solicitado desde el emulador. La confirmación visual de todas las fichas y obras permanece pendiente.

ExoPlayer rechazó HTTP hacia el alias de loopback del emulador por la política cleartext de Android. Se preservó esa protección. La prueba del backend confirma los MP3 por HTTP, pero la reproducción en el dispositivo, el comportamiento audible de la pausa y la ausencia de superposición requieren aceptación con un origen HTTPS aislado y autorizado.
