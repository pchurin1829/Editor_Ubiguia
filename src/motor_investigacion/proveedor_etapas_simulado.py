"""Proveedor por Etapas simulado (M7.2A2). Sin red, sin costo.

Mismo rol que `ProveedorInvestigacionSimulado` (proveedor_simulado.py)
pero para el contrato `ProveedorEtapas`: permite ejercitar todo el
pipeline de 3 etapas (Investigación → Experiencia turística →
Ensamblado) sin llamar a Anthropic, para desarrollo y pruebas.
"""
import uuid
from datetime import datetime
from decimal import Decimal

from motor_investigacion.entidad import (
    RESULTADO_OK,
    ContextoEntidad,
    CostosInvestigacion,
    MetadatosProveedor,
    MetricasInvestigacion,
    ResultadoEtapaConocimiento,
    ResultadoEtapaExperiencia,
    UsoBusquedaWeb,
    UsoTokens,
)
from motor_investigacion.poi_package.normalizacion import normalizar_codigo
from motor_investigacion.proveedor_etapas import ProveedorEtapas


def _metricas_simuladas(nombre: str, modelo: str) -> MetricasInvestigacion:
    ahora = datetime.now().isoformat(timespec="seconds")
    cero = Decimal("0")
    return MetricasInvestigacion(
        id_intento=uuid.uuid4().hex,
        iniciado_en=ahora,
        finalizado_en=ahora,
        duracion_ms=0,
        proveedor=nombre,
        modelo=modelo,
        resultado=RESULTADO_OK,
        llamadas_logicas_api=0,
        reintentos_transporte=0,
        tokens=UsoTokens(entrada=0, salida=0, cache_escritura=0, cache_lectura=0),
        busqueda_web=UsoBusquedaWeb(solicitudes_reportadas=0, busquedas_exitosas=0, busquedas_con_error=0, codigos_error=[]),
        costos_usd=CostosInvestigacion(
            tokens_entrada=cero, tokens_salida=cero, cache_escritura=cero,
            cache_lectura=cero, busqueda_web=cero, total_estimado=cero, costo_completo=True,
        ),
        tarifa=None,
    )


class ProveedorEtapasSimulado(ProveedorEtapas):
    nombre = "simulado"
    modelo = "mock-1"

    def investigar_conocimiento(self, contexto: ContextoEntidad) -> ResultadoEtapaConocimiento:
        codigo_poi = normalizar_codigo(contexto.nombre) or "poi-simulado"
        codigo_obra = f"{codigo_poi}-obra-principal"
        codigo_fuente = f"fuente-simulada-{codigo_poi}"
        codigo_evidencia = f"evidencia-simulada-{codigo_poi}"
        codigo_afirmacion = f"afirmacion-simulada-{codigo_poi}"

        conocimiento = {
            "poi": {"codigo": codigo_poi, "tipo": "DESCONOCIDO", "nombre": contexto.nombre},
            "obras": [{"codigo": codigo_obra, "poi_ref": codigo_poi, "tipo": "DESCONOCIDO", "nombre": contexto.nombre}],
            "elementos": [], "subelementos": [], "personas": [], "simbolos": [], "relaciones": [],
            "fuentes": [{
                "codigo": codigo_fuente, "tipo_fuente": "OTRO", "titulo": f"Fuente simulada para {contexto.nombre}",
                "autor_institucion": "Proveedor por Etapas Simulado", "url": "https://ejemplo.invalid/fuente-simulada",
                "referencia": "", "fecha": None, "fecha_consulta": "", "calidad": "D",
                "notas": "Contenido de prueba. No usar en producción.",
            }],
            "evidencias": [{
                "codigo": codigo_evidencia, "fuente_ref": codigo_fuente, "tipo": "OTRO",
                "detalle": "Evidencia de prueba generada por ProveedorEtapasSimulado.", "ubicacion_en_fuente": "",
            }],
            "afirmaciones": [{
                "codigo": codigo_afirmacion, "entidad_ref": codigo_obra, "tipo": "HIPOTESIS",
                "texto": "Afirmación de prueba generada por ProveedorEtapasSimulado.", "certeza": "BAJA",
                "evidencias": [{"evidencia_ref": codigo_evidencia, "stance": "APOYA"}],
            }],
            "discrepancias": [],
        }
        return ResultadoEtapaConocimiento(
            conocimiento=conocimiento,
            metadatos_proveedor=MetadatosProveedor(nombre=self.nombre, modelo=self.modelo),
            metricas=[_metricas_simuladas(self.nombre, self.modelo)],
        )

    def crear_experiencia_turistica(self, contexto: ContextoEntidad, conocimiento: dict) -> ResultadoEtapaExperiencia:
        entidad_ref = conocimiento["obras"][0]["codigo"] if conocimiento.get("obras") else conocimiento["poi"]["codigo"]
        afirmaciones_ref = [a["codigo"] for a in conocimiento.get("afirmaciones", [])]
        codigo_poi = conocimiento["poi"]["codigo"]

        experiencia = {
            "contenidos": [{
                "codigo": f"contenido-simulado-{codigo_poi}-principal", "entidad_ref": entidad_ref, "tipo": "PRINCIPAL",
                "titulo": None, "texto": {"es": f"Contenido turístico de prueba para {contexto.nombre}."},
                "orden": 0, "afirmaciones_ref": afirmaciones_ref,
            }],
            "juegos_observacion": [],
        }
        return ResultadoEtapaExperiencia(
            experiencia=experiencia,
            metadatos_proveedor=MetadatosProveedor(nombre=self.nombre, modelo=self.modelo),
            metricas=_metricas_simuladas(self.nombre, self.modelo),
        )
