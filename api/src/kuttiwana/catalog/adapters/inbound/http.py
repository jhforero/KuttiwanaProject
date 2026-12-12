"""Endpoints HTTP del lado de escritura del Catálogo (los usa la web de proveedores y el cargador)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog.adapters.outbound.consultas_sql import SqlCatalogoConsultas
from kuttiwana.catalog.adapters.outbound.repositorios_sql import (
    SqlCalendarioRepositorio,
    SqlProveedoresHabilitados,
    SqlServicioRepositorio,
    SqlTemporadasRepositorio,
)
from kuttiwana.catalog.application import comandos as cmd
from kuttiwana.catalog.domain.servicio import (
    Categoria,
    EntradaDisponibilidad,
    PoliticaCancelacion,
    Servicio,
    UnidadPrecio,
)
from kuttiwana.catalog.domain.temporadas import CalendarioDeTemporadas, RangoAnual, Temporada
from kuttiwana.shared.actor import Actor
from kuttiwana.shared.errores import NoEncontrado
from kuttiwana.shared.http import actor_actual, despachar_ahora, sesion

router = APIRouter(prefix="/catalogo", tags=["Catálogo"])

ZONA_COLOMBIA = ZoneInfo("America/Bogota")


# ------------------------------------------------------------------ Temporadas


class RangoEntrada(BaseModel):
    desde: str = Field(pattern=r"^\d{2}-\d{2}$")
    hasta: str = Field(pattern=r"^\d{2}-\d{2}$")


class TemporadaEntrada(BaseModel):
    id: str = Field(min_length=1, max_length=30)
    nombre: str = Field(min_length=1, max_length=60)
    rangos: list[RangoEntrada] = Field(default_factory=list)


class TemporadasEntrada(BaseModel):
    temporadas: list[TemporadaEntrada] = Field(min_length=1)
    por_defecto: str


@router.put("/temporadas", status_code=204)
async def definir_temporadas(
    entrada: TemporadasEntrada, actor: Actor = Depends(actor_actual), s: AsyncSession = Depends(sesion)
) -> None:
    calendario = CalendarioDeTemporadas(
        temporadas=tuple(
            Temporada(t.id, t.nombre, tuple(RangoAnual(r.desde, r.hasta) for r in t.rangos))
            for t in entrada.temporadas
        ),
        por_defecto=entrada.por_defecto,
    )
    async with s.begin():
        await cmd.definir_temporadas(actor, calendario, SqlTemporadasRepositorio(s))


# ------------------------------------------------------------------ Servicios


class FotoEntrada(BaseModel):
    url: str = Field(min_length=9, max_length=500, description="Dirección https de la imagen")
    credito: str = Field(default="", max_length=80, description="Autor de la foto")


class FotosEntrada(BaseModel):
    fotos: list[FotoEntrada] = Field(max_length=8, description="La primera es la portada")


class ServicioEntrada(BaseModel):
    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9-]+$")
    proveedor_id: str
    categoria: Categoria
    subtipo: str = Field(max_length=40)
    nombre: str = Field(min_length=1, max_length=300)
    descripcion: str = Field(max_length=4000)
    zona: str = Field(min_length=1, max_length=80)
    capacidad: int = Field(ge=1, le=500)
    unidad_precio: UnidadPrecio
    tarifas_centavos: dict[str, int]
    politica_cancelacion: PoliticaCancelacion
    etiquetas: list[str] = Field(default_factory=list)
    detalles: dict[str, Any] = Field(default_factory=dict)
    sugerencias: list[str] = Field(default_factory=list)
    fotos: list[FotoEntrada] = Field(default_factory=list, max_length=8)


class ServicioSalida(BaseModel):
    id: str
    proveedor_id: str
    categoria: str
    nombre: str
    estado: str
    motivo_revision: str | None
    fotos: list[dict[str, str]] = Field(default_factory=list)

    @classmethod
    def de(cls, sv: Servicio) -> ServicioSalida:
        return cls(
            id=sv.id,
            proveedor_id=sv.proveedor_id,
            categoria=sv.categoria.value,
            nombre=sv.nombre,
            estado=sv.estado.value,
            motivo_revision=sv.motivo_revision,
            fotos=[dict(f) for f in sv.fotos],
        )


@router.post("/servicios", status_code=201, response_model=ServicioSalida)
async def publicar(
    entrada: ServicioEntrada, request: Request, actor: Actor = Depends(actor_actual), s: AsyncSession = Depends(sesion)
) -> ServicioSalida:
    async with s.begin():
        servicio = await cmd.publicar_servicio(
            actor,
            cmd.PublicarServicio(**entrada.model_dump()),
            SqlServicioRepositorio(s),
            SqlProveedoresHabilitados(s),
            SqlTemporadasRepositorio(s),
        )
    await despachar_ahora(request)
    return ServicioSalida.de(servicio)


@router.put("/servicios/{servicio_id}/fotos", response_model=ServicioSalida)
async def cambiar_fotos(
    servicio_id: str,
    entrada: FotosEntrada,
    request: Request,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
) -> ServicioSalida:
    """El proveedor reemplaza las fotos de su servicio (solo direcciones; los archivos viven fuera de la base)."""
    async with s.begin():
        servicio = await cmd.cambiar_fotos(
            actor, servicio_id, [f.model_dump() for f in entrada.fotos], SqlServicioRepositorio(s)
        )
    await despachar_ahora(request)
    return ServicioSalida.de(servicio)


class FichaVitrinaSalida(BaseModel):
    servicio_id: str
    categoria: str
    subtipo: str
    nombre: str
    descripcion: str
    zona: str
    capacidad: int
    unidad_precio: str
    precio_desde_cop: int
    politica_cancelacion: str
    duracion_horas: float | None
    etiquetas: list[str]
    fotos: list[dict[str, str]]
    proxima_fecha: date | None


class VitrinaSalida(BaseModel):
    alojamientos: list[FichaVitrinaSalida]
    actividades: list[FichaVitrinaSalida]


@router.get("/vitrina", response_model=VitrinaSalida)
async def vitrina(desde: date | None = None, s: AsyncSession = Depends(sesion)) -> VitrinaSalida:
    """Lo que la app muestra al elegir un destino (lectura pública del modelo de lectura, ADR-0017).

    El precio es de referencia ("desde"): el que se cobra sale de la cotización (ADR-0005).
    """
    # Sin fecha, "hoy" en Colombia: la vitrina muestra la próxima fecha disponible de cada servicio
    fichas = await SqlCatalogoConsultas(s).vitrina(desde or datetime.now(ZONA_COLOMBIA).date())
    salida = [
        FichaVitrinaSalida(
            servicio_id=f.servicio_id, categoria=f.categoria, subtipo=f.subtipo, nombre=f.nombre,
            descripcion=f.descripcion, zona=f.zona, capacidad=f.capacidad, unidad_precio=f.unidad_precio,
            precio_desde_cop=f.precio_desde_centavos // 100, politica_cancelacion=f.politica_cancelacion,
            duracion_horas=f.duracion_horas, etiquetas=list(f.etiquetas), fotos=[dict(x) for x in f.fotos],
            proxima_fecha=f.proxima_fecha,
        )
        for f in fichas
    ]
    return VitrinaSalida(
        alojamientos=[f for f in salida if f.categoria == "alojamiento"],
        actividades=[f for f in salida if f.categoria == "actividad"],
    )


@router.get("/servicios/{servicio_id}", response_model=ServicioSalida)
async def consultar(servicio_id: str, s: AsyncSession = Depends(sesion)) -> ServicioSalida:
    servicio = await SqlServicioRepositorio(s).obtener(servicio_id)
    if servicio is None:
        raise NoEncontrado(f"No existe el servicio {servicio_id}")
    return ServicioSalida.de(servicio)


# ------------------------------------------------------------------ Disponibilidad


class EntradaDisponibilidadIn(BaseModel):
    fecha: date
    hora: str = ""
    disponible: bool | None = None
    cupos: int | None = Field(default=None, ge=0)


class DisponibilidadEntrada(BaseModel):
    entradas: list[EntradaDisponibilidadIn] = Field(min_length=1, max_length=2000)


@router.put("/servicios/{servicio_id}/disponibilidad")
async def registrar_disponibilidad(
    servicio_id: str,
    entrada: DisponibilidadEntrada,
    request: Request,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
) -> dict[str, int]:
    entradas = [EntradaDisponibilidad(**e.model_dump()) for e in entrada.entradas]
    async with s.begin():
        n = await cmd.registrar_disponibilidad(
            actor, servicio_id, entradas, SqlServicioRepositorio(s), SqlCalendarioRepositorio(s)
        )
    await despachar_ahora(request)
    return {"entradas_registradas": n}
