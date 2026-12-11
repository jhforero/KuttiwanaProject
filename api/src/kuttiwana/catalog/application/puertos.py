"""Puertos del lado de escritura del Catálogo."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from kuttiwana.catalog.domain.servicio import EntradaDisponibilidad, Servicio
from kuttiwana.catalog.domain.temporadas import CalendarioDeTemporadas
from kuttiwana.shared.eventos import EventoDeDominio


class ServicioRepositorio(Protocol):
    async def obtener(self, servicio_id: str) -> Servicio | None: ...

    async def agregar(self, servicio: Servicio) -> None:
        """Guarda el servicio y publica sus eventos en la misma transacción."""

    async def actualizar(self, servicio: Servicio) -> None:
        """Guarda los cambios con control de concurrencia optimista y publica sus eventos."""


class CalendarioRepositorio(Protocol):
    async def obtener(self, servicio_id: str, desde: date, hasta: date) -> list[EntradaDisponibilidad]:
        """Entradas del calendario (modelo de escritura) entre dos fechas, ambas incluidas."""

    async def guardar(
        self, servicio_id: str, entradas: list[EntradaDisponibilidad], evento: EventoDeDominio
    ) -> None:
        """Reemplaza las entradas indicadas y publica el evento en la misma transacción."""


class TemporadasRepositorio(Protocol):
    async def obtener(self) -> CalendarioDeTemporadas | None: ...

    async def reemplazar(self, calendario: CalendarioDeTemporadas) -> None: ...


class ProveedoresHabilitados(Protocol):
    """Copia local del estado de los proveedores, alimentada por eventos de Proveedores."""

    async def esta_habilitado(self, proveedor_id: str) -> bool: ...

    async def habilitar(self, proveedor_id: str, nombre: str, rnt: str) -> None: ...

    async def deshabilitar(self, proveedor_id: str) -> None: ...
