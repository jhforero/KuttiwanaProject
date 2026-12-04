"""Endpoints HTTP del módulo Proveedores (adaptador de entrada)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.providers.adapters.outbound.repositorio_sql import SqlProveedorRepositorio
from kuttiwana.providers.adapters.outbound.rnt_simulado import RegistroNacionalDeTurismoSimulado
from kuttiwana.providers.application import casos_de_uso as cu
from kuttiwana.providers.domain.proveedor import Proveedor, RolProveedor
from kuttiwana.shared.actor import Actor
from kuttiwana.shared.http import actor_actual, despachar_ahora, sesion

router = APIRouter(prefix="/proveedores", tags=["Proveedores"])


class RegistroEntrada(BaseModel):
    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9-]+$")
    rol: RolProveedor
    nombre: str = Field(min_length=1, max_length=120)
    tipo_persona: str = Field(default="persona", max_length=30)
    rnt: str = Field(min_length=1, max_length=40)
    documentos: set[str] = Field(default_factory=set)


class SuspensionEntrada(BaseModel):
    motivo: str = Field(min_length=1, max_length=300)


class ProveedorSalida(BaseModel):
    id: str
    rol: str
    nombre: str
    rnt: str
    estado: str
    motivo: str | None
    documentos_faltantes: list[str]

    @classmethod
    def de(cls, p: Proveedor) -> ProveedorSalida:
        return cls(
            id=p.id,
            rol=p.rol.value,
            nombre=p.nombre,
            rnt=p.rnt,
            estado=p.estado.value,
            motivo=p.motivo,
            documentos_faltantes=sorted(p.documentos_faltantes()),
        )


@router.post("", status_code=201, response_model=ProveedorSalida)
async def registrar(
    entrada: RegistroEntrada,
    request: Request,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
) -> ProveedorSalida:
    async with s.begin():
        p = await cu.registrar_proveedor(
            actor, cu.RegistrarProveedor(**entrada.model_dump()), SqlProveedorRepositorio(s)
        )
    await despachar_ahora(request)
    return ProveedorSalida.de(p)


@router.get("/{proveedor_id}", response_model=ProveedorSalida)
async def consultar(proveedor_id: str, s: AsyncSession = Depends(sesion)) -> ProveedorSalida:
    return ProveedorSalida.de(await cu.consultar_proveedor(proveedor_id, SqlProveedorRepositorio(s)))


@router.post("/{proveedor_id}/verificacion", response_model=ProveedorSalida)
async def verificar(
    proveedor_id: str, request: Request, actor: Actor = Depends(actor_actual), s: AsyncSession = Depends(sesion)
) -> ProveedorSalida:
    async with s.begin():
        p = await cu.verificar_proveedor(
            actor, proveedor_id, SqlProveedorRepositorio(s), RegistroNacionalDeTurismoSimulado()
        )
    await despachar_ahora(request)
    return ProveedorSalida.de(p)


@router.post("/{proveedor_id}/suspension", response_model=ProveedorSalida)
async def suspender(
    proveedor_id: str,
    entrada: SuspensionEntrada,
    request: Request,
    actor: Actor = Depends(actor_actual),
    s: AsyncSession = Depends(sesion),
) -> ProveedorSalida:
    async with s.begin():
        p = await cu.suspender_proveedor(actor, proveedor_id, entrada.motivo, SqlProveedorRepositorio(s))
    await despachar_ahora(request)
    return ProveedorSalida.de(p)
