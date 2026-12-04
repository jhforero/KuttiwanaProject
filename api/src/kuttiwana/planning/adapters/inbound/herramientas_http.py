"""Herramientas del agente expuestas por HTTP: servicio abierto de Planificación hacia el agente de voz."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog import consultas_del_catalogo
from kuttiwana.planning.application import herramientas as h
from kuttiwana.shared.http import sesion

router = APIRouter(prefix="/herramientas", tags=["Herramientas del agente"])


@router.get("")
async def listar() -> list[dict[str, Any]]:
    """Definiciones que el agente le pasa al LLM."""
    return h.definiciones_para_el_llm()


@router.post("/buscar_alojamiento", response_model=h.ResultadoAlojamiento)
async def buscar_alojamiento(
    entrada: h.BuscarAlojamientoEntrada, s: AsyncSession = Depends(sesion)
) -> h.ResultadoAlojamiento:
    return await h.buscar_alojamiento(entrada, consultas_del_catalogo(s))


@router.post("/buscar_actividades", response_model=h.ResultadoActividades)
async def buscar_actividades(
    entrada: h.BuscarActividadesEntrada, s: AsyncSession = Depends(sesion)
) -> h.ResultadoActividades:
    return await h.buscar_actividades(entrada, consultas_del_catalogo(s))
