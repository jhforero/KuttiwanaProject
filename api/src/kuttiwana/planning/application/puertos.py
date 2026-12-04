"""Puertos del módulo Planificación."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol

from kuttiwana.planning.domain.plan import Plan
from kuttiwana.planning.domain.sesion import SesionConversacional


class PlanRepositorio(Protocol):
    async def obtener(self, plan_id: str) -> Plan | None: ...

    async def agregar(self, plan: Plan) -> None: ...

    async def actualizar(self, plan: Plan) -> None:
        """Control de concurrencia optimista; publica los eventos del plan en la misma transacción."""


class SesionRepositorio(Protocol):
    async def obtener_por_plan(self, plan_id: str) -> SesionConversacional | None: ...

    async def agregar(self, sesion: SesionConversacional) -> None: ...

    async def actualizar(self, sesion: SesionConversacional) -> None: ...


@dataclass(frozen=True)
class PoliticaDeCotizacion:
    """Tarifa de servicio al viajero y vigencia de la cotización (configuración de negocio, ADR-0010)."""

    tarifa_servicio_puntos_basicos: int = 800  # 8 %
    vigencia: timedelta = timedelta(minutes=15)
