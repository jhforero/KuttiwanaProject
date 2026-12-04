"""Puertos del módulo Proveedores: lo que los casos de uso necesitan del exterior."""

from __future__ import annotations

from typing import Protocol

from kuttiwana.providers.domain.proveedor import Proveedor, ResultadoConsultaRNT


class ProveedorRepositorio(Protocol):
    async def obtener(self, proveedor_id: str) -> Proveedor | None: ...

    async def agregar(self, proveedor: Proveedor) -> None:
        """Guarda un proveedor nuevo y sus eventos en la misma transacción."""

    async def actualizar(self, proveedor: Proveedor) -> None:
        """Guarda cambios con control de concurrencia optimista y publica sus eventos."""


class RegistroNacionalDeTurismo(Protocol):
    """Capa anticorrupción hacia el RNT (mapa de contextos §3)."""

    async def consultar(self, rnt: str) -> ResultadoConsultaRNT: ...
