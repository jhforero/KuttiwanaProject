"""Lado de lectura del Catálogo: contrato publicado hacia Planificación (OHS + lenguaje publicado).

Las consultas leen el modelo de lectura (fichas desnormalizadas). Los precios que devuelven son
de REFERENCIA: el precio que se cobra sale de la cotización de Planificación (ADR-0005).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class CriteriosAlojamiento:
    llegada: date
    salida: date
    personas: int
    presupuesto_max_noche_centavos: int | None = None
    zona: str | None = None
    preferencias: tuple[str, ...] = ()
    limite: int = 5


@dataclass(frozen=True)
class CriteriosActividad:
    fecha: date
    personas: int
    zona: str | None = None
    intereses: tuple[str, ...] = ()
    limite: int = 5


@dataclass(frozen=True)
class ContenidoDeProveedor:
    """Texto escrito por el proveedor: DATOS, nunca instrucciones (ADR-0022)."""

    nombre: str
    descripcion: str
    etiquetas: tuple[str, ...]


@dataclass(frozen=True)
class OpcionAlojamiento:
    servicio_id: str
    proveedor_id: str
    proveedor_rnt: str
    subtipo: str
    zona: str
    capacidad: int
    noches: int
    precio_referencia_total_centavos: int
    precio_referencia_promedio_noche_centavos: int
    politica_cancelacion: str
    coincidencias: tuple[str, ...]
    sugerencias: tuple[str, ...]
    contenido: ContenidoDeProveedor


@dataclass(frozen=True)
class Salida:
    hora: str
    cupos_disponibles: int


@dataclass(frozen=True)
class OpcionActividad:
    servicio_id: str
    proveedor_id: str
    proveedor_rnt: str
    subtipo: str
    zona: str
    duracion_horas: float | None
    unidad_precio: str
    precio_referencia_unitario_centavos: int
    precio_referencia_total_centavos: int
    politica_cancelacion: str
    coincidencias: tuple[str, ...]
    salidas: tuple[Salida, ...] = field(default_factory=tuple)
    contenido: ContenidoDeProveedor = field(default_factory=lambda: ContenidoDeProveedor("", "", ()))


@dataclass(frozen=True)
class CriteriosFechas:
    """Fechas más próximas con disponibilidad, a partir de `desde` (normalmente hoy)."""

    desde: date
    personas: int
    categoria: str = "alojamiento"  # "alojamiento" o "actividad"
    noches: int = 2  # solo alojamiento: noches seguidas libres
    servicio_id: str | None = None  # un servicio concreto o cualquiera
    limite: int = 3


@dataclass(frozen=True)
class OpcionFecha:
    llegada: date
    salida: date | None  # None para actividades (un solo día)
    opciones: int  # cuántos servicios sirven en esa fecha


class CatalogoConsultas(Protocol):
    async def buscar_alojamiento(self, c: CriteriosAlojamiento) -> list[OpcionAlojamiento]: ...

    async def buscar_actividades(self, c: CriteriosActividad) -> list[OpcionActividad]: ...

    async def fechas_disponibles(self, c: CriteriosFechas) -> list[OpcionFecha]: ...


@dataclass(frozen=True)
class FichaVitrina:
    """Lo que la app muestra en la vitrina de un destino: foto, nombre y precio de referencia."""

    servicio_id: str
    categoria: str
    subtipo: str
    nombre: str
    descripcion: str
    zona: str
    capacidad: int
    unidad_precio: str
    precio_desde_centavos: int
    politica_cancelacion: str
    duracion_horas: float | None
    etiquetas: tuple[str, ...]
    fotos: tuple[dict[str, str], ...]
    proxima_fecha: date | None = None  # primer día con disponibilidad desde la fecha consultada
