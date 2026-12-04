"""Reloj inyectable: el dominio recibe la hora, nunca la consulta (pruebas deterministas)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol


class Reloj(Protocol):
    def ahora(self) -> datetime: ...


class RelojDelSistema:
    def ahora(self) -> datetime:
        return datetime.now(UTC)
