"""Sesión conversacional: lo que el agente sabe del viaje (la "memoria" vive en el dominio, ADR-0022)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date

from kuttiwana.shared.errores import ReglaDeNegocioViolada


@dataclass(frozen=True, slots=True)
class Preferencias:
    destino: str | None = None
    llegada: date | None = None
    salida: date | None = None
    personas: int | None = None
    acompanantes: str | None = None  # "pareja", "familia con niños", "amigos"…
    presupuesto_noche_cop: int | None = None
    intereses: tuple[str, ...] = ()

    def con(self, **cambios) -> Preferencias:
        """Aplica solo los cambios con valor; lo que no se menciona se conserva."""
        nuevas = replace(self, **{k: v for k, v in cambios.items() if v is not None})
        if nuevas.llegada and nuevas.salida and nuevas.salida <= nuevas.llegada:
            raise ReglaDeNegocioViolada("La salida debe ser posterior a la llegada")
        if nuevas.personas is not None and not 1 <= nuevas.personas <= 30:
            raise ReglaDeNegocioViolada("El número de personas debe estar entre 1 y 30")
        return nuevas


@dataclass
class SesionConversacional:
    id: str
    viajero_id: str
    plan_id: str
    preferencias: Preferencias = field(default_factory=Preferencias)
    version: int = 0

    def actualizar_preferencias(self, **cambios) -> None:
        self.preferencias = self.preferencias.con(**cambios)
