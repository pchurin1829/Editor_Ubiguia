"""Cliente HTTP hacia la API POI_PACKAGE de UBIGUIA (M7.2B).

Capa dedicada y aislada: la UI nunca hace requests HTTP directamente
(sección 3 del incremento), y este módulo no se mezcla con
`proveedor_anthropic.py` -- son dos integraciones externas distintas
(Anthropic para investigar, UBIGUIA para persistir), cada una con su
propio archivo, su propia telemetría y su propio manejo de errores.

Endpoints reales inspeccionados en UBIGUIA antes de escribir este
archivo (`app/api/v1/routes/poi_packages.py`, `app/api/v1/routes/
admin.py`, `app/api/v1/schemas/poi_package.py`, `app/services/
poi_package_ingestion_service.py`, `tests/test_poi_package_ingestion.py`
-- commit `fbbb0304774baeabc01bbe3512bf3e38056d31b0`, rama `pablo-v1`):

    POST /api/v1/admin/login                    {email, password} -> {access_token, token_type, admin}
    POST /api/v1/internal/poi-packages/validate  POIPackage -> IngestionResult (SIEMPRE hace rollback)
    POST /api/v1/internal/poi-packages           POIPackage -> IngestionResult (persiste de verdad)

Ambos endpoints de POI_PACKAGE están protegidos por `get_current_admin`
(JWT, mismo mecanismo que `/admin`) -- no existe todavía un rol
editorial propio en UBIGUIA (deuda ya documentada ahí mismo); este
cliente reutiliza ese mecanismo tal cual, sin inventar uno nuevo.

Configuración (sección 4/5 del incremento, nunca hardcodeada ni en
Git): `UBIGUIA_API_URL`, `UBIGUIA_ADMIN_EMAIL`, `UBIGUIA_ADMIN_PASSWORD`
en `.env.local` (raíz del proyecto, excluido de git -- mismo archivo
que ya usa `ANTHROPIC_API_KEY`). Sin `.env.local`, `crear_cliente_desde_env()`
lanza `ErrorConfiguracionUbiguia` con un mensaje claro -- nunca pide
credenciales de forma interactiva ni las inventa.
"""
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from dotenv import load_dotenv

RUTA_LOGIN = "/api/v1/admin/login"
RUTA_VALIDATE = "/api/v1/internal/poi-packages/validate"
RUTA_INGEST = "/api/v1/internal/poi-packages"
RUTA_LISTAR_POIS = "/api/v1/internal/pois"
RUTA_PUBLICAR_POI = "/api/v1/internal/pois/{codigo}/publicar"
# Sección 1 del plan de cierre de producción (geodata/destino_ref):
# reutiliza el catálogo de ciudades real de UBIGUIA (taxonomía
# `destinos`, migración 0039) -- mismo router que ya usa el flujo de
# recorridos (`app/api/v1/routes/recorridos.py`, admin-only, mismo
# `get_current_admin`). No crea ningún endpoint nuevo en UBIGUIA.
RUTA_LISTAR_CIUDADES = "/api/v1/recorridos/admin/ciudades"

# Mismo patrón que proveedor_anthropic.py._cargar_env_local(), pero
# deliberadamente no importado desde ahí (sección 3: no mezclar esta
# responsabilidad con el proveedor de Anthropic) -- 3 líneas, duplicarlas
# es más simple que introducir un módulo compartido para tan poco código.
_RUTA_ENV_LOCAL = Path(__file__).resolve().parents[2] / ".env.local"


def _cargar_env_local() -> None:
    load_dotenv(_RUTA_ENV_LOCAL, override=False)


class ErrorConfiguracionUbiguia(Exception):
    """Falta configuración necesaria (`UBIGUIA_API_URL`/`UBIGUIA_ADMIN_EMAIL`/
    `UBIGUIA_ADMIN_PASSWORD`) -- nunca se inventa un valor por defecto
    para credenciales, ni se piden de forma interactiva."""


class ErrorClienteUbiguia(Exception):
    """Error de comunicación con UBIGUIA -- transporte, autenticación,
    o HTTP inesperado (4xx/5xx que no sea el propio `IngestionResult`
    con `success: false`, que NO es un error HTTP, ver `ResultadoIngesta`).
    `.resultado` queda en None salvo que el backend haya alcanzado a
    devolver un `IngestionResult` con errores estructurados incluso en
    un código de estado no-200 -- hoy el backend real siempre responde
    200 para `IngestionResult`, así que en la práctica esto no ocurre
    todavía, pero el cliente no lo asume."""

    def __init__(self, mensaje: str, *, resultado: "ResultadoIngesta | None" = None, status_code: int | None = None):
        super().__init__(mensaje)
        self.resultado = resultado
        self.status_code = status_code


