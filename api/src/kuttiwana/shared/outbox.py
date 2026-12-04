"""Outbox transaccional y despachador en proceso (ADR-0009).

- Cada módulo escribe sus eventos en `<esquema>.outbox` dentro de la misma transacción
  que su cambio de estado.
- El despachador lee los eventos pendientes y los entrega a los consumidores registrados.
  Cada consumidor procesa el evento en su propia transacción y registra su id en
  `<esquema_consumidor>.eventos_procesados`, lo que lo hace idempotente
  (entrega al menos una vez).
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kuttiwana.shared.eventos import EventoDeDominio

log = logging.getLogger("kuttiwana.outbox")

Manejador = Callable[[AsyncSession, EventoDeDominio], Awaitable[None]]


async def registrar_eventos(session: AsyncSession, esquema: str, eventos: Iterable[EventoDeDominio]) -> None:
    """Guarda eventos en el outbox del módulo. Debe llamarse dentro de la transacción del caso de uso."""
    for evento in eventos:
        await session.execute(
            text(
                f"INSERT INTO {esquema}.outbox (id, tipo, datos, ocurrido_en) "
                "VALUES (:id, :tipo, CAST(:datos AS jsonb), :ocurrido_en)"
            ),
            {
                "id": evento.id,
                "tipo": evento.tipo,
                "datos": json.dumps(evento.datos, ensure_ascii=False),
                "ocurrido_en": evento.ocurrido_en,
            },
        )


@dataclass(frozen=True)
class _Suscripcion:
    consumidor: str  # nombre estable, p. ej. "catalog.habilitar_proveedor"
    esquema: str  # esquema del consumidor, donde vive su tabla eventos_procesados
    manejador: Manejador


class Despachador:
    def __init__(self, fabrica: async_sessionmaker[AsyncSession], esquemas_con_outbox: list[str]) -> None:
        self._fabrica = fabrica
        self._esquemas = esquemas_con_outbox
        self._suscripciones: dict[str, list[_Suscripcion]] = defaultdict(list)
        self._candado = asyncio.Lock()

    def suscribir(self, tipo: str, consumidor: str, esquema: str, manejador: Manejador) -> None:
        self._suscripciones[tipo].append(_Suscripcion(consumidor, esquema, manejador))

    async def despachar_pendientes(self, lote: int = 200) -> int:
        """Entrega todos los eventos pendientes. Devuelve cuántos se despacharon."""
        total = 0
        async with self._candado:
            while True:
                despachados = 0
                for esquema in self._esquemas:
                    despachados += await self._despachar_esquema(esquema, lote)
                total += despachados
                if despachados == 0:
                    return total

    async def _despachar_esquema(self, esquema: str, lote: int) -> int:
        async with self._fabrica() as session:
            filas = (
                await session.execute(
                    text(
                        f"SELECT id, tipo, datos, ocurrido_en FROM {esquema}.outbox "
                        "WHERE despachado_en IS NULL ORDER BY secuencia LIMIT :lote"
                    ),
                    {"lote": lote},
                )
            ).all()

        for fila in filas:
            evento = EventoDeDominio(tipo=fila.tipo, datos=fila.datos, id=fila.id, ocurrido_en=fila.ocurrido_en)
            for suscripcion in self._suscripciones.get(evento.tipo, []):
                await self._entregar(suscripcion, evento)  # si falla, se reintenta en el próximo ciclo
            async with self._fabrica() as session, session.begin():
                await session.execute(
                    text(f"UPDATE {esquema}.outbox SET despachado_en = now() WHERE id = :id"), {"id": fila.id}
                )
        return len(filas)

    async def _entregar(self, suscripcion: _Suscripcion, evento: EventoDeDominio) -> None:
        async with self._fabrica() as session, session.begin():
            nuevo = await session.execute(
                text(
                    f"INSERT INTO {suscripcion.esquema}.eventos_procesados (evento_id, consumidor) "
                    "VALUES (:evento_id, :consumidor) ON CONFLICT DO NOTHING RETURNING evento_id"
                ),
                {"evento_id": evento.id, "consumidor": suscripcion.consumidor},
            )
            if nuevo.first() is None:
                return  # ya procesado: idempotencia
            await suscripcion.manejador(session, evento)

    async def ejecutar_en_segundo_plano(self, intervalo: float) -> None:
        """Respaldo: despacha lo que haya quedado pendiente (p. ej. tras un fallo)."""
        while True:
            try:
                await self.despachar_pendientes()
            except Exception:  # noqa: BLE001 - el bucle no debe morir
                log.exception("Error despachando eventos; se reintentará")
            await asyncio.sleep(intervalo)


def nuevo_id() -> uuid.UUID:
    return uuid.uuid4()
