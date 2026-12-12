"""Herramientas del agente expuestas por HTTP: servicio abierto de Planificación hacia el agente de voz.

El agente actúa EN NOMBRE del viajero: el actor de la sesión viaja en cada llamada (ADR-0018) y
el agente nunca lo elige.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog import consultas_del_catalogo, verificador_de_precios
from kuttiwana.planning.adapters.inbound.dependencias import politica_de_cotizacion, reloj
from kuttiwana.planning.adapters.outbound.repositorios_sql import SqlPlanRepositorio, SqlSesionRepositorio
from kuttiwana.planning.application import casos_de_uso as cu
from kuttiwana.planning.application import herramientas as h
from kuttiwana.planning.application.puertos import PoliticaDeCotizacion
from kuttiwana.shared.actor import Actor
from kuttiwana.shared.http import actor_actual, sesion
from kuttiwana.shared.reloj import Reloj

router = APIRouter(prefix="/herramientas", tags=["Herramientas del agente"])


@router.get("")
async def listar() -> list[dict[str, Any]]:
    """Definiciones que el agente le pasa al LLM."""
    return h.definiciones_para_el_llm()


# ------------------------------------------------------------------ búsqueda (solo lectura)


@router.post("/buscar_alojamiento", response_model=h.ResultadoAlojamiento)
async def buscar_alojamiento(e: h.BuscarAlojamientoEntrada, s: AsyncSession = Depends(sesion)):
    return await h.buscar_alojamiento(e, consultas_del_catalogo(s))


@router.post("/buscar_actividades", response_model=h.ResultadoActividades)
async def buscar_actividades(e: h.BuscarActividadesEntrada, s: AsyncSession = Depends(sesion)):
    return await h.buscar_actividades(e, consultas_del_catalogo(s))


@router.post("/fechas_disponibles", response_model=h.ResultadoFechas)
async def fechas_disponibles(
    e: h.FechasDisponiblesEntrada, s: AsyncSession = Depends(sesion), r: Reloj = Depends(reloj)
):
    return await h.fechas_disponibles(e, consultas_del_catalogo(s), r)


# ------------------------------------------------------------------ plan (solo el borrador)


@router.post("/actualizar_preferencias", response_model=h.PlanSalida)
async def actualizar_preferencias(
    e: h.ActualizarPreferenciasEntrada,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
    r: Reloj = Depends(reloj),
):
    planes, sesiones = SqlPlanRepositorio(s), SqlSesionRepositorio(s)
    cambios = e.model_dump(exclude={"plan_id"}, exclude_none=True)
    async with s.begin():
        await cu.actualizar_preferencias(actor, e.plan_id, cambios, planes, sesiones)
        plan, ses = await cu.ver_plan(actor, e.plan_id, planes, sesiones)
    return h.vista_plan(plan, ses, r.ahora())


@router.post("/ver_plan", response_model=h.PlanSalida)
async def ver_plan(
    e: h.VerPlanEntrada,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
    r: Reloj = Depends(reloj),
):
    plan, ses = await cu.ver_plan(actor, e.plan_id, SqlPlanRepositorio(s), SqlSesionRepositorio(s))
    return h.vista_plan(plan, ses, r.ahora())


@router.post("/agregar_alojamiento", response_model=h.PlanSalida)
async def agregar_alojamiento(
    e: h.AgregarAlojamientoEntrada,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
    r: Reloj = Depends(reloj),
):
    planes, sesiones = SqlPlanRepositorio(s), SqlSesionRepositorio(s)
    async with s.begin():
        await cu.agregar_alojamiento(
            actor, e.plan_id, e.servicio_id, e.llegada, e.salida, e.personas, planes, verificador_de_precios(s)
        )
        plan, ses = await cu.ver_plan(actor, e.plan_id, planes, sesiones)
    return h.vista_plan(plan, ses, r.ahora())


@router.post("/agregar_actividad", response_model=h.PlanSalida)
async def agregar_actividad(
    e: h.AgregarActividadEntrada,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
    r: Reloj = Depends(reloj),
):
    planes, sesiones = SqlPlanRepositorio(s), SqlSesionRepositorio(s)
    async with s.begin():
        await cu.agregar_actividad(
            actor, e.plan_id, e.servicio_id, e.fecha, e.hora, e.personas, planes, verificador_de_precios(s)
        )
        plan, ses = await cu.ver_plan(actor, e.plan_id, planes, sesiones)
    return h.vista_plan(plan, ses, r.ahora())


@router.post("/quitar_del_plan", response_model=h.PlanSalida)
async def quitar_del_plan(
    e: h.QuitarDelPlanEntrada,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
    r: Reloj = Depends(reloj),
):
    planes, sesiones = SqlPlanRepositorio(s), SqlSesionRepositorio(s)
    async with s.begin():
        await cu.quitar_del_plan(actor, e.plan_id, e.item_id, planes)
        plan, ses = await cu.ver_plan(actor, e.plan_id, planes, sesiones)
    return h.vista_plan(plan, ses, r.ahora())


@router.post("/cotizar_plan", response_model=h.ResultadoCotizacion)
async def cotizar_plan(
    e: h.CotizarPlanEntrada,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
    politica: PoliticaDeCotizacion = Depends(politica_de_cotizacion),
    r: Reloj = Depends(reloj),
):
    async with s.begin():
        return await h.cotizar_plan(actor, e, SqlPlanRepositorio(s), verificador_de_precios(s), politica, r)


# ------------------------------------------------------------------ sugerencias (upselling)


@router.post("/sugerir_extras", response_model=h.ResultadoSugerencias)
async def sugerir_extras(
    e: h.SugerirExtrasEntrada, actor: Actor = Depends(actor_actual), s: AsyncSession = Depends(sesion)
):
    sugerencias = await cu.sugerir_extras(
        actor, e.plan_id, SqlPlanRepositorio(s), SqlSesionRepositorio(s), consultas_del_catalogo(s)
    )
    return h.sugerencias_a_salida(sugerencias)


@router.post("/descartar_sugerencia", response_model=h.ResultadoSimple)
async def descartar_sugerencia(
    e: h.DescartarSugerenciaEntrada, actor: Actor = Depends(actor_actual), s: AsyncSession = Depends(sesion)
):
    async with s.begin():
        await cu.descartar_sugerencia(actor, e.plan_id, e.servicio_id, SqlPlanRepositorio(s))
    return h.ResultadoSimple(herramienta="descartar_sugerencia", detalle="No se volverá a sugerir")
