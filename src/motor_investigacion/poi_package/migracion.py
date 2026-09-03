"""Migración de identidad de POI para artefactos LEGADOS (M7.4B).

`poi_padre_codigo` (ver `entidad.py`/`proveedor_anthropic_etapas.py`/
`validador.py`) resuelve la identidad del POI contenedor para
investigaciones NUEVAS, inyectándola en el prompt de ETAPA 1 antes de
llamar a Anthropic. No sirve para artefactos ya generados ANTES de que
ese mecanismo existiera -- caso real que motivó este módulo: Bartolomé
Mitre (M7.4), cuyo `poi_package.json` ya tiene `poi.codigo =
"poi-tumba-mitre-recoleta"` (inventado) en vez de reutilizar el POI
real `"poi-cementerio-recoleta"`.

`migrar_identidad_poi_package()` es la única forma soportada de
corregir eso sin perder la investigación real (fuentes, evidencias,
afirmaciones, discrepancias, contenido turístico) ni volver a llamar a
Anthropic: cambia EXCLUSIVAMENTE el `codigo` del POI y las referencias
internas que apuntan exactamente a él, dejando todo lo demás bit a bit
idéntico.

IMPORTANTE -- esto es una utilidad EXPLÍCITA para artefactos legados,
NO una corrección automática:

- `motor.py` NUNCA la invoca.
- `ensamblador.py` (ETAPA 3, pipeline normal) NUNCA la invoca.
- No corre después de ninguna llamada a Anthropic.
- Se invoca a mano, una vez, sobre un `poi_package.json` ya existente,
  cuando un editor humano decide reconciliar su identidad.

Trabaja siempre sobre dicts ya parseados (nunca sobre el JSON
serializado como texto -- ningún search/replace de strings).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from . import contrato, validador

# Campos `_ref` escalares que el contrato (`contrato.py`) permite
# resolver contra el espacio de nombres compartido de "codigos_entidad"
# (POI + `contrato.COLECCIONES_ENTIDAD` -- ver
# `validador._todos_los_objetos_entidad`/`_validar_referencias`): los
# únicos que estructuralmente podrían apuntar al `codigo` del propio
# POI. Deliberadamente NO incluye campos que resuelven contra un
# espacio de nombres distinto (`afirmaciones_ref`, `evidencia_ref`,
# `zonas_imagen_ref`, `fuente_ref`, `imagen_ref`) -- esos nunca pueden
# referenciar un POI por contrato, migrarlos sería incorrecto.
_CAMPOS_REF_ENTIDAD = (
    ("obras", "poi_ref"),
    ("elementos", "obra_ref"),
    ("subelementos", "elemento_ref"),
    ("relaciones", "origen_ref"),
    ("relaciones", "destino_ref"),
    ("afirmaciones", "entidad_ref"),
    ("contenidos", "entidad_ref"),
    ("imagenes", "entidad_ref"),
    ("zonas_imagen", "entidad_ref"),
    ("juegos_observacion", "entidad_ref"),
)


class MigracionIdentidadError(ValueError):
    """La migración no puede aplicarse con seguridad. `package` de
    entrada nunca se modifica cuando se lanza esta excepción -- toda la
    función opera sobre una copia, que solo se devuelve al final, tras
    pasar todas las salvaguardas."""


@dataclass
class ReferenciaMigrada:
    coleccion: str
    codigo_propio: str | None
    campo: str
    valor_anterior: str
    valor_nuevo: str


@dataclass
class CampoPoiMigrado:
    campo: str
    valor_anterior: str
    valor_nuevo: str


# Campos del objeto `poi` (contrato._POI: codigo/tipo/nombre,
# additionalProperties=False) que `campos_poi_canonicos` puede
# corregir -- todos excepto `codigo`, que tiene su propio par de
# parámetros dedicado (`codigo_anterior`/`codigo_canonico`) porque
# además dispara la migración de referencias internas.
_CAMPOS_POI_CORREGIBLES = ("tipo", "nombre")


@dataclass
class ReporteMigracionIdentidad:
    """Reporte explícito de qué se modificó -- nunca implícito ni
    deducible solo por diff de JSON (M7.4B punto 3.8)."""

    codigo_anterior: str
    codigo_canonico: str
    poi_codigo_migrado: bool = False
    referencias_migradas: list[ReferenciaMigrada] = field(default_factory=list)
    campos_poi_migrados: list[CampoPoiMigrado] = field(default_factory=list)

    def total_cambios(self) -> int:
        return (
            (1 if self.poi_codigo_migrado else 0)
            + len(self.referencias_migradas)
            + len(self.campos_poi_migrados)
        )


def _codigo_de(objeto) -> str | None:
    valor = objeto.get("codigo") if isinstance(objeto, dict) else None
    return valor if isinstance(valor, str) else None


def _todos_los_codigos_entidad(package: dict) -> set[str]:
    codigos: set[str] = set()
    poi = package.get("poi")
    if isinstance(poi, dict):
        codigo_poi = _codigo_de(poi)
        if codigo_poi:
            codigos.add(codigo_poi)
    for nombre in contrato.COLECCIONES_ENTIDAD:
        for objeto in package.get(nombre) or []:
            codigo = _codigo_de(objeto)
            if codigo:
                codigos.add(codigo)
    return codigos


def migrar_identidad_poi_package(
    package: dict,
    codigo_anterior: str,
    codigo_canonico: str,
    *,
    campos_poi_canonicos: dict[str, str] | None = None,
) -> tuple[dict, ReporteMigracionIdentidad]:
    """Migra la identidad del POI de un `poi_package` legado.

    Cambia `package["poi"]["codigo"]` (de `codigo_anterior` a
    `codigo_canonico`), las referencias `_ref` que apuntan EXACTO a
    `codigo_anterior` dentro del espacio de nombres de entidades
    (`_CAMPOS_REF_ENTIDAD`), y -- genérico, no específico de ningún
    caso puntual -- opcionalmente cualquier otro campo del objeto
    `poi` (`tipo`/`nombre`, ver `_CAMPOS_POI_CORREGIBLES`) que deba
    coincidir con el valor real ya existente en UBIGUIA.

    Por qué existe `campos_poi_canonicos`: reutilizar el `codigo` real
    de un POI padre no alcanza para que UBIGUIA lo trate como REUSE
    puro -- si CUALQUIER otro campo editable del POI (`nombre`, `tipo`)
    difiere del valor real ya persistido, la ingesta lo clasifica como
    UPDATE (nunca CREATE, pero tampoco REUSE), arriesgando sobrescribir
    un dato canónico de una entidad compartida con texto específico de
    la investigación que se está migrando. Caso real que lo motivó:
    Mitre migrado solo por `codigo` seguía enviando
    `poi.nombre = "Tumba de Bartolomé Mitre, Cementerio de la
    Recoleta"` en vez del nombre real `"Cementerio de la Recoleta"` --
    UBIGUIA lo resolvía como UPDATE del POI compartido, no REUSE. Este
    parámetro deja la corrección explícita y auditable (reporte),
    nunca implícita, y no asume qué caso concreto la dispara.

    No toca ningún `codigo` de otra colección, ningún texto de otra
    entidad, no agrega ni elimina entidades, no reinterpreta contenido.

    Devuelve `(package_migrado, reporte)` -- un dict NUEVO (deepcopy),
    el `package` recibido nunca se modifica.

    Lanza `MigracionIdentidadError` (dejando `package` intacto) si:
    - `package.poi.codigo != codigo_anterior`;
    - `codigo_anterior == codigo_canonico` (no hay nada que migrar --
      se trata como error explícito, nunca como no-op silencioso: una
      llamada con ambos iguales normalmente indica un error de uso,
      y fallar fuerte es más seguro que adivinar la intención);
    - `codigo_canonico` ya está en uso por otra entidad del package
      (colisión -- situación ambigua);
    - `campos_poi_canonicos` incluye una clave fuera de
      `_CAMPOS_POI_CORREGIBLES` (nunca `codigo` -- para eso están los
      parámetros dedicados -- ni ningún campo que el contrato de POI
      no tenga) o un valor que no es `str`;
    - después de migrar, sigue quedando alguna referencia interna
      apuntando literalmente a `codigo_anterior` (salvaguarda
      defensiva, no debería poder ocurrir);
    - el package migrado deja de validar estructuralmente (con
      `poi_padre_codigo=codigo_canonico`) -- nunca se entrega un
      resultado peor que el original.
    """
    if not isinstance(codigo_anterior, str) or not codigo_anterior.strip():
        raise MigracionIdentidadError("codigo_anterior debe ser un string no vacío.")
    if not isinstance(codigo_canonico, str) or not codigo_canonico.strip():
        raise MigracionIdentidadError("codigo_canonico debe ser un string no vacío.")
    if codigo_anterior == codigo_canonico:
        raise MigracionIdentidadError(
            f"codigo_anterior y codigo_canonico son iguales ({codigo_anterior!r}) -- no hay nada que "
            "migrar; se rechaza en vez de aplicar un no-op silencioso."
        )
    if not isinstance(package, dict):
        raise MigracionIdentidadError("package debe ser un dict (poi_package ya parseado).")

    codigo_actual = _codigo_de(package.get("poi"))
    if codigo_actual != codigo_anterior:
        raise MigracionIdentidadError(
            f"package.poi.codigo es {codigo_actual!r}, no coincide con codigo_anterior {codigo_anterior!r} "
            "-- no se migra nada (podría ser el package equivocado)."
        )

    if codigo_canonico in _todos_los_codigos_entidad(package):
        raise MigracionIdentidadError(
            f"codigo_canonico {codigo_canonico!r} ya está en uso por otra entidad dentro de este mismo "
            "package -- situación ambigua, no se migra (evita colisión de codigo)."
        )

    if campos_poi_canonicos is not None:
        for campo, valor in campos_poi_canonicos.items():
            if campo not in _CAMPOS_POI_CORREGIBLES:
                raise MigracionIdentidadError(
                    f"campos_poi_canonicos incluye {campo!r}, que no es un campo corregible del POI "
                    f"(solo {_CAMPOS_POI_CORREGIBLES}; 'codigo' se corrige con codigo_anterior/codigo_canonico)."
                )
            if not isinstance(valor, str) or not valor.strip():
                raise MigracionIdentidadError(f"campos_poi_canonicos[{campo!r}] debe ser un string no vacío.")

    migrado = copy.deepcopy(package)
    reporte = ReporteMigracionIdentidad(codigo_anterior=codigo_anterior, codigo_canonico=codigo_canonico)

    migrado["poi"]["codigo"] = codigo_canonico
    reporte.poi_codigo_migrado = True

    for campo, valor_canonico in (campos_poi_canonicos or {}).items():
        valor_anterior = migrado["poi"].get(campo)
        if valor_anterior == valor_canonico:
            continue  # ya coincidía -- no es un cambio, no se reporta
        migrado["poi"][campo] = valor_canonico
        reporte.campos_poi_migrados.append(CampoPoiMigrado(
            campo=campo, valor_anterior=valor_anterior, valor_nuevo=valor_canonico,
        ))

    for coleccion, campo in _CAMPOS_REF_ENTIDAD:
        for objeto in migrado.get(coleccion) or []:
            if not isinstance(objeto, dict):
                continue
            if objeto.get(campo) == codigo_anterior:
                objeto[campo] = codigo_canonico
                reporte.referencias_migradas.append(ReferenciaMigrada(
                    coleccion=coleccion, codigo_propio=_codigo_de(objeto), campo=campo,
                    valor_anterior=codigo_anterior, valor_nuevo=codigo_canonico,
                ))

    # Salvaguarda: no debe quedar ninguna referencia sin migrar
    # apuntando todavía a codigo_anterior en los campos recorridos.
    for coleccion, campo in _CAMPOS_REF_ENTIDAD:
        for objeto in migrado.get(coleccion) or []:
            if isinstance(objeto, dict) and objeto.get(campo) == codigo_anterior:
                raise MigracionIdentidadError(
                    f"quedó una referencia sin migrar: {coleccion}[{_codigo_de(objeto)!r}].{campo} "
                    f"todavía apunta a {codigo_anterior!r} -- migración abortada, package original intacto."
                )

    # Salvaguarda: ninguna entidad del package puede seguir teniendo
    # codigo_anterior como su propio codigo (huérfano con nombre viejo).
    if codigo_anterior in _todos_los_codigos_entidad(migrado):
        raise MigracionIdentidadError(
            f"después de migrar, {codigo_anterior!r} sigue siendo el codigo de alguna entidad del "
            "package -- migración abortada, package original intacto."
        )

    # Salvaguarda final: el resultado debe seguir siendo un
    # poi_package válido, con la identidad del padre ya confirmada.
    problemas = validador.validar_poi_package(migrado, codigo_canonico)
    if validador.tiene_errores(problemas):
        detalle = "; ".join(str(p) for p in problemas if p.nivel == validador.NIVEL_ERROR)
        raise MigracionIdentidadError(
            f"el package migrado no valida estructuralmente ({detalle}) -- migración abortada, "
            "package original intacto."
        )

    return migrado, reporte
