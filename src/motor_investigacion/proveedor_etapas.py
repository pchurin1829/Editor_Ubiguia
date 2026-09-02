"""Contrato de Proveedor por Etapas del pipeline turístico (M7.2A2).

Espeja el patrón de `proveedor.py` (contrato agnóstico de proveedor
concreto), pero para el pipeline de 3 etapas en vez del flujo de una
sola llamada (`ProveedorInvestigacion`, que sigue existiendo sin
cambios para el flujo legado de POI_MASTER_BORRADOR.md).

Reutiliza `ErrorProveedorInvestigacion` (`proveedor.py`) como base de
error -- no se define una jerarquía de excepciones nueva.
"""
from abc import ABC, abstractmethod

from motor_investigacion.entidad import ContextoEntidad, ResultadoEtapaConocimiento, ResultadoEtapaExperiencia


class ProveedorEtapas(ABC):
    nombre: str = "desconocido"
    modelo: str = "desconocido"

    @abstractmethod
    def investigar_conocimiento(self, contexto: ContextoEntidad) -> ResultadoEtapaConocimiento:
        """ETAPA 1: investiga la entidad y devuelve el conocimiento
        granular (estructura física, personas, símbolos, relaciones,
        fuentes, evidencias, afirmaciones, discrepancias -- ver
        `poi_package/contrato_etapas.py`). Debe devolver un resultado
        completo o lanzar una excepción -- nunca uno parcial."""

    @abstractmethod
    def crear_experiencia_turistica(
        self, contexto: ContextoEntidad, conocimiento: dict
    ) -> ResultadoEtapaExperiencia:
        """ETAPA 2: a partir del `conocimiento` ya producido (y
        típicamente ya validado localmente) por ETAPA 1, decide qué
        vale la pena contarle al turista y devuelve contenido turístico
        + juegos de observación, referenciando exclusivamente códigos
        ya existentes en `conocimiento` (nunca códigos nuevos)."""
