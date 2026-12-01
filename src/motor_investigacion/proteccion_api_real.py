"""Protección contra el consumo accidental de APIs pagas durante las
pruebas automatizadas.

Regla: dentro de un proceso de pruebas (`unittest`/`pytest`), ningún
proveedor real se usa salvo autorización explícita por variable de
entorno. Es independiente de `USAR_PROVEEDOR_REAL` (configuración
operativa del Editor), que no se toca.

- `crear_proveedor()`/`crear_proveedor_etapas()` devuelven el proveedor
  simulado aunque `USAR_PROVEEDOR_REAL` sea `True`.
- Segunda barrera: la construcción de un cliente real del SDK de
  Anthropic se rechaza (antes de cualquier solicitud HTTP).

Las pruebas que deban usar la API real van fuera de `tests/` y se
ejecutan solo con `UBIGUIA_PERMITIR_API_REAL=1` puesto a mano para esa
corrida."""
import os
import sys

VARIABLE_AUTORIZACION = "UBIGUIA_PERMITIR_API_REAL"


def en_pruebas_automatizadas() -> bool:
    return "unittest" in sys.modules or "pytest" in sys.modules or "PYTEST_CURRENT_TEST" in os.environ


def api_real_autorizada() -> bool:
    return os.environ.get(VARIABLE_AUTORIZACION) == "1"


def api_real_bloqueada() -> bool:
    """`True` si este proceso es una prueba automatizada sin
    autorización explícita para usar APIs reales."""
    return en_pruebas_automatizadas() and not api_real_autorizada()


MENSAJE_BLOQUEO = (
    "Llamada real a la API bloqueada: el proceso es una prueba automatizada "
    f"sin autorización explícita ({VARIABLE_AUTORIZACION}=1). Las pruebas "
    "ordinarias deben usar proveedores simulados o mocks."
)