@dataclass
class ErrorIngesta:
    """Espejo de `IngestionError` (`app/api/v1/schemas/poi_package.py`
    en UBIGUIA): `path`/`code`/`message` se conservan siempre, tal
    cual los mandó el backend, para diagnóstico (sección 10 del
    incremento) -- `mensaje_legible()` es la traducción humana, nunca
    reemplaza a los tres campos técnicos."""

    path: str
    code: str
    message: str

    def mensaje_legible(self) -> str:
        return _traducir_error(self)


# Traducciones de los códigos de error reales del backend
# (poi_package_ingestion_service.py) a mensajes comprensibles para el
# editor humano (sección 10). Cuando el `message` real trae el valor
# entre comillas simples al principio (patrón usado consistentemente
# por el backend: "'X' no existe en...", "codigo 'X' no existe...",
# "codigo 'X' ya existe con...", "'columna' de 'X' no puede
# cambiar..."), se interpola en la plantilla -- si no se puede
# extraer, la plantilla genérica igual queda clara, y el detalle
# técnico completo (`path`/`code`/`message`) sigue disponible aparte.
_PRIMER_VALOR_ENTRE_COMILLAS = re.compile(r"'([^']+)'")

_PLANTILLAS_ERROR = {
    "UNKNOWN_CATALOG_CODE": "UBIGUIA todavía no reconoce el tipo {valor}.",
    "CLAIM_WITHOUT_EVIDENCE": "Hay una afirmación sin evidencia.",
    "UNKNOWN_REFERENCE": "Hace referencia a un elemento ({valor}) que no existe en UBIGUIA.",
    "IMMUTABLE_STRUCTURE_CONFLICT": "Este elemento ya existe en UBIGUIA con datos estructurales distintos (no se puede cambiar por este medio).",
    "CODIGO_CONFLICT": "El código {valor} ya existe en UBIGUIA con otro tipo de entidad.",
    "DUPLICATE_CODIGO": "Hay un código duplicado dentro del package.",
    "STRUCTURAL_CONSTRAINT_VIOLATION": "El package viola una restricción estructural (por ejemplo, más de un contenido principal para el mismo elemento).",
    "MISSING_FIELD": "Falta un campo obligatorio.",
    "INVALID_TYPE": "Un campo tiene un tipo de dato inválido.",
}


def _traducir_error(error: ErrorIngesta) -> str:
    plantilla = _PLANTILLAS_ERROR.get(error.code)
    if plantilla is None:
        return f"UBIGUIA rechazó este dato ({error.code})."
    coincidencia = _PRIMER_VALOR_ENTRE_COMILLAS.search(error.message)
    valor = coincidencia.group(1) if coincidencia else "desconocido"
    return plantilla.format(valor=valor)


@dataclass
class PoiResumen:
    """Espejo de `PoiResumen` (`app/api/v1/schemas/poi_listing.py` en
    UBIGUIA) -- fila mínima para que un editor humano elija un POI
    padre real (M7.4B) sin conocer su `codigo` de antemano."""

    codigo: str
    nombre: str
    tipo: str

    @classmethod
    def desde_json(cls, datos: dict) -> "PoiResumen":
        return cls(codigo=datos["codigo"], nombre=datos["nombre"], tipo=datos["tipo"])


@dataclass
class CiudadResumen:
    """Espejo de `CiudadResponse` (`app/api/v1/schemas/recorridos.py`
    en UBIGUIA) -- fila mínima para que un editor humano elija el
    `destino_ref` real de un POI sin conocer su `codigo` de antemano
    (mismo criterio que `PoiResumen`/M7.4B para el POI padre)."""

    codigo: str
    nombre: str

    @classmethod
    def desde_json(cls, datos: dict) -> "CiudadResumen":
        return cls(codigo=datos["codigo"], nombre=datos["nombre"])


