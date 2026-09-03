"""Proveedor de Investigación por Etapas, real, conectado a Anthropic (M7.2A2).

Implementa `ProveedorEtapas` (`proveedor_etapas.py`) reutilizando la
infraestructura ya construida y validada por
`ProveedorInvestigacionAnthropic` (`proveedor_anthropic.py`): creación
de cliente (`_crear_cliente`), telemetría (`_construir_metricas`),
extracción de uso de tokens/búsqueda web, traducción de errores del
SDK a `ErrorProveedorAnthropic`. No se reescribe nada de eso -- esta
clase hereda de `ProveedorInvestigacionAnthropic` exclusivamente para
reusar esos métodos ya probados; no cambia ni sobrescribe
`investigar_entidad()` (que sigue intacta, ver M7.2A2).

ETAPA 1 (Investigación) hace DOS llamadas Structured Outputs más
chicas puertas adentro -- `ESQUEMA_ETAPA1A_ESTRUCTURA` y
`ESQUEMA_ETAPA1B_EPISTEMOLOGIA` -- porque el esquema completo de 13
colecciones no compila en la API real (ver
`poi_package/contrato_etapas.py` para el hallazgo empírico exacto).
Ambas usan la misma herramienta de búsqueda web que ya usa
`ProveedorInvestigacionAnthropic`. ETAPA 2 (Experiencia turística) es
una única llamada, sin búsqueda web, que recibe el conocimiento de
ETAPA 1 como contexto en el propio mensaje.
"""
import json
import time
import uuid
from datetime import datetime

import anthropic

from motor_investigacion.entidad import (
    RESULTADO_ERROR,
    RESULTADO_OK,
    ContextoEntidad,
    MetadatosProveedor,
    MetricasInvestigacion,
    ResultadoEtapaConocimiento,
    ResultadoEtapaExperiencia,
)
from motor_investigacion.poi_package.contrato_etapas import ESQUEMA_ETAPA1A_ESTRUCTURA, ESQUEMA_ETAPA1B_EPISTEMOLOGIA, ESQUEMA_ETAPA2_EXPERIENCIA
from motor_investigacion.prompts import PromptNoEncontradoError, cargar_prompt
from motor_investigacion.proveedor_anthropic import (
    FASE_ANTES_DE_LLAMAR,
    FASE_LLAMADA_HTTP,
    FASE_PARSEO_JSON,
    FASE_RESPUESTA_VACIA,
    FASE_VALIDACION_BUSQUEDA_WEB,
    MAX_TOKENS_RESPUESTA,
    MAX_USOS_BUSQUEDA_WEB,
    NOMBRE_HERRAMIENTA_BUSQUEDA_WEB,
    TIPO_HERRAMIENTA_BUSQUEDA_WEB,
    ErrorProveedorAnthropic,
    ProveedorInvestigacionAnthropic,
    _codigo_http,
    _extraer_uso_busqueda_web,
    _extraer_uso_tokens,
    _validar_sin_errores_de_busqueda_web,
)
from motor_investigacion.proveedor_etapas import ProveedorEtapas

NOMBRE_PROMPT_ETAPA1 = "PROMPT_ETAPA1_INVESTIGACION_v1.0.md"
NOMBRE_PROMPT_ETAPA2 = "PROMPT_ETAPA2_EXPERIENCIA_v1.0.md"

_INSTRUCCION_FORMATO_ETAPA1A = """

---

Formato de la respuesta (obligatorio): un objeto JSON con las claves "poi" (objeto), "obras", "elementos", "subelementos", "personas", "simbolos", "relaciones" (listas; pueden ser vacías). NO incluyas fuentes, evidencias, afirmaciones ni discrepancias en esta respuesta -- esas van en una llamada aparte."""

_INSTRUCCION_FORMATO_ETAPA1B = """

---

Formato de la respuesta (obligatorio): un objeto JSON con las claves "fuentes", "evidencias", "afirmaciones", "discrepancias" (listas; pueden ser vacías, salvo que no hayas podido respaldar ninguna afirmación). Respaldá con evidencia las afirmaciones que correspondan a la estructura, personas y símbolos que ya identificaste en la llamada anterior."""

