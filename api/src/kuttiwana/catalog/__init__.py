"""Módulo Catálogo: oferta publicada, tarifas, disponibilidad y búsqueda (contexto delimitado).

API pública para otros módulos (servicio abierto + lenguaje publicado, mapa de contextos §3):
el contrato de consultas y sus objetos. Nada más de este paquete debe importarse desde fuera.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog.adapters.outbound.consultas_sql import SqlCatalogoConsultas
from kuttiwana.catalog.adapters.outbound.repositorios_sql import (
    SqlCalendarioRepositorio,
    SqlProveedoresHabilitados,
    SqlServicioRepositorio,
    SqlTemporadasRepositorio,
)
from kuttiwana.catalog.application.consultas import (
    CatalogoConsultas,
    ContenidoDeProveedor,
    CriteriosActividad,
    CriteriosAlojamiento,
    CriteriosFechas,
    OpcionActividad,
    OpcionAlojamiento,
    OpcionFecha,
    Salida,
)
from kuttiwana.catalog.application.precios import PrecioVerificado, VerificadorDePrecios

ESQUEMA = "catalog"


def consultas_del_catalogo(session: AsyncSession) -> CatalogoConsultas:
    """Lado de lectura: para buscar y sugerir."""
    return SqlCatalogoConsultas(session)


def verificador_de_precios(session: AsyncSession) -> VerificadorDePrecios:
    """Lado de escritura: precio y disponibilidad que se pueden cobrar (al cotizar)."""
    return VerificadorDePrecios(
        SqlServicioRepositorio(session),
        SqlCalendarioRepositorio(session),
        SqlTemporadasRepositorio(session),
        SqlProveedoresHabilitados(session),
    )


__all__ = [
    "PrecioVerificado",
    "VerificadorDePrecios",
    "verificador_de_precios",
    "ESQUEMA",
    "CatalogoConsultas",
    "ContenidoDeProveedor",
    "CriteriosActividad",
    "CriteriosAlojamiento",
    "CriteriosFechas",
    "OpcionFecha",
    "OpcionActividad",
    "OpcionAlojamiento",
    "Salida",
    "consultas_del_catalogo",
]
