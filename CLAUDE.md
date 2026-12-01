# CLAUDE.md

# Proyecto

Editor UBIGUIA

Sistema para administrar y generar el contenido turístico utilizado por UBIGUIA.

El objetivo principal es producir contenido de alta calidad y administrar los POIs de manera segura y consistente.
# Metodología de trabajo

## Principio de decisión

Antes de responder una consulta de arquitectura, diseño o estrategia:

- Analizar internamente todas las alternativas necesarias.
- Presentar únicamente la recomendación considerada mejor.
- Explicar brevemente por qué.
- No presentar mejoras incrementales o cambios de rumbo salvo que exista:
  - nueva evidencia objetiva;
  - cambio de objetivos;
  - error demostrado.

PRINCIPIO DE CONCRECIÓN

La calidad de una decisión se mide por su capacidad de ser ejecutada.

Una buena decisión aplicada vale más que una decisión marginalmente mejor que retrasa el proyecto.

En caso de duda, priorizar la concreción del MVP.

Las decisiones aprobadas se consideran cerradas y no se reabren sin una causa objetiva.

El objetivo del proyecto es ejecutar, no rediseñar continuamente.

---

# Arquitectura

El proyecto administra:

- POIs
- Textos
- Traducciones
- Audios
- Imágenes
- Videos
- Metadatos
- Exportación

La estructura de carpetas definida para los POIs se considera estable.

---

# Principios del Proyecto

- Priorizar terminar funcionalidades antes que reorganizar el proyecto.
- No rediseñar estructuras ya aprobadas.
- No modificar la organización de carpetas salvo autorización.
- No mover automáticamente contenido existente.
- No generar documentación innecesaria.
- Priorizar producción de contenido sobre mejoras cosméticas.
- No reabrir decisiones ya aprobadas.
- Si una decisión figura en esta documentación, se considera definitiva salvo impedimento técnico objetivo.

---

# Estructura Oficial de un POI

Cada POI debe mantener la estructura oficial del proyecto.

Las carpetas compartidas:

- imagenes
- videos

Las carpetas específicas por idioma:

- ESPAÑOL
- INGLES
- PORTUGUES

Cada idioma mantiene:

- texto
- metadatos
- audio

---

# Flujo de Producción

El orden oficial de producción es:

1. Texto Español
2. Texto Inglés
3. Texto Portugués
4. Importación
5. Audio Español
6. Audio Inglés
7. Audio Portugués
8. Verificación
9. Commit

---

# Git

- Commits pequeños.
- Un cambio funcional = un commit.
- Compilar o validar antes de cada commit.
- Mantener origin/main sincronizado.

---

# Pruebas automatizadas y APIs pagas

- Las pruebas ordinarias (`tests/`) nunca consumen APIs pagas: usan proveedores simulados o mocks, con cualquier valor de `USAR_PROVEEDOR_REAL`.
- `src/motor_investigacion/proteccion_api_real.py` lo garantiza: dentro de `unittest`/`pytest`, `crear_proveedor*()` devuelve el simulado y se bloquea la construcción del cliente real del SDK de Anthropic.
- `USAR_PROVEEDOR_REAL` es configuración operativa del usuario: no modificarla ni commitearla.
- Las pruebas contra APIs reales van fuera de `tests/` y solo se ejecutan con autorización explícita del usuario y `UBIGUIA_PERMITIR_API_REAL=1` puesto solo para esa corrida. Nunca setear esa variable de forma persistente.
- Antes de ejecutar cualquier prueba que pueda llamar a un servicio externo pago, confirmar con el usuario. Como resguardo adicional, ejecutar las pruebas con `ANTHROPIC_API_KEY` falsa en el proceso.
- No usar ni mostrar credenciales.

---

# Documentación

El proyecto utiliza únicamente estos documentos como referencia permanente:

- CLAUDE.md
- ROADMAP.md
- PROJECT_STATUS.md

No generar documentación adicional salvo que aporte valor real.