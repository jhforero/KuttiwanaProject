"""Punto de composición de la aplicación: conecta módulos, adaptadores y despachador."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI
from sqlalchemy import text

from kuttiwana import catalog, providers
from kuttiwana.catalog.adapters.inbound import eventos as eventos_catalogo
from kuttiwana.catalog.adapters.inbound.http import router as catalogo_router
from kuttiwana.config import Settings, get_settings
from kuttiwana.planning.adapters.inbound.herramientas_http import router as herramientas_router
from kuttiwana.providers.adapters.inbound.http import router as proveedores_router
from kuttiwana.shared.db import crear_fabrica_de_sesiones, crear_motor
from kuttiwana.shared.http import registrar_manejadores_de_errores
from kuttiwana.shared.outbox import Despachador

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def crear_app(ajustes: Settings | None = None, despachador_en_segundo_plano: bool = True) -> FastAPI:
    ajustes = ajustes or get_settings()

    @contextlib.asynccontextmanager
    async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
        motor = crear_motor(ajustes.database_url)
        fabrica = crear_fabrica_de_sesiones(motor)
        despachador = Despachador(fabrica, esquemas_con_outbox=[providers.ESQUEMA, catalog.ESQUEMA])
        eventos_catalogo.registrar_suscripciones(despachador)
        app.state.fabrica_sesiones = fabrica
        app.state.despachador = despachador
        tarea = (
            asyncio.create_task(despachador.ejecutar_en_segundo_plano(ajustes.outbox_poll_seconds))
            if despachador_en_segundo_plano
            else None
        )
        try:
            yield
        finally:
            if tarea:
                tarea.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await tarea
            await motor.dispose()

    app = FastAPI(
        title="Kuttiwana API",
        version="0.2.0-dev",
        description="Monolito modular: Proveedores, Catálogo y herramientas del agente (walking skeleton).",
        lifespan=ciclo_de_vida,
    )
    registrar_manejadores_de_errores(app)
    app.include_router(proveedores_router)
    app.include_router(catalogo_router)
    app.include_router(herramientas_router)

    @app.get("/salud", tags=["Operación"])
    async def salud() -> dict[str, str]:
        async with app.state.fabrica_sesiones() as s:
            await s.execute(text("SELECT 1"))
        return {"estado": "ok"}

    return app


app = crear_app()
