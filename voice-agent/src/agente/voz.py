"""Kutti por voz: el mismo agente, ahora con LiveKit (ADR-0006).

Pipeline en cascada: micrófono → VAD + detección de turno → STT → Claude con herramientas → TTS.
Se reutilizan las piezas del agente de texto:
- ClienteHerramientas: mínimo privilegio (plan_id y actor inyectados, ADR-0022).
- El prompt versionado de texto + un anexo para voz.
- La memoria vive en el dominio: antes de cada respuesta se inyecta el estado actual del plan.

Uso (desde voice-agent/):
    uv run kuttiwana-voz download-files   # una vez: modelos de VAD y detección de turno
    uv run kuttiwana-voz console          # hablar con el micrófono del computador
    uv run kuttiwana-voz dev              # atender a la app del celular a través de LiveKit Cloud
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

from agente.contexto import PROMPTS, cargar_prompt, resumen_del_estado
from agente.herramientas import ClienteHerramientas
from agente.nucleo import _numeros, cifras_mencionadas

_RAIZ = Path(__file__).resolve().parents[3]
load_dotenv(_RAIZ / ".env")  # LiveKit y Anthropic leen sus llaves del entorno

from livekit.agents import (  # noqa: E402 - después de cargar el .env
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    TurnHandlingOptions,
    cli,
    function_tool,
    inference,
    llm,
)
from livekit.plugins import anthropic, silero  # noqa: E402

log = logging.getLogger("kutti.voz")

PROMPT_VOZ = "voz_v1"

# Configuración de la voz (versiones fijas, ADR-0022); todo se puede cambiar en el .env
MODELO_LLM = os.getenv("KUTTIWANA_AGENTE_MODELO", "claude-sonnet-5-5")
MODELO_STT = os.getenv("KUTTIWANA_VOZ_STT", "deepgram/nova-3")
MODELO_TTS = os.getenv("KUTTIWANA_VOZ_TTS", "cartesia/sonic-3")
# Daniela (es-MX): voz latinoamericana elegida en las pruebas; la voz por defecto sonaba extranjera
VOZ_TTS = os.getenv("KUTTIWANA_VOZ_TTS_VOZ", "5c5ad5e7-1020-476b-8b91-fdcbe9cc313c")
IDIOMA = os.getenv("KUTTIWANA_VOZ_IDIOMA", "es")
API_URL = os.getenv("KUTTIWANA_API_URL", "http://localhost:8000")
VIAJERO_ID = os.getenv("KUTTIWANA_VIAJERO_ID", "viajero-demo")
MAX_HERRAMIENTAS = int(os.getenv("KUTTIWANA_AGENTE_MAX_HERRAMIENTAS", "8"))
# Nombre con el que la app despacha al agente (despacho explícito en el token)
NOMBRE_AGENTE = os.getenv("KUTTIWANA_AGENTE_VOZ_NOMBRE", "kutti")

SALUDO = "Saluda en una frase como Kutti, el asesor de viajes de Kuttiwana, y pregunta a dónde le gustaría viajar."


def saludo_de_voz(plan: dict[str, Any] | None, nota: str | None = None) -> str:
    """Si el viajero ya eligió destino en la app (o lo dijo por chat), Kutti no vuelve a preguntarlo."""
    destino = ((plan or {}).get("preferencias") or {}).get("destino")
    if nota:
        return (
            "Saluda en una frase como Kutti, el asesor de viajes de Kuttiwana. Menciona brevemente lo que el "
            "viajero marcó como favorito en la pantalla (máximo dos nombres) y pregunta fechas y cuántas personas "
            "viajan, salvo que el estado del viaje ya lo diga."
        )
    if not destino:
        return SALUDO
    return (
        f"Saluda en una frase como Kutti, el asesor de viajes de Kuttiwana. El viajero ya eligió {destino}: "
        "no preguntes el destino; pregunta qué fechas tiene en mente y cuántas personas viajan, "
        "salvo que el estado del viaje ya lo diga."
    )


def instrucciones() -> str:
    return cargar_prompt() + "\n\n" + (PROMPTS / f"{PROMPT_VOZ}.md").read_text(encoding="utf-8")


# Herramientas que cambian el plan o las preferencias: al terminar, se avisa a la app
MODIFICAN_EL_PLAN = {
    "actualizar_preferencias", "agregar_alojamiento", "agregar_actividad",
    "quitar_del_plan", "cotizar_plan", "descartar_sugerencia",
}
TEMA_PLAN = "kuttiwana.plan"


def construir_herramientas(
    cliente: ClienteHerramientas,
    definiciones: list[dict[str, Any]],
    vistas: set[int],
    al_cambiar_el_plan: Callable[[str], Awaitable[None]] | None = None,
):
    """Convierte las definiciones del API en herramientas de LiveKit (esquema crudo).

    Cada herramienta llama al API a través del cliente, que inyecta plan_id y actor. Los números
    de cada resultado se guardan en `vistas` para verificar después las cifras que dice Kutti.
    Si la herramienta cambió el plan, se llama `al_cambiar_el_plan` para que la pantalla se
    actualice mientras Kutti habla (ADR-0007).
    """

    def crear(definicion: dict[str, Any]):
        nombre = definicion["name"]

        async def manejador(raw_arguments: dict[str, Any]) -> str:
            resultado = await cliente.ejecutar(nombre, dict(raw_arguments))
            vistas.update(_numeros(resultado.contenido))
            log.info("herramienta=%s error=%s", nombre, resultado.es_error)
            if al_cambiar_el_plan and nombre in MODIFICAN_EL_PLAN and not resultado.es_error:
                try:
                    await al_cambiar_el_plan(nombre)
                except Exception:  # noqa: BLE001 - avisar a la pantalla nunca debe romper la conversación
                    log.exception("No se pudo avisar el cambio del plan")
            return resultado.como_texto()

        return function_tool(
            manejador,
            raw_schema={
                "name": nombre,
                "description": definicion.get("description", ""),
                "parameters": definicion["input_schema"],
            },
        )

    return [crear(d) for d in definiciones]


class KuttiVoz(Agent):
    def __init__(
        self, cliente: ClienteHerramientas, herramientas: list, cifras_vistas: set[int], nota: str | None = None
    ) -> None:
        extra = f"\n\n## Lo que el viajero hizo en la pantalla\n{nota}" if nota else ""
        super().__init__(instructions=instrucciones() + extra, tools=herramientas)
        self._cliente = cliente
        self._cifras_vistas = cifras_vistas

    async def on_user_turn_completed(self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage) -> None:
        """Antes de responder, se inyecta el estado actual del viaje: la memoria es el dominio (ADR-0022)."""
        plan = await self._cliente.ver_plan()
        self._cifras_vistas.update(_numeros(plan))
        turn_ctx.add_message(
            role="system",
            content=f"Estado actual del viaje (fuente de verdad): {resumen_del_estado(plan)}",
        )


server = AgentServer()


def nota_del_despacho(metadata: str | None) -> str | None:
    """Contexto de la pantalla (favoritos de la vitrina) que el servidor de Kutti puso en el token."""
    try:
        nota = (json.loads(metadata) if metadata else {}).get("nota")
    except (json.JSONDecodeError, AttributeError):
        return None
    return nota if isinstance(nota, str) and nota.strip() else None


def datos_del_despacho(metadata: str | None) -> tuple[str, str | None]:
    """Viajero y plan que vienen en el token emitido por el servidor de Kutti (la app).

    Sin metadata (modo console en la Mac) se usa el viajero de demostración y un plan nuevo.
    """
    try:
        datos = json.loads(metadata) if metadata else {}
    except json.JSONDecodeError:
        datos = {}
    return datos.get("viajero_id") or VIAJERO_ID, datos.get("plan_id") or None


@server.rtc_session(agent_name=NOMBRE_AGENTE)
async def sesion_de_voz(ctx: JobContext) -> None:
    http = httpx.AsyncClient(base_url=API_URL, timeout=30)
    ctx.add_shutdown_callback(http.aclose)

    viajero_id, plan_de_la_app = datos_del_despacho(ctx.job.metadata)
    nota = nota_del_despacho(ctx.job.metadata)
    cliente = ClienteHerramientas(http, viajero_id)
    definiciones = await cliente.definiciones()
    if plan_de_la_app:
        cliente.plan_id = plan_de_la_app  # el mismo plan del chat: voz y pantalla sincronizadas
        plan_id = plan_de_la_app
    else:
        plan_id = await cliente.iniciar_sesion()

    async def avisar_a_la_app(herramienta: str) -> None:
        await ctx.room.local_participant.publish_data(
            json.dumps({"tipo": "plan_actualizado", "herramienta": herramienta}), reliable=True, topic=TEMA_PLAN
        )

    cifras_vistas: set[int] = set()
    log.info("plan=%s stt=%s llm=%s tts=%s", plan_id, MODELO_STT, MODELO_LLM, MODELO_TTS)

    tts_kwargs: dict[str, Any] = {"language": IDIOMA}
    if VOZ_TTS:
        tts_kwargs["voice"] = VOZ_TTS

    session = AgentSession(
        vad=silero.VAD.load(),
        # Detección de fin de turno multilingüe: no cortar al viajero a mitad de frase (ADR-0006)
        turn_handling=TurnHandlingOptions(turn_detection=inference.TurnDetector()),
        stt=inference.STT(model=MODELO_STT, language=IDIOMA),
        llm=anthropic.LLM(model=MODELO_LLM, max_tokens=512, max_retries=1),
        tts=inference.TTS(model=MODELO_TTS, **tts_kwargs),
        max_tool_steps=MAX_HERRAMIENTAS,
    )

    @session.on("conversation_item_added")
    def _verificar_cifras(evento) -> None:
        """Verificación posterior (ADR-0005): cifras que Kutti dijo y no vienen de ninguna herramienta."""
        item = evento.item
        if getattr(item, "role", None) != "assistant":
            return
        sin_respaldo = cifras_mencionadas(item.text_content or "") - cifras_vistas
        if sin_respaldo:
            log.warning("cifras sin respaldo: %s", sorted(sin_respaldo))

    herramientas = construir_herramientas(cliente, definiciones, cifras_vistas, avisar_a_la_app)
    await session.start(agent=KuttiVoz(cliente, herramientas, cifras_vistas, nota), room=ctx.room)
    try:
        plan_inicial = await cliente.ver_plan()
    except Exception:  # noqa: BLE001 - sin plan se saluda igual
        plan_inicial = None
    await session.generate_reply(instructions=saludo_de_voz(plan_inicial, nota))


def main() -> None:
    cli.run_app(server)


if __name__ == "__main__":
    main()

