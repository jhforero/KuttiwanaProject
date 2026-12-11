"""Repositorios del lado de escritura del Catálogo sobre PostgreSQL (esquema catalog)."""

from __future__ import annotations

import json
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.catalog.domain.servicio import EntradaDisponibilidad, Servicio
from kuttiwana.catalog.domain.temporadas import CalendarioDeTemporadas, RangoAnual, Temporada
from kuttiwana.shared.errores import Conflicto
from kuttiwana.shared.eventos import EventoDeDominio
from kuttiwana.shared.outbox import registrar_eventos

ESQUEMA = "catalog"


class SqlServicioRepositorio:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def obtener(self, servicio_id: str) -> Servicio | None:
        fila = (
            await self._s.execute(
                text("SELECT datos, version FROM catalog.servicios WHERE id = :id"), {"id": servicio_id}
            )
        ).first()
        return Servicio.desde_instantanea(fila.datos, fila.version) if fila else None

    async def agregar(self, servicio: Servicio) -> None:
        await self._s.execute(
            text(
                "INSERT INTO catalog.servicios (id, proveedor_id, categoria, estado, datos, version) "
                "VALUES (:id, :proveedor_id, :categoria, :estado, CAST(:datos AS jsonb), 1)"
            ),
            {
                "id": servicio.id,
                "proveedor_id": servicio.proveedor_id,
                "categoria": servicio.categoria.value,
                "estado": servicio.estado.value,
                "datos": json.dumps(servicio.instantanea(), ensure_ascii=False),
            },
        )
        servicio.version = 1
        await registrar_eventos(self._s, ESQUEMA, servicio.extraer_eventos())

    async def actualizar(self, servicio: Servicio) -> None:
        r = await self._s.execute(
            text(
                "UPDATE catalog.servicios SET estado = :estado, datos = CAST(:datos AS jsonb), version = version + 1 "
                "WHERE id = :id AND version = :version"
            ),
            {
                "id": servicio.id,
                "estado": servicio.estado.value,
                "datos": json.dumps(servicio.instantanea(), ensure_ascii=False),
                "version": servicio.version,
            },
        )
        if r.rowcount != 1:
            raise Conflicto(f"El servicio {servicio.id} cambió mientras lo editabas; vuelve a intentarlo")
        servicio.version += 1
        await registrar_eventos(self._s, ESQUEMA, servicio.extraer_eventos())


class SqlCalendarioRepositorio:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def obtener(self, servicio_id: str, desde: date, hasta: date) -> list[EntradaDisponibilidad]:
        filas = (
            await self._s.execute(
                text(
                    "SELECT fecha, hora, disponible, cupos FROM catalog.calendario "
                    "WHERE servicio_id = :id AND fecha BETWEEN :desde AND :hasta ORDER BY fecha, hora"
                ),
                {"id": servicio_id, "desde": desde, "hasta": hasta},
            )
        ).all()
        return [EntradaDisponibilidad(f.fecha, f.hora, f.disponible, f.cupos) for f in filas]

    async def guardar(
        self, servicio_id: str, entradas: list[EntradaDisponibilidad], evento: EventoDeDominio
    ) -> None:
        await self._s.execute(
            text(
                "INSERT INTO catalog.calendario (servicio_id, fecha, hora, disponible, cupos) "
                "VALUES (:servicio_id, :fecha, :hora, :disponible, :cupos) "
                "ON CONFLICT (servicio_id, fecha, hora) "
                "DO UPDATE SET disponible = EXCLUDED.disponible, cupos = EXCLUDED.cupos"
            ),
            [
                {"servicio_id": servicio_id, "fecha": e.fecha, "hora": e.hora, "disponible": e.disponible,
                 "cupos": e.cupos}
                for e in entradas
            ],
        )
        await registrar_eventos(self._s, ESQUEMA, [evento])


class SqlTemporadasRepositorio:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def obtener(self) -> CalendarioDeTemporadas | None:
        filas = (await self._s.execute(text("SELECT * FROM catalog.temporadas ORDER BY id"))).all()
        if not filas:
            return None
        por_defecto = next((f.id for f in filas if f.es_por_defecto), filas[0].id)
        return CalendarioDeTemporadas(
            temporadas=tuple(
                Temporada(f.id, f.nombre, tuple(RangoAnual(r["desde"], r["hasta"]) for r in f.rangos))
                for f in filas
            ),
            por_defecto=por_defecto,
        )

    async def reemplazar(self, calendario: CalendarioDeTemporadas) -> None:
        await self._s.execute(text("DELETE FROM catalog.temporadas"))
        await self._s.execute(
            text(
                "INSERT INTO catalog.temporadas (id, nombre, rangos, es_por_defecto) "
                "VALUES (:id, :nombre, CAST(:rangos AS jsonb), :defecto)"
            ),
            [
                {
                    "id": t.id,
                    "nombre": t.nombre,
                    "rangos": json.dumps([{"desde": r.desde, "hasta": r.hasta} for r in t.rangos]),
                    "defecto": t.id == calendario.por_defecto,
                }
                for t in calendario.temporadas
            ],
        )


class SqlProveedoresHabilitados:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def esta_habilitado(self, proveedor_id: str) -> bool:
        fila = (
            await self._s.execute(
                text("SELECT habilitado FROM catalog.proveedores_habilitados WHERE proveedor_id = :id"),
                {"id": proveedor_id},
            )
        ).first()
        return bool(fila and fila.habilitado)

    async def habilitar(self, proveedor_id: str, nombre: str, rnt: str) -> None:
        await self._s.execute(
            text(
                "INSERT INTO catalog.proveedores_habilitados (proveedor_id, nombre, rnt, habilitado) "
                "VALUES (:id, :nombre, :rnt, true) ON CONFLICT (proveedor_id) DO UPDATE SET "
                "nombre = EXCLUDED.nombre, rnt = EXCLUDED.rnt, habilitado = true, actualizado_en = now()"
            ),
            {"id": proveedor_id, "nombre": nombre, "rnt": rnt},
        )

    async def deshabilitar(self, proveedor_id: str) -> None:
        await self._s.execute(
            text(
                "UPDATE catalog.proveedores_habilitados SET habilitado = false, actualizado_en = now() "
                "WHERE proveedor_id = :id"
            ),
            {"id": proveedor_id},
        )
