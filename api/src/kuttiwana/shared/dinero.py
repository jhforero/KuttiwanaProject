"""Objeto de valor Dinero: centavos enteros, nunca punto flotante (ADR-0010)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Dinero:
    centavos: int
    moneda: str = "COP"

    def __post_init__(self) -> None:
        if not isinstance(self.centavos, int):
            raise TypeError("Dinero.centavos debe ser un entero")

    @classmethod
    def cero(cls, moneda: str = "COP") -> Dinero:
        return cls(0, moneda)

    @classmethod
    def desde_pesos(cls, pesos: int, moneda: str = "COP") -> Dinero:
        return cls(pesos * 100, moneda)

    def __add__(self, otro: Dinero) -> Dinero:
        self._misma_moneda(otro)
        return Dinero(self.centavos + otro.centavos, self.moneda)

    def por(self, cantidad: int) -> Dinero:
        return Dinero(self.centavos * cantidad, self.moneda)

    def porcentaje_a_peso(self, puntos_basicos: int) -> Dinero:
        """Porcentaje en puntos básicos (800 = 8 %), redondeado al peso más cercano, sin flotantes."""
        centavos = (self.centavos * puntos_basicos + 5_000) // 10_000
        return Dinero(((centavos + 50) // 100) * 100, self.moneda)

    def es_positivo(self) -> bool:
        return self.centavos > 0

    @property
    def pesos(self) -> int:
        return self.centavos // 100

    def _misma_moneda(self, otro: Dinero) -> None:
        if self.moneda != otro.moneda:
            raise ValueError(f"No se pueden operar {self.moneda} y {otro.moneda}")
