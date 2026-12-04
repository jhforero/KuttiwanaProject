"""Repositorios de Planificación sobre PostgreSQL (esquema planning)."""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.planning.domain.plan import (
    Categoria,
    Cotizacion,
    EstadoPlan,
    ItemPlan,
    LineaCotizacion,
    Plan,
)
from kuttiwana.planning.domain.sesion import Preferencias, SesionConversacional
from kuttiwana.shared.dinero import Dinero
from kuttiwana.shared.errores import Conflicto
from kuttiwana.shared.outbox import registrar_eventos

ESQUEMA = "planning"


# ------------------------------------------------------------------ mapeo plan ↔ JSON


def _fecha(v: str | None) -> date | None:
    return date.fromisoformat(v) if v else None


def _plan_a_json(p: Plan) -> dict[str, Any]:
    c = p.cotizacion
    return {
        "items": [
            {
                "id": i.id, "servicio_id": i.servicio_id, "categoria": i.categoria.value, "nombre": i.nombre,
                "desde": i.desde.isoformat(), "hasta": i.hasta.isoformat() if i.hasta else None,
                "hora": i.hora, "personas": i.personas, "relacionados": list(i.relacionados),
            }
            for i in p.items
        ],
        "cotizacion": None if c is None else {
            "id": c.id,
            "lineas": [
                {"item_id": linea.item_id, "servicio_id": linea.servicio_id, "nombre": linea.nombre,
                 "subtotal_centavos": linea.subtotal.centavos, "politica_cancelacion": linea.politica_cancelacion}
                for linea in c.lineas
            ],
            "subtotal_centavos": c.subtotal.centavos,
            "tarifa_servicio_centavos": c.tarifa_servicio.centavos,
            "total_centavos": c.total.centavos,
            "tarifa_servicio_puntos_basicos": c.tarifa_servicio_puntos_basicos,
            "generada_en": c.generada_en.isoformat(),
            "vence_en": c.vence_en.isoformat(),
        },
        "sugerencias_descartadas": sorted(p.sugerencias_descartadas),
    }


def _plan_de_fila(fila) -> Plan:
    d = fila.datos
    c = d.get("cotizacion")
    return Plan(
        id=fila.id,
        sesion_id=fila.sesion_id,
        viajero_id=fila.viajero_id,
        estado=EstadoPlan(fila.estado),
        version=fila.version,
        sugerencias_descartadas=set(d.get("sugerencias_descartadas", [])),
        items=[
            ItemPlan(
                id=i["id"], servicio_id=i["servicio_id"], categoria=Categoria(i["categoria"]), nombre=i["nombre"],
                desde=_fecha(i["desde"]), hasta=_fecha(i["hasta"]), hora=i["hora"], personas=i["personas"],
                relacionados=tuple(i.get("relacionados", [])),
            )
            for i in d["items"]
        ],
        cotizacion=None if c is None else Cotizacion(
            id=c["id"],
            lineas=tuple(
                LineaCotizacion(linea["item_id"], linea["servicio_id"], linea["nombre"],
                                Dinero(linea["subtotal_centavos"]), linea["politica_cancelacion"])
                for linea in c["lineas"]
            ),
            subtotal=Dinero(c["subtotal_centavos"]),
            tarifa_servicio=Dinero(c["tarifa_servicio_centavos"]),
            total=Dinero(c["total_centavos"]),
            tarifa_servicio_puntos_basicos=c["tarifa_servicio_puntos_basicos"],
            generada_en=datetime.fromisoformat(c["generada_en"]),
            vence_en=datetime.fromisoformat(c["vence_en"]),
        ),
    )


class SqlPlanRepositorio:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def obtener(self, plan_id: str) -> Plan | None:
        fila = (await self._s.execute(text("SELECT * FROM planning.planes WHERE id = :id"), {"id": plan_id})).first()
        return _plan_de_fila(fila) if fila else None

    async def agregar(self, plan: Plan) -> None:
        await self._s.execute(
            text(
                "INSERT INTO planning.planes (id, sesion_id, viajero_id, estado, datos, version) "
                "VALUES (:id, :sesion_id, :viajero_id, :estado, CAST(:datos AS jsonb), 1)"
            ),
            {"id": plan.id, "sesion_id": plan.sesion_id, "viajero_id": plan.viajero_id,
             "estado": plan.estado.value, "datos": json.dumps(_plan_a_json(plan), ensure_ascii=False)},
        )
        plan.version = 1
        await registrar_eventos(self._s, ESQUEMA, plan.extraer_eventos())

    async def actualizar(self, plan: Plan) -> None:
        r = await self._s.execute(
            text(
                "UPDATE planning.planes SET estado = :estado, datos = CAST(:datos AS jsonb), "
                "version = version + 1, actualizado_en = now() WHERE id = :id AND version = :version"
            ),
            {"id": plan.id, "estado": plan.estado.value, "version": plan.version,
             "datos": json.dumps(_plan_a_json(plan), ensure_ascii=False)},
        )
        if r.rowcount != 1:
            raise Conflicto("El plan cambió mientras se modificaba; intenta de nuevo")
        plan.version += 1
        await registrar_eventos(self._s, ESQUEMA, plan.extraer_eventos())


# ------------------------------------------------------------------ sesiones


def _preferencias_a_json(p: Preferencias) -> dict[str, Any]:
    return {
        "destino": p.destino, "llegada": p.llegada.isoformat() if p.llegada else None,
        "salida": p.salida.isoformat() if p.salida else None, "personas": p.personas,
        "acompanantes": p.acompanantes, "presupuesto_noche_cop": p.presupuesto_noche_cop,
        "intereses": list(p.intereses),
    }


class SqlSesionRepositorio:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def obtener_por_plan(self, plan_id: str) -> SesionConversacional | None:
        fila = (
            await self._s.execute(text("SELECT * FROM planning.sesiones WHERE plan_id = :id"), {"id": plan_id})
        ).first()
        if fila is None:
            return None
        p = fila.preferencias
        return SesionConversacional(
            id=fila.id,
            viajero_id=fila.viajero_id,
            plan_id=fila.plan_id,
            version=fila.version,
            preferencias=Preferencias(
                destino=p["destino"], llegada=_fecha(p["llegada"]), salida=_fecha(p["salida"]),
                personas=p["personas"], acompanantes=p["acompanantes"],
                presupuesto_noche_cop=p["presupuesto_noche_cop"], intereses=tuple(p["intereses"]),
            ),
        )

    async def agregar(self, sesion: SesionConversacional) -> None:
        await self._s.execute(
            text(
                "INSERT INTO planning.sesiones (id, viajero_id, plan_id, preferencias, version) "
                "VALUES (:id, :viajero_id, :plan_id, CAST(:preferencias AS jsonb), 1)"
            ),
            {"id": sesion.id, "viajero_id": sesion.viajero_id, "plan_id": sesion.plan_id,
             "preferencias": json.dumps(_preferencias_a_json(sesion.preferencias), ensure_ascii=False)},
        )
        sesion.version = 1

    async def actualizar(self, sesion: SesionConversacional) -> None:
        r = await self._s.execute(
            text(
                "UPDATE planning.sesiones SET preferencias = CAST(:preferencias AS jsonb), version = version + 1, "
                "actualizado_en = now() WHERE id = :id AND version = :version"
            ),
            {"id": sesion.id, "version": sesion.version,
             "preferencias": json.dumps(_preferencias_a_json(sesion.preferencias), ensure_ascii=False)},
        )
        if r.rowcount != 1:
            raise Conflicto("La sesión cambió mientras se modificaba; intenta de nuevo")
        sesion.version += 1
