"""Suscripciones del Catálogo a eventos (adaptador de entrada asíncrono).

- De Proveedores (upstream, cliente-proveedor): habilitar o deshabilitar proveedores.
- Propios: proyectores que mantienen el modelo de lectura.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog.adapters.outbound import proyector
from kuttiwana.catalog.adapters.outbound.repositorios_sql import ESQUEMA, SqlProveedoresHabilitados
from kuttiwana.catalog.application import comandos as cmd
from kuttiwana.catalog.domain.servicio import (
    EVENTO_DISPONIBILIDAD_REGISTRADA,
    EVENTO_FOTOS_ACTUALIZADAS,
    EVENTO_SERVICIO_PUBLICADO,
)
from kuttiwana.providers import EVENTO_PROVEEDOR_SUSPENDIDO, EVENTO_PROVEEDOR_VERIFICADO
from kuttiwana.shared.eventos import EventoDeDominio
from kuttiwana.shared.outbox import Despachador


async def _habilitar(session: AsyncSession, evento: EventoDeDominio) -> None:
    await cmd.al_verificarse_proveedor(evento.datos, SqlProveedoresHabilitados(session))


async def _deshabilitar(session: AsyncSession, evento: EventoDeDominio) -> None:
    await cmd.al_suspenderse_proveedor(evento.datos, SqlProveedoresHabilitados(session))


def registrar_suscripciones(d: Despachador) -> None:
    d.suscribir(EVENTO_PROVEEDOR_VERIFICADO, "catalog.habilitar_proveedor", ESQUEMA, _habilitar)
    d.suscribir(EVENTO_PROVEEDOR_VERIFICADO, "catalog.proyector.visibilidad", ESQUEMA,
                proyector.mostrar_servicios_del_proveedor)
    d.suscribir(EVENTO_PROVEEDOR_SUSPENDIDO, "catalog.deshabilitar_proveedor", ESQUEMA, _deshabilitar)
    d.suscribir(EVENTO_PROVEEDOR_SUSPENDIDO, "catalog.proyector.ocultar", ESQUEMA,
                proyector.ocultar_servicios_del_proveedor)
    d.suscribir(EVENTO_SERVICIO_PUBLICADO, "catalog.proyector.ficha", ESQUEMA, proyector.proyectar_servicio)
    # El evento lleva la instantánea completa: la ficha se reproyecta igual que al publicar
    d.suscribir(EVENTO_FOTOS_ACTUALIZADAS, "catalog.proyector.ficha_fotos", ESQUEMA, proyector.proyectar_servicio)
    d.suscribir(EVENTO_DISPONIBILIDAD_REGISTRADA, "catalog.proyector.disponibilidad", ESQUEMA,
                proyector.proyectar_disponibilidad)
