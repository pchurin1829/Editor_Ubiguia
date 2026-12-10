# INT-02B — Informe de migraciones

## Resultado

Los cuatro escenarios sintéticos y las dos copias restauradas alcanzaron la revisión canónica `0054`. Se trabajó sobre un PostgreSQL 18 temporal en loopback `56550`, bases separadas por caso y directorios de uploads independientes. Los originales y respaldos se leyeron en su ubicación y sus bytes se preservaron.

| Respaldo restaurado | Detección inicial | SHA-256 del respaldo | Resultado |
|---|---|---|---|
| `C:/UBIGUIA_aislado/backups/ubiguia_recorrido02_post_cierre_20261128.dump` | C, 0049 de Pablo, tres paradas | `b0b5f71dd47f63da41feb64b0d4f2f0c9f733fb12c548a547f5ee2b556a44699` | 0054, con mapa de correspondencias legacy y medios preservados |
| `C:/UBIGUIA_aislado/integracion_final_20261201/respaldo_ubiguia_editor_integracion_test_antes.dump` | C, 0049 de Pablo, sin conflictos detectados | `7069f2f3bb442e50d41ae49ed0a5f2d2427c288d2a5fd122975e784b28d2facf29` | 0054, con filas de dominio y referencias multimedia idénticas |

## Ensayos y corrección

- INT-02B.1 comprobó A/B/C/D, rechazo de ocho clases de conflicto, rollback ante una referencia incorrecta, rechazo de reaplicación y restauración del dump sintético. Conservó FK de catálogos, audio GENERAL, créditos y zona.
- En la prueba real, la primera comparación del puente hizo rollback por diferencias de representación de un dump restaurado. El commit `280eb96` lleva la huella a orden por nombre de columna y normaliza únicamente el cast equivalente de arrays literales en CHECK. Se siguen comparando tipos, nulabilidad, defaults, constraints, validación e índices. No se modificaron migraciones ni la tabla de versiones con stamp.
- Copia del Editor: huellas completas iguales antes/después de entidades (69), POI (4), obras (11), elementos (21), relaciones (15), contenidos (15), audios (4), imágenes (2), juegos (6) y tablas de zonas y cruces (vacías). Cuatro archivos locales verificados y dos URLs externas inventariadas sin consultarlas.
- Copia Recorrido 02: paradas 1/2/3, lugares 69/117/119. Cada MP3 legacy coincide en hash y duración con el GENERAL publicado del lugar (112/48/47 segundos). Se conservó un mapa de referencias iniciales y se desactivó solo la fuente redundante de la copia antes de 0051. Los seis ficheros de audio implicados se conservaron. Cada foto legacy coincide por SHA-256 con la foto acreditada del ZIP. 0052 trasladó la referencia local; en la copia se reprodujeron su autoría, derechos, fuente y textos a partir de la fila acreditada, conservando ambas filas. Se conservaron los IDs y las huellas de filas de entidades, obras, elementos, relaciones, contenidos, audios, juegos y zonas. Las URL históricas quedaron registradas.
- Cero huérfanos, favoritos en colisión, paradas sin lugar y divergencias de coordenadas detectados en las dos copias. Las verificaciones de clave de favorito y de juegos vinculados a zonas con datos poblados correspondieron al ensayo sintético cuando las copias reales carecían de esos casos.

Los JSON de inspección, el registro de la transición y el mapa de medios quedaron en el laboratorio temporal de esta ejecución, fuera de Git. En otra instalación se requiere un inventario propio, respaldo restaurable y aprobación de cualquier caso con datos divergentes. La prueba real valida estos dos respaldos y la comparación del esquema, con el alcance de las huellas implementadas.
