"""Piezas HTTP compartidas: actor de la petición, sesión, despacho y traducción de errores."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from kuttiwana.config import get_settings
from kuttiwana.shared.actor import Actor
from kuttiwana.shared.errores import AccesoDenegado, Conflicto, NoEncontrado, ReglaDeNegocioViolada
from kuttiwana.shared.outbox import Despachador

log = logging.getLogger("kuttiwana.http")


def actor_actual(x_demo_actor: str | None = Header(default=None)) -> Actor:
    """Adaptador FixedActor del MVP (ADR-0018). Reemplazable por autenticación real."""
    ajustes = get_settings()
    texto = x_demo_actor if (x_demo_actor and ajustes.allow_demo_actor_header) else ajustes.demo_actor
    try:
        return Actor.desde_texto(texto)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


async def sesion(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.fabrica_sesiones() as s:
        yield s


async def despachar_ahora(request: Request) -> None:
    """Despacho inmediato tras el commit: lectura consistente para quien acaba de escribir.

    Si falla, el despachador en segundo plano lo reintenta; la petición no falla por eso.
    """
    despachador: Despachador = request.app.state.despachador
    try:
        await despachador.despachar_pendientes()
    except Exception:  # noqa: BLE001
        log.exception("Despacho inmediato falló; queda pendiente para el despachador en segundo plano")


def registrar_manejadores_de_errores(app: FastAPI) -> None:
    def _respuesta(codigo: int):
        async def manejador(_: Request, exc: Exception) -> JSONResponse:
            return JSONResponse(status_code=codigo, content={"error": type(exc).__name__, "detalle": str(exc)})

        return manejador

    app.add_exception_handler(NoEncontrado, _respuesta(404))
    app.add_exception_handler(Conflicto, _respuesta(409))
    app.add_exception_handler(ReglaDeNegocioViolada, _respuesta(422))
    app.add_exception_handler(AccesoDenegado, _respuesta(403))
