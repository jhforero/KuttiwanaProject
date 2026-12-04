"""Puerto LanguageModel y su adaptador para Claude (ADR-0005, ADR-0006).

El núcleo del agente solo conoce este puerto. Cambiar de proveedor es escribir otro adaptador.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class LlamadaHerramienta:
    id: str
    nombre: str
    argumentos: dict[str, Any]


@dataclass(frozen=True)
class RespuestaModelo:
    texto: str
    llamadas: list[LlamadaHerramienta] = field(default_factory=list)
    # Contenido tal cual lo devolvió el modelo, para reenviarlo en el siguiente mensaje
    contenido_crudo: list[dict[str, Any]] = field(default_factory=list)
    tokens_entrada: int = 0
    tokens_salida: int = 0


class ModeloDeLenguaje(Protocol):
    async def responder(
        self, sistema: str, mensajes: list[dict[str, Any]], herramientas: list[dict[str, Any]]
    ) -> RespuestaModelo: ...


class ModeloClaude:
    """Adaptador para la API de mensajes de Anthropic con uso de herramientas."""

    def __init__(self, api_key: str, modelo: str, max_tokens: int, tiempo_limite_s: float = 60.0) -> None:
        from anthropic import AsyncAnthropic  # import tardío: las pruebas no lo necesitan

        if not api_key:
            raise RuntimeError("Falta ANTHROPIC_API_KEY en el archivo .env de la raíz del proyecto")
        # Un reintento para errores transitorios; nunca reintentos que dupliquen efectos (ADR-0022)
        self._cliente = AsyncAnthropic(api_key=api_key, max_retries=1, timeout=tiempo_limite_s)
        self._modelo = modelo
        self._max_tokens = max_tokens

    async def responder(
        self, sistema: str, mensajes: list[dict[str, Any]], herramientas: list[dict[str, Any]]
    ) -> RespuestaModelo:
        r = await self._cliente.messages.create(
            model=self._modelo,
            max_tokens=self._max_tokens,
            system=sistema,
            messages=mensajes,
            tools=herramientas,
        )
        textos, llamadas, crudo = [], [], []
        for bloque in r.content:
            if bloque.type == "text":
                textos.append(bloque.text)
                crudo.append({"type": "text", "text": bloque.text})
            elif bloque.type == "tool_use":
                llamadas.append(LlamadaHerramienta(bloque.id, bloque.name, dict(bloque.input)))
                crudo.append({"type": "tool_use", "id": bloque.id, "name": bloque.name, "input": bloque.input})
        return RespuestaModelo(
            texto="\n".join(textos).strip(),
            llamadas=llamadas,
            contenido_crudo=crudo,
            tokens_entrada=r.usage.input_tokens,
            tokens_salida=r.usage.output_tokens,
        )
