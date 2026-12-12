"""Punto de composición de la aplicación: conecta módulos, adaptadores y despachador."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from kuttiwana import catalog, planning, providers
from kuttiwana.catalog.adapters.inbound import eventos as eventos_catalogo
from kuttiwana.catalog.adapters.inbound.http import router as catalogo_router
from kuttiwana.config import Settings, get_settings
from kuttiwana.planning.adapters.inbound.app_http import router as planificacion_router
from kuttiwana.planning.adapters.inbound.herramientas_http import router as herramientas_router
from kuttiwana.providers.adapters.inbound.http import router as proveedores_router
from kuttiwana.shared.db import crear_fabrica_de_sesiones, crear_motor
from kuttiwana.shared.http import registrar_manejadores_de_errores
from kuttiwana.shared.outbox import Despachador
from kuttiwana.shared.reloj import Reloj, RelojDelSistema

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def crear_app(
    ajustes: Settings | None = None, despachador_en_segundo_plano: bool = True, reloj: Reloj | None = None
) -> FastAPI:
    ajustes = ajustes or get_settings()

    @contextlib.asynccontextmanager
    async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
        motor = crear_motor(ajustes.database_url)
        fabrica = crear_fabrica_de_sesiones(motor)
        despachador = Despachador(fabrica, esquemas_con_outbox=[providers.ESQUEMA, catalog.ESQUEMA, planning.ESQUEMA])
        eventos_catalogo.registrar_suscripciones(despachador)
        app.state.fabrica_sesiones = fabrica
        app.state.despachador = despachador
        app.state.reloj = reloj or RelojDelSistema()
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
        version="0.4.0",
        description="Monolito modular: Proveedores, Catálogo, Planificación y herramientas del agente.",
        lifespan=ciclo_de_vida,
    )
    registrar_manejadores_de_errores(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=ajustes.cors_origenes_regex,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type", "X-Demo-Actor"],
    )
    app.include_router(proveedores_router)
    app.include_router(catalogo_router)
    app.include_router(planificacion_router)
    app.include_router(herramientas_router)

    @app.get("/salud", tags=["Operación"])
    async def salud() -> dict[str, str]:
        async with app.state.fabrica_sesiones() as s:
            await s.execute(text("SELECT 1"))
        return {"estado": "ok"}

    return app


app = crear_app()