_INSTRUCCION_FORMATO_ETAPA2 = """

---

Formato de la respuesta (obligatorio): un objeto JSON con las claves "contenidos" y "juegos_observacion" (listas; pueden ser vacías). Todo `entidad_ref`/`afirmaciones_ref` debe ser un `codigo` ya presente en el conocimiento de arriba -- nunca uno nuevo."""


class ProveedorAnthropicPorEtapas(ProveedorInvestigacionAnthropic, ProveedorEtapas):
    """Mismo `nombre`/`modelo` que `ProveedorInvestigacionAnthropic`
    (heredados): identifican al mismo proveedor subyacente, solo
    cambia qué método del contrato se usa."""

    def _prompt_etapa1(
        self, contexto: ContextoEntidad, instruccion_formato: str, *, estructura_previa: dict | None = None,
    ) -> str:
        try:
            prompt_base = cargar_prompt(NOMBRE_PROMPT_ETAPA1)
        except PromptNoEncontradoError as exc:
            raise ErrorProveedorAnthropic(str(exc)) from exc

        prompt = f"{prompt_base}\n\nNombre del POI: {contexto.nombre}"
        if contexto.poi_padre_codigo:
            # M7.4B: sin esto, ETAPA 1A no tiene ninguna forma de saber
            # que el POI contenedor ya existe en UBIGUIA -- confirmado
            # empíricamente en M7.4 (Bartolomé Mitre): mismo tipo de
            # input que Rufina Cambaceres (M7.3B, que coincidió con el
            # codigo real por inferencia propia del modelo, no por
            # ningún mecanismo del sistema), pero el modelo inventó un
            # codigo de POI nuevo en vez de reutilizar el real. Mismo
            # criterio de instrucción explícita que ya usa esta función
            # para reutilizar codigo entre llamadas (estructura_previa,
            # más abajo): nunca depender de que el modelo lo infiera
            # por su cuenta.
            prompt += (
                "\n\nIdentidad ya conocida del POI contenedor: el POI de esta investigación "
                f"YA EXISTE en UBIGUIA con codigo EXACTO \"{contexto.poi_padre_codigo}\". "
                "Usá ese mismo codigo, literal y sin modificarlo, como \"codigo\" del objeto \"poi\" "
                "en tu respuesta -- NUNCA inventes ni propongas un codigo nuevo para el POI. "
                "La entidad concreta que estás investigando se modela debajo de ese POI (como "
                "OBRA, o ELEMENTO/SUBELEMENTO si corresponde según la sección 3), nunca como un "
                "POI propio."
            )
        if estructura_previa is not None:
            # ETAPA 1B (epistemología): sin esto, esta llamada no ve
            # los `codigo` reales que generó ETAPA 1A en la llamada
            # anterior y termina inventando variantes ligeramente
            # distintas (ej. "elemento-x" en vez de "obra-x") --
            # confirmado empíricamente en la primera prueba real
            # (M7.2A2): ~la mitad de las afirmaciones apuntaban a un
            # entidad_ref que no existía en ninguna parte. Mismo
            # criterio que ETAPA 2 (sección 10: reutilizar códigos
            # exactos, nunca regenerarlos).
            estructura_json = json.dumps(estructura_previa, ensure_ascii=False, indent=2)
            prompt += (
                "\n\nEstructura/conocimiento reutilizable ya identificado en la llamada anterior "
                "(reutilizá estos codigo EXACTAMENTE en entidad_ref -- nunca inventes uno nuevo ni "
                "lo modifiques):\n"
                f"```json\n{estructura_json}\n```"
            )
        return f"{prompt}{instruccion_formato}"

    def _prompt_etapa2(self, contexto: ContextoEntidad, conocimiento: dict) -> str:
        try:
            prompt_base = cargar_prompt(NOMBRE_PROMPT_ETAPA2)
        except PromptNoEncontradoError as exc:
            raise ErrorProveedorAnthropic(str(exc)) from exc
        conocimiento_json = json.dumps(conocimiento, ensure_ascii=False, indent=2)
        return (
            f"{prompt_base}\n\nNombre del POI: {contexto.nombre}\n\n"
            "Conocimiento producido por ETAPA 1 (reutilizá estos codigo EXACTAMENTE):\n"
            f"```json\n{conocimiento_json}\n```"
            f"{_INSTRUCCION_FORMATO_ETAPA2}"
        )

    def _llamar_structured_output(
        self, *, prompt: str, esquema: dict, con_busqueda_web: bool, etiqueta_fase: str,
    ) -> tuple[dict, MetricasInvestigacion]:
        """Una única llamada `messages.create()` con Structured
        Outputs, con la misma traducción de errores/telemetría que usa
        `ProveedorInvestigacionAnthropic.investigar_entidad()`. Lanza
        `ErrorProveedorAnthropic` (con `.metricas` adjunta) ante
        cualquier fallo; devuelve `(datos_json, metricas)` en éxito."""
        id_intento = uuid.uuid4().hex
        inicio_monotonico = time.monotonic()
        iniciado_en = datetime.now().isoformat(timespec="seconds")

        def _metricas(resultado: str, llamadas: int, **kwargs) -> MetricasInvestigacion:
            return self._construir_metricas(
                id_intento=id_intento, iniciado_en=iniciado_en, inicio_monotonico=inicio_monotonico,
                resultado=resultado, llamadas=llamadas, **kwargs,
            )

        try:
            cliente = self._crear_cliente()
        except ErrorProveedorAnthropic as exc:
            exc.metricas = _metricas(RESULTADO_ERROR, 0, fase_error=FASE_ANTES_DE_LLAMAR, mensaje_error=str(exc))
            raise

        kwargs_llamada = dict(
            model=self.modelo,
            max_tokens=MAX_TOKENS_RESPUESTA,
            thinking={"type": "disabled"},
            output_config={"format": {"type": "json_schema", "schema": esquema}},
            messages=[{"role": "user", "content": prompt}],
        )
        if con_busqueda_web:
            kwargs_llamada["tools"] = [{
                "type": TIPO_HERRAMIENTA_BUSQUEDA_WEB, "name": NOMBRE_HERRAMIENTA_BUSQUEDA_WEB,
                "max_uses": MAX_USOS_BUSQUEDA_WEB,
            }]

        try:
            respuesta = cliente.messages.create(**kwargs_llamada)
        except anthropic.AuthenticationError as exc:
            error = ErrorProveedorAnthropic("La API Key de Anthropic no es válida (error de autenticación).")
            error.metricas = _metricas(RESULTADO_ERROR, 1, fase_error=FASE_LLAMADA_HTTP, codigo_error=_codigo_http(exc), mensaje_error=str(error))
            raise error from exc
        except anthropic.RateLimitError as exc:
            error = ErrorProveedorAnthropic("Se alcanzó el límite de uso de la API de Anthropic. Intentá de nuevo más tarde.")
            error.metricas = _metricas(RESULTADO_ERROR, 1, fase_error=FASE_LLAMADA_HTTP, codigo_error=_codigo_http(exc), mensaje_error=str(error))
            raise error from exc
        except anthropic.APITimeoutError as exc:
            error = ErrorProveedorAnthropic("La API de Anthropic no respondió a tiempo (timeout).")
            error.metricas = _metricas(RESULTADO_ERROR, 1, fase_error=FASE_LLAMADA_HTTP, codigo_error=_codigo_http(exc), mensaje_error=str(error))
            raise error from exc
        except anthropic.APIConnectionError as exc:
            error = ErrorProveedorAnthropic("No se pudo conectar con la API de Anthropic. Verificá la conexión a Internet.")
            error.metricas = _metricas(RESULTADO_ERROR, 1, fase_error=FASE_LLAMADA_HTTP, codigo_error=_codigo_http(exc), mensaje_error=str(error))
            raise error from exc
        except anthropic.APIStatusError as exc:
            error = ErrorProveedorAnthropic(f"La API de Anthropic devolvió un error HTTP ({exc.status_code}), fase {etiqueta_fase}.")
            error.metricas = _metricas(RESULTADO_ERROR, 1, fase_error=FASE_LLAMADA_HTTP, codigo_error=_codigo_http(exc), mensaje_error=str(error))
            raise error from exc
        except anthropic.APIError as exc:
            error = ErrorProveedorAnthropic(f"Error inesperado de la API de Anthropic ({etiqueta_fase}): {exc}")
            error.metricas = _metricas(RESULTADO_ERROR, 1, fase_error=FASE_LLAMADA_HTTP, codigo_error=_codigo_http(exc), mensaje_error=str(error))
            raise error from exc

        tokens = _extraer_uso_tokens(respuesta)
        busqueda_web = _extraer_uso_busqueda_web(respuesta)
        modelo_reportado = getattr(respuesta, "model", None) or self.modelo
        stop_reason = getattr(respuesta, "stop_reason", None)

        try:
            if con_busqueda_web:
                _validar_sin_errores_de_busqueda_web(respuesta)

            bloques_de_texto = [b.text for b in respuesta.content if getattr(b, "type", None) == "text"]
            texto_respuesta = bloques_de_texto[-1].strip() if bloques_de_texto else ""
            if not texto_respuesta:
                raise ErrorProveedorAnthropic(
                    f"La API de Anthropic devolvió una respuesta vacía (fase {etiqueta_fase}).", fase=FASE_RESPUESTA_VACIA
                )
            try:
                datos = json.loads(texto_respuesta)
            except json.JSONDecodeError as exc:
                raise ErrorProveedorAnthropic(
                    f"La respuesta de la API de Anthropic no es un JSON válido (fase {etiqueta_fase}).", fase=FASE_PARSEO_JSON
                ) from exc
        except ErrorProveedorAnthropic as exc:
            exc.metricas = _metricas(
                RESULTADO_ERROR, 1, fase_error=exc.fase or FASE_VALIDACION_BUSQUEDA_WEB, codigo_error=exc.codigo,
                mensaje_error=str(exc), tokens=tokens, busqueda_web=busqueda_web,
                modelo_reportado=modelo_reportado, stop_reason=stop_reason,
            )
            raise

        metricas = _metricas(
            RESULTADO_OK, 1, tokens=tokens, busqueda_web=busqueda_web,
            modelo_reportado=modelo_reportado, stop_reason=stop_reason,
        )
        return datos, metricas

    def investigar_conocimiento(self, contexto: ContextoEntidad) -> ResultadoEtapaConocimiento:
        prompt_1a = self._prompt_etapa1(contexto, _INSTRUCCION_FORMATO_ETAPA1A)
        datos_1a, metricas_1a = self._llamar_structured_output(
            prompt=prompt_1a, esquema=ESQUEMA_ETAPA1A_ESTRUCTURA, con_busqueda_web=True, etiqueta_fase="1A-estructura",
        )

        # Si la llamada 1B falla, la telemetría de la 1A (ya exitosa)
        # no debe perderse -- se adjunta junto con la de la falla, para
        # que quien orquesta (motor.py) pueda persistir ambas aunque
        # ETAPA 1 termine en error. `.metricas` pasa a ser una lista en
        # este caso (Motor ya sabe aceptar lista o valor único).
        try:
            prompt_1b = self._prompt_etapa1(contexto, _INSTRUCCION_FORMATO_ETAPA1B, estructura_previa=datos_1a)
            datos_1b, metricas_1b = self._llamar_structured_output(
                prompt=prompt_1b, esquema=ESQUEMA_ETAPA1B_EPISTEMOLOGIA, con_busqueda_web=True, etiqueta_fase="1B-epistemologia",
            )
        except ErrorProveedorAnthropic as exc:
            exc.metricas = [metricas_1a, exc.metricas] if exc.metricas is not None else [metricas_1a]
            raise

        conocimiento = {**datos_1a, **datos_1b}
        return ResultadoEtapaConocimiento(
            conocimiento=conocimiento,
            metadatos_proveedor=MetadatosProveedor(nombre=self.nombre, modelo=self.modelo),
            metricas=[metricas_1a, metricas_1b],
        )

    def crear_experiencia_turistica(self, contexto: ContextoEntidad, conocimiento: dict) -> ResultadoEtapaExperiencia:
        prompt = self._prompt_etapa2(contexto, conocimiento)
        datos, metricas = self._llamar_structured_output(
            prompt=prompt, esquema=ESQUEMA_ETAPA2_EXPERIENCIA, con_busqueda_web=False, etiqueta_fase="2-experiencia",
        )
        return ResultadoEtapaExperiencia(
            experiencia=datos,
            metadatos_proveedor=MetadatosProveedor(nombre=self.nombre, modelo=self.modelo),
            metricas=metricas,
        )
