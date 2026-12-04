"""Casos de uso del módulo Proveedores."""

from __future__ import annotations

from dataclasses import dataclass

from kuttiwana.providers.application.puertos import ProveedorRepositorio, RegistroNacionalDeTurismo
from kuttiwana.providers.domain.proveedor import Proveedor, RolProveedor
from kuttiwana.shared.actor import Actor, Rol
from kuttiwana.shared.errores import AccesoDenegado, Conflicto, NoEncontrado


@dataclass(frozen=True)
class RegistrarProveedor:
    id: str
    rol: RolProveedor
    nombre: str
    tipo_persona: str
    rnt: str
    documentos: set[str]


async def registrar_proveedor(actor: Actor, cmd: RegistrarProveedor, repo: ProveedorRepositorio) -> Proveedor:
    # Un proveedor se registra a sí mismo; el administrador puede registrar a cualquiera.
    if actor.rol is Rol.VIAJERO or (actor.rol is Rol.PROVEEDOR and actor.id != cmd.id):
        raise AccesoDenegado("Un proveedor solo puede registrarse a sí mismo")
    if await repo.obtener(cmd.id) is not None:
        raise Conflicto(f"Ya existe el proveedor {cmd.id}")
    proveedor = Proveedor.registrar(cmd.id, cmd.rol, cmd.nombre, cmd.tipo_persona, cmd.rnt, cmd.documentos)
    await repo.agregar(proveedor)
    return proveedor


async def verificar_proveedor(
    actor: Actor, proveedor_id: str, repo: ProveedorRepositorio, rnt: RegistroNacionalDeTurismo
) -> Proveedor:
    actor.exigir_admin()
    proveedor = await _obtener(repo, proveedor_id)
    proveedor.verificar(await rnt.consultar(proveedor.rnt))
    await repo.actualizar(proveedor)
    return proveedor


async def suspender_proveedor(actor: Actor, proveedor_id: str, motivo: str, repo: ProveedorRepositorio) -> Proveedor:
    actor.exigir_admin()
    proveedor = await _obtener(repo, proveedor_id)
    proveedor.suspender(motivo)
    await repo.actualizar(proveedor)
    return proveedor


async def consultar_proveedor(proveedor_id: str, repo: ProveedorRepositorio) -> Proveedor:
    return await _obtener(repo, proveedor_id)


async def _obtener(repo: ProveedorRepositorio, proveedor_id: str) -> Proveedor:
    proveedor = await repo.obtener(proveedor_id)
    if proveedor is None:
        raise NoEncontrado(f"No existe el proveedor {proveedor_id}")
    return proveedor
