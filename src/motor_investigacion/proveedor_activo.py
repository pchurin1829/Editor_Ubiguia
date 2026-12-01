"""Selección del Proveedor de Investigación activo.

Archivo nuevo y aislado: no modifica proveedor.py, proveedor_simulado.py
ni proveedor_anthropic.py. USAR_PROVEEDOR_REAL es una constante temporal
mientras no exista un selector gráfico de proveedor (fuera de alcance de
esta etapa) — cambiarla a True activa ProveedorInvestigacionAnthropic;
en False (valor por defecto) se sigue usando ProveedorInvestigacionSimulado,
exactamente como en las etapas anteriores.
"""
from motor_investigacion import proteccion_api_real
from motor_investigacion.proveedor import ProveedorInvestigacion
from motor_investigacion.proveedor_anthropic import ProveedorInvestigacionAnthropic
from motor_investigacion.proveedor_anthropic_etapas import ProveedorAnthropicPorEtapas
from motor_investigacion.proveedor_etapas import ProveedorEtapas
from motor_investigacion.proveedor_etapas_simulado import ProveedorEtapasSimulado
from motor_investigacion.proveedor_simulado import ProveedorInvestigacionSimulado

USAR_PROVEEDOR_REAL = False


def usar_proveedor_real() -> bool:
    """`USAR_PROVEEDOR_REAL`, salvo dentro de pruebas automatizadas sin
    autorización explícita: ahí siempre se usa el simulado (ver
    `proteccion_api_real`)."""
    return USAR_PROVEEDOR_REAL and not proteccion_api_real.api_real_bloqueada()


def crear_proveedor() -> ProveedorInvestigacion:
    if usar_proveedor_real():
        return ProveedorInvestigacionAnthropic()
    return ProveedorInvestigacionSimulado()


def crear_proveedor_etapas() -> ProveedorEtapas:
    """Mismo criterio que `crear_proveedor()`, para el pipeline
    turístico de 3 etapas (M7.2A2). Comparte la misma constante
    `USAR_PROVEEDOR_REAL` -- no hay dos interruptores independientes
    para elegir proveedor real/simulado."""
    if usar_proveedor_real():
        return ProveedorAnthropicPorEtapas()
    return ProveedorEtapasSimulado()
