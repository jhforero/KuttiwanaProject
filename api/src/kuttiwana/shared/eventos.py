"""Eventos de dominio: hechos de negocio que cruzan módulos (ADR-0009, mapa de contextos §6)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class EventoDeDominio:
    tipo: str  # contrato público versionado, p. ej. "providers.ProveedorVerificado.v1"
    datos: dict[str, Any]
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    ocurrido_en: datetime = field(default_factory=lambda: datetime.now(UTC))
