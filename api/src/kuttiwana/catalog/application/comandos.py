"""Casos de uso del lado de escritura del Catálogo (CQRS, ADR-0017)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from kuttiwana.catalog.application.puertos import (
    CalendarioRepositorio,
    ProveedoresHabilitados,
    ServicioRepositorio,
    TemporadasRepositorio,
)
from kuttiwana.catalog.domain.servicio import (
    Categoria,
    EntradaDisponibilidad,
    PoliticaCancelacion,
    Servicio,
    UnidadPrecio,
    validar_disponibilidad,
)
from kuttiwana.catalog.domain.temporadas import CalendarioDeTemporadas
from kuttiwana.shared.actor import Actor
from kuttiwana.shared.dinero import Dinero
from kuttiwana.shared.errores import Conflicto, NoEncontrado, ReglaDeNegocioViolada


async def definir_temporadas(actor: Actor, calendario: CalendarioDeTemporadas, repo: TemporadasRepositorio) -> None:
    actor.exigir_admin()
    await repo.reemplazar(calendario)


@dataclass(frozen=True)
class PublicarServicio:
    id: str
    proveedor_id: str
    categoria: Categoria
    subtipo: str
    nombre: str
    descripcion: str
    zona: str
    capacidad: int
    unidad_precio: UnidadPrecio
    tarifas_centavos: dict[str, int]
    politica_cancelacion: PoliticaCancelacion
    etiquetas: list[str]
    detalles: dict[str, Any]
    sugerencias: list[str]
    fotos: list[dict[str, Any]] = field(default_factory=list)


async def publicar_servicio(
    actor: Actor,
    cmd: PublicarServicio,
    servicios: ServicioRepositorio,
    proveedores: ProveedoresHabilitados,
    temporadas: TemporadasRepositorio,
) -> Servicio:
    actor.exigir_dueno_o_admin(cmd.proveedor_id)
    if not await proveedores.esta_habilitado(cmd.proveedor_id):
        raise ReglaDeNegocioViolada(
            f"El proveedor {cmd.proveedor_id} no está verificado; no puede publicar servicios (ADR-0011)"
        )
    calendario = await temporadas.obtener()
    if calendario is None:
        raise ReglaDeNegocioViolada("Primero hay que definir las temporadas del catálogo")
    if await servicios.obtener(cmd.id) is not None:
        raise Conflicto(f"Ya existe el servicio {cmd.id}")

    servicio = Servicio.publicar(
        id=cmd.id,
        proveedor_id=cmd.proveedor_id,
        categoria=cmd.categoria,
        subtipo=cmd.subtipo,
        nombre=cmd.nombre,
        descripcion=cmd.descripcion,
        zona=cmd.zona,
        capacidad=cmd.capacidad,
        unidad_precio=cmd.unidad_precio,
        tarifas={k: Dinero(v) for k, v in cmd.tarifas_centavos.items()},
        politica_cancelacion=cmd.politica_cancelacion,
        etiquetas=cmd.etiquetas,
        detalles=cmd.detalles,
        sugerencias=cmd.sugerencias,
        temporadas_validas=calendario.ids,
        fotos=cmd.fotos,
    )
    await servicios.agregar(servicio)
    return servicio


async def cambiar_fotos(
    actor: Actor, servicio_id: str, fotos: list[dict[str, Any]], servicios: ServicioRepositorio
) -> Servicio:
    """Solo el proveedor dueño (o un administrador) cambia las fotos de un servicio."""
    servicio = await servicios.obtener(servicio_id)
    if servicio is None:
        raise NoEncontrado(f"No existe el servicio {servicio_id}")
    actor.exigir_dueno_o_admin(servicio.proveedor_id)
    servicio.cambiar_fotos(fotos)
    await servicios.actualizar(servicio)
    return servicio


async def registrar_disponibilidad(
    actor: Actor,
    servicio_id: str,
    entradas: list[EntradaDisponibilidad],
    servicios: ServicioRepositorio,
    calendario: CalendarioRepositorio,
) -> int:
    servicio = await servicios.obtener(servicio_id)
    if servicio is None:
        raise NoEncontrado(f"No existe el servicio {servicio_id}")
    actor.exigir_dueno_o_admin(servicio.proveedor_id)
    evento = validar_disponibilidad(servicio, entradas)
    await calendario.guardar(servicio_id, entradas, evento)
    return len(entradas)


# ------------------------------------------------------- Reacciones a eventos de Proveedores


async def al_verificarse_proveedor(datos: dict, proveedores: ProveedoresHabilitados) -> None:
    await proveedores.habilitar(datos["proveedor_id"], datos["nombre"], datos["rnt"])


async def al_suspenderse_proveedor(datos: dict, proveedores: ProveedoresHabilitados) -> None:
    await proveedores.deshabilitar(datos["proveedor_id"])
