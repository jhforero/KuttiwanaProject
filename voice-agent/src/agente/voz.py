"""Kutti por voz: el mismo agente, ahora con LiveKit (ADR-0006).

Pipeline en cascada: micrófono → VAD + detección de turno → STT → Claude con herramientas → TTS.
Se reutilizan las piezas del agente de texto:
- ClienteHerramientas: mínimo privilegio (plan_id y actor inyectados, ADR-0022).
- El prompt versionado de texto + un anexo para voz.
- La memoria vive en el dominio: antes de cada respuesta se inyecta el estado actual del plan.

Uso (desde voice-agent/):
    uv run kuttiwana-voz download-files   # una vez: modelos de VAD y detección de turno
    uv run kuttiwana-voz console          # hablar con el micrófono del computador
"""

from __future__ import annotations

import logging
import os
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

SALUDO = "Saluda en una frase como Kutti, el asesor de viajes de Kuttiwana, y pregunta a dónde le gustaría viajar."


def instrucciones() -> str:
    return cargar_prompt() + "\n\n" + (PROMPTS / f"{PROMPT_VOZ}.md").read_text(encoding="utf-8")


def construir_herramientas(cliente: ClienteHerramientas, definiciones: list[dict[str, Any]], vistas: set[int]):
    """Convierte las definiciones del API en herramientas de LiveKit (esquema crudo).

    Cada herramienta llama al API a través del cliente, que inyecta plan_id y actor. Los números
    de cada resultado se guardan en `vistas` para verificar después las cifras que dice Kutti.
    """

    def crear(definicion: dict[str, Any]):
        nombre = definicion["name"]

        async def manejador(raw_arguments: dict[str, Any]) -> str:
            resultado = await cliente.ejecutar(nombre, dict(raw_arguments))
            vistas.update(_numeros(resultado.contenido))
            log.info("herramienta=%s error=%s", nombre, resultado.es_error)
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
    def __init__(self, cliente: ClienteHerramientas, herramientas: list, cifras_vistas: set[int]) -> None:
        super().__init__(instructions=instrucciones(), tools=herramientas)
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


@server.rtc_session()
async def sesion_de_voz(ctx: JobContext) -> None:
    http = httpx.AsyncClient(base_url=API_URL, timeout=30)
    ctx.add_shutdown_callback(http.aclose)

    cliente = ClienteHerramientas(http, VIAJERO_ID)
    definiciones = await cliente.definiciones()
    plan_id = await cliente.iniciar_sesion()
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

    await session.start(agent=KuttiVoz(cliente, construir_herramientas(cliente, definiciones, cifras_vistas),
                                       cifras_vistas), room=ctx.room)
    await session.generate_reply(instructions=SALUDO)


def main() -> None:
    cli.run_app(server)


if __name__ == "__main__":
    main()

