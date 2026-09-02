"""POI_PACKAGE v1.0 — soporte local en el Editor (M7.2A).

Subpaquete agnóstico de filesystem: no sabe dónde vive un POI en
TURISMO (eso lo sigue sabiendo exclusivamente
`motor_investigacion.entidades.poi.adaptador`). Contiene únicamente lo
necesario para que el Motor de Investigación pueda pedirle a un
proveedor un resultado con forma de POI_PACKAGE, normalizar sus
códigos y validarlo localmente antes de la revisión humana.

No envía nada a ningún backend ni escribe PostgreSQL — ver
`docs/project/M7.2A` en `PROJECT_STATUS.md` para el alcance exacto.
"""
