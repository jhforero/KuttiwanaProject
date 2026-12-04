"""Repositorio de proveedores sobre PostgreSQL (esquema providers)."""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.providers.domain.proveedor import Estado, Proveedor, RolProveedor
from kuttiwana.shared.errores import Conflicto
from kuttiwana.shared.outbox import registrar_eventos

ESQUEMA = "providers"


class SqlProveedorRepositorio:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def obtener(self, proveedor_id: str) -> Proveedor | None:
        fila = (
            await self._s.execute(text("SELECT * FROM providers.proveedores WHERE id = :id"), {"id": proveedor_id})
        ).first()
        if fila is None:
            return None
        return Proveedor(
            id=fila.id,
            rol=RolProveedor(fila.rol),
            nombre=fila.nombre,
            tipo_persona=fila.tipo_persona,
            rnt=fila.rnt,
            documentos=frozenset(fila.documentos),
            estado=Estado(fila.estado),
            motivo=fila.motivo,
            version=fila.version,
        )

    async def agregar(self, p: Proveedor) -> None:
        await self._s.execute(
            text(
                "INSERT INTO providers.proveedores "
                "(id, rol, nombre, tipo_persona, rnt, estado, documentos, motivo, version) "
                "VALUES (:id, :rol, :nombre, :tipo_persona, :rnt, :estado, CAST(:documentos AS jsonb), :motivo, 1)"
            ),
            self._parametros(p),
        )
        p.version = 1
        await registrar_eventos(self._s, ESQUEMA, p.extraer_eventos())

    async def actualizar(self, p: Proveedor) -> None:
        resultado = await self._s.execute(
            text(
                "UPDATE providers.proveedores SET estado = :estado, documentos = CAST(:documentos AS jsonb), "
                "motivo = :motivo, version = version + 1, actualizado_en = now() "
                "WHERE id = :id AND version = :version"
            ),
            {**self._parametros(p), "version": p.version},
        )
        if resultado.rowcount != 1:
            raise Conflicto(f"El proveedor {p.id} cambió mientras se modificaba; intenta de nuevo")
        p.version += 1
        await registrar_eventos(self._s, ESQUEMA, p.extraer_eventos())

    @staticmethod
    def _parametros(p: Proveedor) -> dict:
        return {
            "id": p.id,
            "rol": p.rol.value,
            "nombre": p.nombre,
            "tipo_persona": p.tipo_persona,
            "rnt": p.rnt,
            "estado": p.estado.value,
            "documentos": json.dumps(sorted(p.documentos)),
            "motivo": p.motivo,
        }
