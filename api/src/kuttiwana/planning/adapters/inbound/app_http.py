"""Endpoints de la app del viajero: iniciar la sesión, ver el plan y CONFIRMARLO (toque en pantalla).

Confirmar no es una herramienta del agente (ADR-0005, ADR-0007): solo el viajero lo hace.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.planning.adapters.inbound.dependencias import reloj
from kuttiwana.planning.adapters.outbound.repositorios_sql import SqlPlanRepositorio, SqlSesionRepositorio
from kuttiwana.planning.application import casos_de_uso as cu
from kuttiwana.planning.application import herramientas as h
from kuttiwana.shared.actor import Actor
from kuttiwana.shared.http import actor_actual, despachar_ahora, sesion
from kuttiwana.shared.reloj import Reloj

router = APIRouter(tags=["Planificación (app del viajero)"])


class SesionEntrada(BaseModel):
    viajero_id: str | None = Field(default=None, description="Solo si quien llama es administrador")


class SesionSalida(BaseModel):
    sesion_id: str
    plan_id: str
    viajero_id: str


@router.post("/sesiones", status_code=201, response_model=SesionSalida)
async def iniciar_sesion(
    e: SesionEntrada, actor: Actor = Depends(actor_actual), s: AsyncSession = Depends(sesion)
) -> SesionSalida:
    async with s.begin():
        r = await cu.iniciar_sesion(actor, e.viajero_id, SqlSesionRepositorio(s), SqlPlanRepositorio(s))
    return SesionSalida(sesion_id=r.sesion.id, plan_id=r.plan.id, viajero_id=r.plan.viajero_id)


@router.get("/planes/{plan_id}", response_model=h.PlanSalida)
async def ver_plan(
    plan_id: str, actor: Actor = Depends(actor_actual), s: AsyncSession = Depends(sesion), r: Reloj = Depends(reloj)
) -> h.PlanSalida:
    plan, ses = await cu.ver_plan(actor, plan_id, SqlPlanRepositorio(s), SqlSesionRepositorio(s))
    return h.vista_plan(plan, ses, r.ahora())


@router.post("/planes/{plan_id}/confirmacion", response_model=h.PlanSalida)
async def confirmar(
    plan_id: str,
    request: Request,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
    r: Reloj = Depends(reloj),
) -> h.PlanSalida:
    planes, sesiones = SqlPlanRepositorio(s), SqlSesionRepositorio(s)
    async with s.begin():
        await cu.confirmar_plan(actor, plan_id, planes, r)
        plan, ses = await cu.ver_plan(actor, plan_id, planes, sesiones)
    await despachar_ahora(request)
    return h.vista_plan(plan, ses, r.ahora())
