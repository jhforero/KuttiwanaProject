"""Proyectores: mantienen el modelo de lectura del Catálogo a partir de eventos (ADR-0017).

Solo los proyectores escriben en las tablas `lectura_*`. Son idempotentes y el modelo de lectura
se puede reconstruir volviendo a procesar los eventos.
"""

from __future__ import annotations

import json
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog.adapters.outbound.repositorios_sql import SqlTemporadasRepositorio
from kuttiwana.shared.errores import ReglaDeNegocioViolada
from kuttiwana.shared.eventos import EventoDeDominio


async def proyectar_servicio(session: AsyncSession, evento: EventoDeDominio) -> None:
    d = evento.datos
    proveedor = (
        await session.execute(
            text("SELECT nombre, rnt, habilitado FROM catalog.proveedores_habilitados WHERE proveedor_id = :id"),
            {"id": d["proveedor_id"]},
        )
    ).first()
    ficha = {
        **d,
        "proveedor_nombre": proveedor.nombre if proveedor else None,
        "proveedor_rnt": proveedor.rnt if proveedor else None,
    }
    visible = d["estado"] == "PUBLICADO" and bool(proveedor and proveedor.habilitado)
    await session.execute(
        text(
            "INSERT INTO catalog.lectura_ficha_servicio "
            "(servicio_id, proveedor_id, categoria, zona, capacidad, visible, ficha) "
            "VALUES (:id, :proveedor_id, :categoria, :zona, :capacidad, :visible, CAST(:ficha AS jsonb)) "
            "ON CONFLICT (servicio_id) DO UPDATE SET proveedor_id = EXCLUDED.proveedor_id, "
            "categoria = EXCLUDED.categoria, zona = EXCLUDED.zona, capacidad = EXCLUDED.capacidad, "
            "visible = EXCLUDED.visible, ficha = EXCLUDED.ficha, actualizado_en = now()"
        ),
        {
            "id": d["id"],
            "proveedor_id": d["proveedor_id"],
            "categoria": d["categoria"],
            "zona": d["zona"],
            "capacidad": d["capacidad"],
            "visible": visible,
            "ficha": json.dumps(ficha, ensure_ascii=False),
        },
    )


async def proyectar_disponibilidad(session: AsyncSession, evento: EventoDeDominio) -> None:
    calendario = await SqlTemporadasRepositorio(session).obtener()
    if calendario is None:
        raise ReglaDeNegocioViolada("No hay temporadas definidas para proyectar la disponibilidad")
    filas = []
    for e in evento.datos["entradas"]:
        fecha = date.fromisoformat(e["fecha"])
        disponible = e["disponible"] if e["hora"] == "" else (e["cupos"] or 0) > 0
        filas.append(
            {
                "servicio_id": evento.datos["servicio_id"],
                "fecha": fecha,
                "hora": e["hora"],
                "temporada": calendario.temporada_de(fecha),
                "disponible": bool(disponible),
                "cupos": e["cupos"],
            }
        )
    await session.execute(
        text(
            "INSERT INTO catalog.lectura_disponibilidad (servicio_id, fecha, hora, temporada, disponible, cupos) "
            "VALUES (:servicio_id, :fecha, :hora, :temporada, :disponible, :cupos) "
            "ON CONFLICT (servicio_id, fecha, hora) DO UPDATE SET temporada = EXCLUDED.temporada, "
            "disponible = EXCLUDED.disponible, cupos = EXCLUDED.cupos"
        ),
        filas,
    )


async def mostrar_servicios_del_proveedor(session: AsyncSession, evento: EventoDeDominio) -> None:
    await session.execute(
        text(
            "UPDATE catalog.lectura_ficha_servicio SET visible = (ficha ->> 'estado' = 'PUBLICADO'), "
            "ficha = ficha || jsonb_build_object('proveedor_nombre', CAST(:nombre AS text), "
            "'proveedor_rnt', CAST(:rnt AS text)), actualizado_en = now() WHERE proveedor_id = :id"
        ),
        {"id": evento.datos["proveedor_id"], "nombre": evento.datos["nombre"], "rnt": evento.datos["rnt"]},
    )


async def ocultar_servicios_del_proveedor(session: AsyncSession, evento: EventoDeDominio) -> None:
    await session.execute(
        text(
            "UPDATE catalog.lectura_ficha_servicio SET visible = false, actualizado_en = now() "
            "WHERE proveedor_id = :id"
        ),
        {"id": evento.datos["proveedor_id"]},
    )
