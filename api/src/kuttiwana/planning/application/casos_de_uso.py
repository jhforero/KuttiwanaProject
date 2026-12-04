"""Casos de uso de Planificación (subdominio núcleo).

Los usan dos adaptadores de entrada: las herramientas del agente y los endpoints de la app.
El catálogo se usa a través de su API pública (lenguaje publicado, mapa de contextos §3):
el verificador (modelo de escritura) para agregar y cotizar, y las consultas (modelo de lectura)
para sugerir.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from kuttiwana.catalog import CatalogoConsultas, ContenidoDeProveedor, CriteriosActividad, VerificadorDePrecios
from kuttiwana.planning.application.puertos import PlanRepositorio, PoliticaDeCotizacion, SesionRepositorio
from kuttiwana.planning.domain.plan import Cotizacion, ItemPlan, Plan, PrecioDeItem
from kuttiwana.planning.domain.sesion import SesionConversacional
from kuttiwana.shared.actor import Actor, Rol
from kuttiwana.shared.dinero import Dinero
from kuttiwana.shared.errores import AccesoDenegado, NoEncontrado, ReglaDeNegocioViolada
from kuttiwana.shared.reloj import Reloj


def _id(prefijo: str) -> str:
    return f"{prefijo}-{uuid.uuid4().hex[:12]}"


def _exigir_viajero_del_plan(actor: Actor, plan: Plan) -> None:
    if actor.rol is Rol.ADMIN:
        return
    if actor.rol is Rol.VIAJERO and actor.id == plan.viajero_id:
        return
    raise AccesoDenegado("Solo el viajero dueño del plan puede hacer esto")


async def _plan(actor: Actor, plan_id: str, planes: PlanRepositorio) -> Plan:
    plan = await planes.obtener(plan_id)
    if plan is None:
        raise NoEncontrado(f"No existe el plan {plan_id}")
    _exigir_viajero_del_plan(actor, plan)
    return plan


# ------------------------------------------------------------------ sesión


@dataclass(frozen=True)
class SesionIniciada:
    sesion: SesionConversacional
    plan: Plan


async def iniciar_sesion(
    actor: Actor, viajero_id: str | None, sesiones: SesionRepositorio, planes: PlanRepositorio
) -> SesionIniciada:
    if actor.rol is Rol.VIAJERO:
        viajero_id = actor.id
    elif actor.rol is not Rol.ADMIN:
        raise AccesoDenegado("Solo un viajero puede iniciar una sesión de planificación")
    if not viajero_id:
        raise ReglaDeNegocioViolada("Falta el viajero de la sesión")
    sesion_id, plan_id = _id("ses"), _id("plan")
    plan = Plan(id=plan_id, sesion_id=sesion_id, viajero_id=viajero_id)
    sesion = SesionConversacional(id=sesion_id, viajero_id=viajero_id, plan_id=plan_id)
    await planes.agregar(plan)
    await sesiones.agregar(sesion)
    return SesionIniciada(sesion, plan)


async def ver_plan(actor: Actor, plan_id: str, planes: PlanRepositorio, sesiones: SesionRepositorio):
    plan = await _plan(actor, plan_id, planes)
    return plan, await sesiones.obtener_por_plan(plan_id)


async def actualizar_preferencias(
    actor: Actor, plan_id: str, cambios: dict, planes: PlanRepositorio, sesiones: SesionRepositorio
) -> SesionConversacional:
    await _plan(actor, plan_id, planes)
    sesion = await sesiones.obtener_por_plan(plan_id)
    if sesion is None:
        raise NoEncontrado(f"No hay sesión para el plan {plan_id}")
    if cambios.get("intereses") is not None:
        cambios["intereses"] = tuple(cambios["intereses"])
    sesion.actualizar_preferencias(**cambios)
    await sesiones.actualizar(sesion)
    return sesion


# ------------------------------------------------------------------ ítems


async def agregar_alojamiento(
    actor: Actor,
    plan_id: str,
    servicio_id: str,
    llegada: date,
    salida: date,
    personas: int,
    planes: PlanRepositorio,
    verificador: VerificadorDePrecios,
) -> ItemPlan:
    plan = await _plan(actor, plan_id, planes)
    precio = await verificador.alojamiento(servicio_id, llegada, salida, personas)
    if not precio.disponible:
        raise ReglaDeNegocioViolada(f"No se puede agregar: {precio.motivo}")
    item = plan.agregar_alojamiento(
        _id("item"), servicio_id, precio.nombre, llegada, salida, personas, precio.sugerencias
    )
    await planes.actualizar(plan)
    return item


async def agregar_actividad(
    actor: Actor,
    plan_id: str,
    servicio_id: str,
    fecha: date,
    hora: str,
    personas: int,
    planes: PlanRepositorio,
    verificador: VerificadorDePrecios,
) -> ItemPlan:
    plan = await _plan(actor, plan_id, planes)
    precio = await verificador.actividad(servicio_id, fecha, hora, personas)
    if not precio.disponible:
        raise ReglaDeNegocioViolada(f"No se puede agregar: {precio.motivo}")
    item = plan.agregar_actividad(_id("item"), servicio_id, precio.nombre, fecha, hora, personas)
    await planes.actualizar(plan)
    return item


async def quitar_del_plan(actor: Actor, plan_id: str, item_id: str, planes: PlanRepositorio) -> ItemPlan:
    plan = await _plan(actor, plan_id, planes)
    item = plan.quitar(item_id)
    await planes.actualizar(plan)
    return item


async def descartar_sugerencia(actor: Actor, plan_id: str, servicio_id: str, planes: PlanRepositorio) -> None:
    plan = await _plan(actor, plan_id, planes)
    plan.descartar_sugerencia(servicio_id)
    await planes.actualizar(plan)


# ------------------------------------------------------------------ cotización y confirmación


async def cotizar_plan(
    actor: Actor,
    plan_id: str,
    planes: PlanRepositorio,
    verificador: VerificadorDePrecios,
    politica: PoliticaDeCotizacion,
    reloj: Reloj,
) -> Cotizacion:
    """Verifica cada ítem contra el modelo de escritura del catálogo y congela los precios.

    Si algún ítem ya no está disponible, lanza ItemsNoDisponibles con los motivos, para que
    el agente ofrezca alternativas.
    """
    plan = await _plan(actor, plan_id, planes)
    precios: dict[str, PrecioDeItem] = {}
    for i in plan.items:
        p = (
            await verificador.alojamiento(i.servicio_id, i.desde, i.hasta, i.personas)
            if i.esencial
            else await verificador.actividad(i.servicio_id, i.desde, i.hora, i.personas)
        )
        precios[i.id] = PrecioDeItem(
            item_id=i.id,
            disponible=p.disponible,
            subtotal=Dinero(p.subtotal_centavos) if p.disponible else None,
            politica_cancelacion=p.politica_cancelacion,
            motivo=p.motivo,
        )
    cotizacion = plan.cotizar(
        _id("cot"), precios, politica.tarifa_servicio_puntos_basicos, reloj.ahora(), politica.vigencia
    )
    await planes.actualizar(plan)
    return cotizacion


async def confirmar_plan(actor: Actor, plan_id: str, planes: PlanRepositorio, reloj: Reloj) -> Plan:
    """Acción del viajero en pantalla (ADR-0007). No está disponible como herramienta del agente."""
    plan = await _plan(actor, plan_id, planes)
    plan.confirmar(reloj.ahora())
    await planes.actualizar(plan)
    return plan


# ------------------------------------------------------------------ sugerencias (upselling, H3)


@dataclass(frozen=True)
class Sugerencia:
    servicio_id: str
    fecha: date
    horas: tuple[str, ...]
    precio_referencia_total_centavos: int
    motivo: str
    contenido: ContenidoDeProveedor


async def sugerir_extras(
    actor: Actor,
    plan_id: str,
    planes: PlanRepositorio,
    sesiones: SesionRepositorio,
    catalogo: CatalogoConsultas,
    limite: int = 3,
) -> list[Sugerencia]:
    """Actividades con cupo durante el viaje que no estén en el plan ni hayan sido descartadas.

    Primero las que el proveedor del alojamiento relaciona; luego las que coinciden con los
    intereses del viajero; luego las más económicas.
    """
    plan = await _plan(actor, plan_id, planes)
    rango = plan.rango_del_viaje()
    if rango is None:
        return []
    sesion = await sesiones.obtener_por_plan(plan_id)
    intereses = sesion.preferencias.intereses if sesion else ()
    excluidas = {i.servicio_id for i in plan.items} | plan.sugerencias_descartadas
    relacionadas = plan.relacionados()

    mejores: dict[str, tuple[tuple, Sugerencia]] = {}
    dia = rango[0]
    while dia <= rango[1]:
        criterios = CriteriosActividad(fecha=dia, personas=plan.personas_del_viaje(), intereses=intereses, limite=50)
        for o in await catalogo.buscar_actividades(criterios):
            if o.servicio_id in excluidas or o.servicio_id in mejores:
                continue
            relacionada = o.servicio_id in relacionadas
            motivo = (
                "El anfitrión la recomienda junto a tu alojamiento"
                if relacionada
                else (f"Coincide con: {', '.join(o.coincidencias)}" if o.coincidencias else "Disponible en tu viaje")
            )
            orden = (not relacionada, -len(o.coincidencias), o.precio_referencia_total_centavos)
            mejores[o.servicio_id] = (
                orden,
                Sugerencia(
                    servicio_id=o.servicio_id,
                    fecha=dia,
                    horas=tuple(s.hora for s in o.salidas),
                    precio_referencia_total_centavos=o.precio_referencia_total_centavos,
                    motivo=motivo,
                    contenido=o.contenido,
                ),
            )
        dia += timedelta(days=1)
    return [s for _, s in sorted(mejores.values(), key=lambda x: x[0])][:limite]
