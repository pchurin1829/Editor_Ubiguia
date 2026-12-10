# INT-03 — Cierre técnico de integración

## Estado

Rama `integracion/int-01b`, worktree `C:/Proyectos/UBIGUIA_int_01b`. Un fetch final confirmó `origin/main@6e2995f4418cf3a64f6e8566778a46fd8457299a`, sin commits nuevos respecto de la base original. Rama publicada y HEAD local/remoto cotejado en `204c71cccb3cb1ad81e2cb1a5b2dc8c1f6a65d08`. [PR #4 en borrador](https://github.com/Dyz0r/UBIGUIA/pull/4), con base main. La aprobación, el merge y el despliegue quedan fuera de este cierre.

| Commit | Alcance |
|---|---|
| `f82052e` | GENERAL y COMPLEMENTARIO en Saber Más, selección/fallback de idioma, deduplicación y pruebas. |
| `4e98ff8` | La Plata, entrega original, guía de importación y evidencia histórica. |
| `d2380d6`, `280eb96` | Tool y guía de transición 0049, con huella lógica compatible con restauraciones. |
| `e8a5759` | Pausa del tour al abrir la ficha del lugar. |
| `204c71c` | Estado de integración y traspaso en UBIGUIA. |

La cadena Alembic de main conserva un único head `0054` y sus archivos coinciden con origin/main. Se limitó el diff a código, pruebas, artefactos de entrega y documentos. El ZIP y los respaldos conservan los hashes informados. Las referencias main y pablo-v3 y los cambios locales de trabajo se preservaron.

Ver [informe de migraciones](INT_02B_INFORME_MIGRACIONES.md) y [validación integral](INT_02C_INFORME_VALIDACION_INTEGRAL.md) para alcances y resultados. Se separaron 24 fallos preexistentes del backend de los controles nuevos. La aceptación física de audio y recorrido, la revisión visual del panel y la aprobación de Octavio continúan pendientes. Octavio debe clasificar su base y comprobar respaldo/restauración antes de cualquier transición autorizada. Pablo conserva la entrega y su trazabilidad y valida el contenido.

## Mensaje listo para Octavio

> Hola, Octavio. Dejé el PR borrador #4 para integrar Saber Más GENERAL y complementarios, la pausa del tour al abrir la ficha, la entrega de La Plata y la transición documentada de la 0049. En aislado pasaron la vertical de los tres POI, los hashes HTTP de los cuatro MP3, G1, favoritos, sesión admin, 200 pruebas de Flutter y 62 del panel. Se compilaron APK debug y panel web. Los 24 fallos del backend se comprobaron con el código original de main y están detallados en el informe.
>
> Revisá el diff, la guía lugar/parada, la vuelta desde la ficha al tour y la aceptación de audio en dispositivo físico. Para tu instalación, primero respaldá DB y uploads y comprobá procedencia, esquema y catálogos en una copia. Solo una copia identificada como 0049 de Pablo y sin conflictos debe seguir el puente excepcional. PR: https://github.com/Dyz0r/UBIGUIA/pull/4
>
> Una vez que apruebes e incorpores el PR, ambos verificamos el nuevo HEAD de main, adoptamos esa base común y abrimos ramas independientes por funcionalidad. Conservamos pablo-v3 como referencia histórica.

## Continuidad

1. Aprobación e incorporación del PR por Octavio.
2. Adopción de main como base común y creación de ramas acotadas por funcionalidad.
3. IMG-01B, diseño definitivo del circuito de imágenes.
4. IMG-02, almacenamiento, versiones e importación de imágenes.
5. IMG-03, integración con Editor UBIGUIA.
6. IMG-04, API pública y visualización Flutter.
7. IMG-05, aceptación integral del circuito.
8. Piloto del Cementerio de la Recoleta.
9. Investigación histórica y simbólica de tumbas.
10. Juegos de observación.
11. Juegos de diferencias.
12. Puntos, premios y canjes.
13. Generalización a otros destinos.
