"""Quién actúa en cada caso de uso (ADR-0018).

El MVP no tiene autenticación, pero cada caso de uso recibe un Actor explícito.
Cuando llegue la autenticación, solo cambia el adaptador que construye el Actor.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from kuttiwana.shared.errores import AccesoDenegado


class Rol(StrEnum):
    VIAJERO = "viajero"
    PROVEEDOR = "proveedor"
    ADMIN = "admin"


@dataclass(frozen=True, slots=True)
class Actor:
    id: str
    rol: Rol

    @classmethod
    def desde_texto(cls, texto: str) -> Actor:
        """Formato "rol:id", por ejemplo "proveedor:prov-anf-01"."""
        rol, _, actor_id = texto.partition(":")
        if not actor_id:
            raise ValueError(f"Actor inválido: {texto!r}. Formato esperado: rol:id")
        return cls(id=actor_id, rol=Rol(rol))

    def exigir_admin(self) -> None:
        if self.rol is not Rol.ADMIN:
            raise AccesoDenegado("Solo un administrador puede hacer esto")

    def exigir_dueno_o_admin(self, proveedor_id: str) -> None:
        if self.rol is Rol.ADMIN:
            return
        if self.rol is Rol.PROVEEDOR and self.id == proveedor_id:
            return
        raise AccesoDenegado("Solo el proveedor dueño o un administrador puede hacer esto")
