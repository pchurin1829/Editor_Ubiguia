"""Etiquetas descriptivas para listados y desplegables (VIS-04).

Los códigos internos siguen siendo los identificadores (nunca se
modifican); acá solo se arma el texto que ve el operador, con el código
en segundo plano.
"""

# Tipos de entidad a los que el contrato permite asociar una imagen
# (`imagenes[].entidad_ref` se resuelve contra cualquier entidad del
# espacio de nombres compartido: POI + COLECCIONES_ENTIDAD, verificado en
# `poi_package_ingestion_service._resolver_entidad_ref` de UBIGUIA).
# Orden de presentación: lo más habitual primero, relaciones al final.
TIPOS_ENTIDAD = (
    ("poi", "POI"), ("obras", "Obra"), ("elementos", "Elemento"), ("subelementos", "Subelemento"),
    ("personas", "Persona"), ("simbolos", "Símbolo"), ("historias", "Historia"),
    ("acontecimientos", "Acontecimiento"), ("relaciones", "Relación"),
)
TIPO_CONTENIDO = {"PRINCIPAL": "Principal", "SABER_MAS": "Saber más"}
IDIOMAS = (("es", "Español"), ("en", "Inglés"), ("pt", "Portugués"))
NOMBRE_IDIOMA = dict(IDIOMAS)


def _texto_es(valor) -> str:
    if isinstance(valor, dict):
        return valor.get("es") or next((v for v in valor.values() if v), "") or ""
    return valor or ""


def recortar(texto: str, largo: int = 60) -> str:
    texto = " ".join((texto or "").split())
    return texto if len(texto) <= largo else texto[: largo - 1] + "…"


def nombre_entidad(objeto: dict, coleccion: str) -> str:
    if coleccion == "relaciones":
        return f"{objeto.get('origen_ref', '?')} → {objeto.get('destino_ref', '?')} ({objeto.get('tipo', '')})"
    for campo in ("nombre", "titulo"):
        valor = _texto_es(objeto.get(campo))
        if valor:
            return valor
    return objeto.get("codigo") or "(sin nombre)"


def entidades(paquete: dict | None) -> list[dict]:
    """[{codigo, coleccion, tipo, nombre, etiqueta}] de todas las
    entidades referenciables, en orden de presentación."""
    if not paquete:
        return []
    resultado = []
    for coleccion, tipo in TIPOS_ENTIDAD:
        objetos = [paquete.get("poi")] if coleccion == "poi" else (paquete.get(coleccion) or [])
        for objeto in objetos:
            if not isinstance(objeto, dict) or not objeto.get("codigo"):
                continue
            nombre = nombre_entidad(objeto, coleccion)
            resultado.append({
                "codigo": objeto["codigo"], "coleccion": coleccion, "tipo": tipo, "nombre": nombre,
                "etiqueta": f"{tipo}: {recortar(nombre, 70)}",
            })
    return resultado


def nombres_por_codigo(paquete: dict | None) -> dict:
    return {e["codigo"]: e["nombre"] for e in entidades(paquete)}


def etiqueta_contenido(contenido: dict, nombres: dict) -> str:
    """"Título (Principal) — Entidad". Si no hay título, el comienzo
    del texto en español."""
    titulo = _texto_es(contenido.get("titulo")) or recortar(_texto_es(contenido.get("texto")), 45)
    tipo = TIPO_CONTENIDO.get(contenido.get("tipo"), contenido.get("tipo") or "")
    entidad = nombres.get(contenido.get("entidad_ref"), contenido.get("entidad_ref") or "")
    return f"{recortar(titulo, 55)} ({tipo}) — {recortar(entidad, 40)}"
