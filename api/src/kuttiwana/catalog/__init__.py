"""Módulo Catálogo: oferta publicada, tarifas, disponibilidad y búsqueda (contexto delimitado).

API pública para otros módulos (servicio abierto + lenguaje publicado, mapa de contextos §3):
el contrato de consultas y sus objetos. Nada más de este paquete debe importarse desde fuera.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog.adapters.outbound.consultas_sql import SqlCatalogoConsultas
from kuttiwana.catalog.application.consultas import (
    CatalogoConsultas,
    ContenidoDeProveedor,
    CriteriosActividad,
    CriteriosAlojamiento,
    OpcionActividad,
    OpcionAlojamiento,
    Salida,
)

ESQUEMA = "catalog"


def consultas_del_catalogo(session: AsyncSession) -> CatalogoConsultas:
    return SqlCatalogoConsultas(session)


__all__ = [
    "ESQUEMA",
    "CatalogoConsultas",
    "ContenidoDeProveedor",
    "CriteriosActividad",
    "CriteriosAlojamiento",
    "OpcionActividad",
    "OpcionAlojamiento",
    "Salida",
    "consultas_del_catalogo",
]
