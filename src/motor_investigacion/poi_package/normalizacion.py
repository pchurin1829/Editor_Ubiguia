"""Normalización centralizada de `codigo` para POI_PACKAGE (M7.2A).

Punto único de generación/normalización de códigos en todo el Editor:
ningún otro módulo debe implementar su propia variante de "sacar
acentos y poner guiones" (M7.2A sección 5: "NO dispersar generación de
código por múltiples archivos").

El Research Agent puede proponer códigos semánticos (`persona-
sarmiento`, `elemento-condor-sarmiento`), pero nunca son definitivos
hasta pasar por `normalizar_codigo()`: este módulo los vuelve estables,
legibles, sin acentos, sin espacios, no dependientes de ningún ID
numérico, y dentro del límite real de la columna `codigo` en UBIGUIA
(`String(150)`, M7.1B). La comprobación de que un código ya EXISTE en
UBIGUIA (reutilización real) es responsabilidad de M7.2B, no de este
módulo -- acá solo se evitan colisiones DENTRO de un mismo
POI_PACKAGE (`hacer_codigos_unicos`).
"""
import re
import unicodedata

LONGITUD_MAXIMA_CODIGO = 150  # espejo de `codigo` String(150) en UBIGUIA (M7.1B)

_CARACTERES_NO_VALIDOS = re.compile(r"[^a-z0-9]+")
_GUIONES_REPETIDOS = re.compile(r"-{2,}")


class CodigoVacioError(ValueError):
    """El texto de entrada no produjo ningún carácter alfanumérico
    normalizable -- `normalizar_codigo()` nunca devuelve cadena vacía
    en silencio."""


def normalizar_codigo(texto: str) -> str:
    """Convierte cualquier texto propuesto (por Claude o por el editor)
    en un `codigo` estable: minúsculas, sin acentos ni diacríticos, solo
    `[a-z0-9-]`, sin guiones repetidos ni en los extremos, truncado a
    `LONGITUD_MAXIMA_CODIGO`. Determinista: el mismo texto de entrada
    siempre produce el mismo código de salida.

    Lanza `CodigoVacioError` si no queda ningún carácter normalizable
    (por ejemplo, un texto compuesto solo de símbolos) -- nunca inventa
    un código de relleno."""
    sin_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    minusculas = sin_acentos.lower()
    con_guiones = _CARACTERES_NO_VALIDOS.sub("-", minusculas)
    colapsado = _GUIONES_REPETIDOS.sub("-", con_guiones).strip("-")

    if not colapsado:
        raise CodigoVacioError(f"El texto {texto!r} no produce ningún código normalizable.")

    if len(colapsado) > LONGITUD_MAXIMA_CODIGO:
        colapsado = colapsado[:LONGITUD_MAXIMA_CODIGO].rstrip("-")

    return colapsado


def hacer_codigo_unico(codigo: str, ya_usados: set[str]) -> str:
    """Si `codigo` ya está en `ya_usados`, le agrega un sufijo `-2`,
    `-3`, ... hasta encontrar uno libre, respetando
    `LONGITUD_MAXIMA_CODIGO`. No modifica `ya_usados`: quien llama debe
    agregar el resultado si va a seguir generando códigos en la misma
    tanda."""
    if codigo not in ya_usados:
        return codigo

    intento = 2
    while True:
        sufijo = f"-{intento}"
        base = codigo[: LONGITUD_MAXIMA_CODIGO - len(sufijo)]
        candidato = f"{base}{sufijo}"
        if candidato not in ya_usados:
            return candidato
        intento += 1