@dataclass
class ResultadoIngesta:
    """Espejo de `IngestionResult` (`app/api/v1/schemas/poi_package.py`).
    `success=False` con `errors` no vacío es un resultado NORMAL
    (HTTP 200) -- el package fue rechazado por una razón de negocio,
    no hubo ningún problema de transporte."""

    success: bool
    poi_codigo: str | None
    created: int
    updated: int
    reused: int
    created_by_type: dict = field(default_factory=dict)
    updated_by_type: dict = field(default_factory=dict)
    reused_by_type: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)  # list[ErrorIngesta]

    @classmethod
    def desde_json(cls, datos: dict) -> "ResultadoIngesta":
        return cls(
            success=datos["success"],
            poi_codigo=datos.get("poi_codigo"),
            created=datos.get("created", 0),
            updated=datos.get("updated", 0),
            reused=datos.get("reused", 0),
            created_by_type=datos.get("created_by_type") or {},
            updated_by_type=datos.get("updated_by_type") or {},
            reused_by_type=datos.get("reused_by_type") or {},
            warnings=list(datos.get("warnings") or []),
            errors=[ErrorIngesta(**e) for e in (datos.get("errors") or [])],
        )


@dataclass
class ResultadoPublicacion:
    """Espejo de `PublicacionResult` (OCT-3C) del backend UBIGUIA
    (`POST /api/v1/internal/pois/{codigo}/publicar`).

    Deliberadamente NO reutiliza `ResultadoIngesta`: son dos respuestas
    distintas (ingesta = crear/actualizar borradores; publicación =
    pasar el árbol completo a publicado). Confundirlas rompería los
    mensajes de la UI."""

    poi_codigo: str
    ya_estaba_publicado: bool = False
    entidades_publicadas_por_tipo: dict = field(default_factory=dict)
    contenidos_publicados: int = 0
    juegos_publicados: int = 0

    @classmethod
    def desde_json(cls, datos: dict) -> "ResultadoPublicacion":
        try:
            return cls(
                poi_codigo=datos["poi_codigo"],
                ya_estaba_publicado=bool(datos.get("ya_estaba_publicado", False)),
                entidades_publicadas_por_tipo=dict(datos.get("entidades_publicadas_por_tipo") or {}),
                contenidos_publicados=int(datos.get("contenidos_publicados", 0)),
                juegos_publicados=int(datos.get("juegos_publicados", 0)),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ErrorClienteUbiguia(
                "UBIGUIA devolvió una respuesta de publicación inesperada (faltan campos de PublicacionResult)."
            ) from exc


class UbiguiaApiClient:
    """Cliente HTTP síncrono (mismo estilo que `anthropic.Anthropic()`
    en `proveedor_anthropic.py`: llamadas bloqueantes, pensadas para
    correr en el hilo de trabajo en segundo plano de la UI, nunca en
    el hilo principal de Tkinter).

    No persiste el token entre ejecuciones del Editor -- se loguea una
    vez por instancia de `UbiguiaApiClient` (la primera vez que hace
    falta) y reintenta el login una única vez si el token vence a
    mitad de sesión (401)."""

    def __init__(self, base_url: str, email: str, password: str, timeout: float = 60.0):
        self._base_url = base_url.rstrip("/")
        self._email = email
        self._password = password
        self._timeout = timeout
        self._token: str | None = None

    def _login(self) -> str:
        try:
            respuesta = httpx.post(
                f"{self._base_url}{RUTA_LOGIN}",
                json={"email": self._email, "password": self._password},
                timeout=self._timeout,
            )
        except httpx.RequestError as exc:
            raise ErrorClienteUbiguia(f"No se pudo conectar con UBIGUIA en {self._base_url}: {exc}") from exc

        if respuesta.status_code == 401:
            raise ErrorClienteUbiguia("UBIGUIA rechazó las credenciales de administrador configuradas.", status_code=401)
        if respuesta.status_code >= 400:
            raise ErrorClienteUbiguia(
                f"UBIGUIA no pudo autenticar (HTTP {respuesta.status_code}).", status_code=respuesta.status_code
            )
        return respuesta.json()["access_token"]

    def _enviar(self, ruta: str, payload: dict) -> httpx.Response:
        try:
            return httpx.post(
                f"{self._base_url}{ruta}",
                content=json.dumps(payload, ensure_ascii=False),
                headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"},
                timeout=self._timeout,
            )
        except httpx.RequestError as exc:
            raise ErrorClienteUbiguia(f"No se pudo conectar con UBIGUIA en {self._base_url}: {exc}") from exc

    def _post(self, ruta: str, payload: dict) -> ResultadoIngesta:
        if self._token is None:
            self._token = self._login()

        respuesta = self._enviar(ruta, payload)
        if respuesta.status_code == 401:
            # El token pudo haber vencido a mitad de sesión -- un
            # único reintento con un login nuevo, nunca un bucle.
            self._token = self._login()
            respuesta = self._enviar(ruta, payload)

        if respuesta.status_code == 401:
            raise ErrorClienteUbiguia("UBIGUIA rechazó las credenciales tras reintentar el login.", status_code=401)
        if respuesta.status_code >= 500:
            raise ErrorClienteUbiguia(f"UBIGUIA no está disponible (HTTP {respuesta.status_code}).", status_code=respuesta.status_code)
        if respuesta.status_code >= 400:
            raise ErrorClienteUbiguia(
                f"UBIGUIA rechazó la solicitud (HTTP {respuesta.status_code}): {respuesta.text[:300]}",
                status_code=respuesta.status_code,
            )
        return ResultadoIngesta.desde_json(respuesta.json())

    def _obtener(self, ruta: str, params: dict | None = None) -> httpx.Response:
        try:
            return httpx.get(
                f"{self._base_url}{ruta}",
                params=params,
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=self._timeout,
            )
        except httpx.RequestError as exc:
            raise ErrorClienteUbiguia(f"No se pudo conectar con UBIGUIA en {self._base_url}: {exc}") from exc

    def _get(self, ruta: str, params: dict | None = None) -> list | dict:
        if self._token is None:
            self._token = self._login()

        respuesta = self._obtener(ruta, params)
        if respuesta.status_code == 401:
            # Mismo criterio que _post(): un único reintento con login nuevo.
            self._token = self._login()
            respuesta = self._obtener(ruta, params)

        if respuesta.status_code == 401:
            raise ErrorClienteUbiguia("UBIGUIA rechazó las credenciales tras reintentar el login.", status_code=401)
        if respuesta.status_code >= 500:
            raise ErrorClienteUbiguia(f"UBIGUIA no está disponible (HTTP {respuesta.status_code}).", status_code=respuesta.status_code)
        if respuesta.status_code >= 400:
            raise ErrorClienteUbiguia(
                f"UBIGUIA rechazó la solicitud (HTTP {respuesta.status_code}): {respuesta.text[:300]}",
                status_code=respuesta.status_code,
            )
        return respuesta.json()

    def _enviar_publicacion(self, ruta: str) -> httpx.Response:
        # OCT-3C: la publicación no envía POI_PACKAGE -- solo el código
        # en la URL. Nunca se serializa ni se transmite el package acá.
        try:
            return httpx.post(
                f"{self._base_url}{ruta}",
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=self._timeout,
            )
        except httpx.RequestError as exc:
            raise ErrorClienteUbiguia(f"No se pudo conectar con UBIGUIA en {self._base_url}: {exc}") from exc

    def listar_pois(self, q: str | None = None) -> list[PoiResumen]:
        """`GET /internal/pois` -- lista los POIs ya existentes en
        UBIGUIA (opcionalmente filtrados por `q`, substring de
        `nombre`), para poblar un selector de POI padre (M7.4B: elegir
        un POI existente en vez de tipear su `codigo` a ciegas). Solo
        lectura, nunca modifica nada."""
        datos = self._get(RUTA_LISTAR_POIS, params={"q": q} if q else None)
        return [PoiResumen.desde_json(d) for d in datos]

    def listar_ciudades(self) -> list[CiudadResumen]:
        """`GET /recorridos/admin/ciudades` -- catálogo real de
        ciudades/destinos de UBIGUIA, para poblar el selector de
        `destino_ref` de un POI (sección 1 del plan de cierre). Solo
        lectura, nunca modifica nada."""
        datos = self._get(RUTA_LISTAR_CIUDADES)
        return [CiudadResumen.desde_json(d) for d in datos]

    def validar_poi_package(self, package: dict) -> ResultadoIngesta:
        """`POST /internal/poi-packages/validate` -- el backend
        ejecuta la resolución completa pero SIEMPRE revierte; nunca
        persiste nada, sin importar el resultado (sección 6 del
        incremento)."""
        return self._post(RUTA_VALIDATE, package)

    def guardar_poi_package(self, package: dict) -> ResultadoIngesta:
        """`POST /internal/poi-packages` -- persiste de verdad, en una
        única transacción, con rollback completo ante cualquier error
        (sección 7 del incremento)."""
        return self._post(RUTA_INGEST, package)

    def publicar_poi(self, codigo: str) -> ResultadoPublicacion:
        """`POST /internal/pois/{codigo}/publicar` (OCT-3C) -- publica
        el árbol completo del POI en una única transacción idempotente
        (obras, elementos, subelementos, contenidos, juegos y SABER_MAS
        relacionados). No envía POI_PACKAGE: solo el `codigo` en la URL.

        Reutiliza login + reintento único ante 401 como `_post`/`_get`.
        `codigo` vacío se rechaza localmente (no se llama a la red).
        Devuelve `ResultadoPublicacion` -- nunca `ResultadoIngesta`."""
        codigo_limpio = (codigo or "").strip()
        if not codigo_limpio:
            raise ErrorClienteUbiguia("No se puede publicar: falta el código del POI confirmado por UBIGUIA.")
        from urllib.parse import quote

        ruta = RUTA_PUBLICAR_POI.format(codigo=quote(codigo_limpio, safe=""))

        if self._token is None:
            self._token = self._login()

        respuesta = self._enviar_publicacion(ruta)
        if respuesta.status_code == 401:
            # Mismo criterio que _post(): un único reintento con login nuevo.
            self._token = self._login()
            respuesta = self._enviar_publicacion(ruta)

        if respuesta.status_code == 401:
            raise ErrorClienteUbiguia("UBIGUIA rechazó las credenciales tras reintentar el login.", status_code=401)
        if respuesta.status_code == 404:
            raise ErrorClienteUbiguia(
                f"UBIGUIA no encontró el POI '{codigo_limpio}' (HTTP 404): "
                "verifique que el guardado haya sido exitoso.",
                status_code=404,
            )
        if respuesta.status_code == 409:
            raise ErrorClienteUbiguia(
                f"UBIGUIA rechazó publicar el POI '{codigo_limpio}': está archivado (HTTP 409).",
                status_code=409,
            )
        if respuesta.status_code >= 500:
            raise ErrorClienteUbiguia(f"UBIGUIA no está disponible (HTTP {respuesta.status_code}).", status_code=respuesta.status_code)
        if respuesta.status_code >= 400:
            raise ErrorClienteUbiguia(
                f"UBIGUIA rechazó la publicación (HTTP {respuesta.status_code}): {respuesta.text[:300]}",
                status_code=respuesta.status_code,
            )
        try:
            datos = respuesta.json()
        except ValueError as exc:
            raise ErrorClienteUbiguia("UBIGUIA devolvió una respuesta de publicación no válida (no es JSON).") from exc
        if not isinstance(datos, dict):
            raise ErrorClienteUbiguia("UBIGUIA devolvió una respuesta de publicación inesperada.")
        return ResultadoPublicacion.desde_json(datos)


def crear_cliente_desde_env() -> UbiguiaApiClient:
    """Construye un `UbiguiaApiClient` leyendo `UBIGUIA_API_URL` /
    `UBIGUIA_ADMIN_EMAIL` / `UBIGUIA_ADMIN_PASSWORD` de `.env.local`
    (o del entorno del proceso, que tiene prioridad). Lanza
    `ErrorConfiguracionUbiguia` con un mensaje claro si falta alguna --
    nunca hardcodea una URL productiva ni inventa credenciales."""
    _cargar_env_local()

    base_url = os.environ.get("UBIGUIA_API_URL")
    email = os.environ.get("UBIGUIA_ADMIN_EMAIL")
    password = os.environ.get("UBIGUIA_ADMIN_PASSWORD")

    faltantes = [
        nombre for nombre, valor in (
            ("UBIGUIA_API_URL", base_url), ("UBIGUIA_ADMIN_EMAIL", email), ("UBIGUIA_ADMIN_PASSWORD", password),
        ) if not valor
    ]
    if faltantes:
        raise ErrorConfiguracionUbiguia(
            "Falta configurar " + ", ".join(faltantes) + " en .env.local (raíz del proyecto) "
            "para conectar con UBIGUIA."
        )

    return UbiguiaApiClient(base_url=base_url, email=email, password=password)
