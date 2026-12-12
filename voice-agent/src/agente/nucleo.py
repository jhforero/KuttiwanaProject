"""Núcleo del agente: un turno de conversación con uso de herramientas.

Es el mismo para texto (chat de terminal) y para voz (LiveKit, siguiente paso): solo cambia el
transporte (ADR-0006).
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from agente.contexto import PROMPT_SISTEMA, Turno, cargar_prompt, construir_sistema, mensajes_previos
from agente.herramientas import ClienteHerramientas
from agente.modelo import ModeloDeLenguaje

log = logging.getLogger("agente")

MENSAJE_LIMITE_HERRAMIENTAS = (
    "Me enredé un poco buscando. ¿Me repites qué quieres que revise y lo intento de nuevo?"
)
MENSAJE_LIMITE_TURNOS = "Hemos conversado bastante. Para seguir, empecemos una nueva sesión."
MENSAJE_FALLA_MODELO = "Tuve un problema técnico para responderte. Tu plan sigue guardado; intenta de nuevo."

_CIFRA = re.compile(r"\$\s?(\d{1,3}(?:[.,]\d{3})+|\d{4,})")


def cifras_mencionadas(texto: str) -> set[int]:
    return {int(re.sub(r"[.,]", "", m)) for m in _CIFRA.findall(texto)}


def _numeros(valor: Any) -> set[int]:
    if isinstance(valor, bool):
        return set()
    if isinstance(valor, int):
        return {valor}
    if isinstance(valor, dict):
        return set().union(*(_numeros(v) for v in valor.values())) if valor else set()
    if isinstance(valor, list):
        return set().union(*(_numeros(v) for v in valor)) if valor else set()
    return set()


@dataclass
class Traza:
    """Lo que se registra de cada turno (ADR-0014): prompt, modelo, herramientas, costo y latencia."""

    prompt: str
    herramientas: list[str] = field(default_factory=list)
    tokens_entrada: int = 0
    tokens_salida: int = 0
    duracion_ms: int = 0
    cifras_sin_respaldo: set[int] = field(default_factory=set)


@dataclass
class Respuesta:
    texto: str
    traza: Traza


class Agente:
    def __init__(
        self,
        modelo: ModeloDeLenguaje,
        herramientas: ClienteHerramientas,
        max_herramientas_por_turno: int = 8,
        turnos_en_contexto: int = 6,
        max_turnos: int = 40,
        hoy: date | None = None,
    ) -> None:
        self._modelo = modelo
        self._herramientas = herramientas
        self._max_herramientas = max_herramientas_por_turno
        self._ventana = turnos_en_contexto
        self._max_turnos = max_turnos
        self._prompt = cargar_prompt(PROMPT_SISTEMA, hoy)
        self._definiciones: list[dict[str, Any]] = []
        self.turnos: list[Turno] = []
        # Contexto que llega de la pantalla (p. ej. favoritos de la vitrina); lo pone el servidor
        self.nota_de_pantalla: str | None = None

    async def iniciar(self) -> str:
        self._definiciones = await self._herramientas.definiciones()
        return await self._herramientas.iniciar_sesion()

    async def turno(self, texto_usuario: str) -> Respuesta:
        traza = Traza(prompt=PROMPT_SISTEMA)
        inicio = time.monotonic()
        if len(self.turnos) >= self._max_turnos:
            return Respuesta(MENSAJE_LIMITE_TURNOS, traza)

        plan = await self._herramientas.ver_plan()
        sistema = construir_sistema(self._prompt, plan)
        if self.nota_de_pantalla:
            sistema += f"\n## Lo que el viajero hizo en la pantalla\n{self.nota_de_pantalla}\n"
        mensajes = mensajes_previos(self.turnos, self._ventana) + [{"role": "user", "content": texto_usuario}]
        cifras_validas: set[int] = _numeros(plan)
        texto_final = MENSAJE_LIMITE_HERRAMIENTAS

        for _ in range(self._max_herramientas + 1):
            try:
                r = await self._modelo.responder(sistema, mensajes, self._definiciones)
            except Exception:  # noqa: BLE001 - degradación elegante (ADR-0022)
                log.exception("Falla del modelo de lenguaje")
                texto_final = MENSAJE_FALLA_MODELO
                break
            traza.tokens_entrada += r.tokens_entrada
            traza.tokens_salida += r.tokens_salida
            if not r.llamadas:
                texto_final = r.texto or "¿Me cuentas un poco más?"
                break
            if len(traza.herramientas) + len(r.llamadas) > self._max_herramientas:
                break
            mensajes.append({"role": "assistant", "content": r.contenido_crudo})
            resultados = []
            for llamada in r.llamadas:
                traza.herramientas.append(llamada.nombre)
                resultado = await self._herramientas.ejecutar(llamada.nombre, llamada.argumentos)
                cifras_validas |= _numeros(resultado.contenido)
                resultados.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": llamada.id,
                        "content": resultado.como_texto(),
                        "is_error": resultado.es_error,
                    }
                )
            mensajes.append({"role": "user", "content": resultados})

        # Verificación posterior (ADR-0005): toda cifra en pesos debe venir de una herramienta
        traza.cifras_sin_respaldo = cifras_mencionadas(texto_final) - cifras_validas
        if traza.cifras_sin_respaldo:
            log.warning("Cifras sin respaldo en la respuesta: %s", sorted(traza.cifras_sin_respaldo))

        traza.duracion_ms = int((time.monotonic() - inicio) * 1000)
        self.turnos.append(Turno(texto_usuario, texto_final))
        log.info(
            "turno prompt=%s herramientas=%s tokens=%s/%s ms=%s",
            traza.prompt, traza.herramientas, traza.tokens_entrada, traza.tokens_salida, traza.duracion_ms,
        )
        return Respuesta(texto_final, traza)
