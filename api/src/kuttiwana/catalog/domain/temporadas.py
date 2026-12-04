"""Temporadas: qué tarifa aplica en cada fecha."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from kuttiwana.shared.errores import ReglaDeNegocioViolada


@dataclass(frozen=True, slots=True)
class RangoAnual:
    """Rango "MM-DD" a "MM-DD" que se repite cada año; puede cruzar el fin de año."""

    desde: str
    hasta: str

    def contiene(self, dia: date) -> bool:
        md = dia.strftime("%m-%d")
        if self.desde <= self.hasta:
            return self.desde <= md <= self.hasta
        return md >= self.desde or md <= self.hasta


@dataclass(frozen=True, slots=True)
class Temporada:
    id: str
    nombre: str
    rangos: tuple[RangoAnual, ...]


@dataclass(frozen=True)
class CalendarioDeTemporadas:
    temporadas: tuple[Temporada, ...]
    por_defecto: str

    def __post_init__(self) -> None:
        ids = [t.id for t in self.temporadas]
        if len(set(ids)) != len(ids):
            raise ReglaDeNegocioViolada("Hay temporadas repetidas")
        if self.por_defecto not in ids:
            raise ReglaDeNegocioViolada("La temporada por defecto debe existir")

    @property
    def ids(self) -> frozenset[str]:
        return frozenset(t.id for t in self.temporadas)

    def temporada_de(self, dia: date) -> str:
        for t in self.temporadas:
            if t.id != self.por_defecto and any(r.contiene(dia) for r in t.rangos):
                return t.id
        return self.por_defecto
