"""Pruebas de integración contra PostgreSQL real.

Usa la base indicada en KUTTIWANA_TEST_DATABASE_URL (por defecto, kuttiwana_test en localhost).
Con Docker Compose: `docker compose up -d db` y luego `uv run pytest`.
"""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

URL = os.environ.get(
    "KUTTIWANA_TEST_DATABASE_URL", "postgresql+asyncpg://kuttiwana:kuttiwana@localhost:5432/kuttiwana_test"
)
RAIZ_API = Path(__file__).resolve().parents[2]

TABLAS = [
    "providers.proveedores", "providers.outbox",
    "catalog.proveedores_habilitados", "catalog.temporadas", "catalog.servicios", "catalog.calendario",
    "catalog.outbox", "catalog.eventos_procesados", "catalog.lectura_ficha_servicio",
    "catalog.lectura_disponibilidad",
    "planning.sesiones", "planning.planes", "planning.outbox",
]


class RelojAjustable:
    """Reloj de pruebas: permite simular el paso del tiempo (vencimiento de cotizaciones)."""

    def __init__(self) -> None:
        self.momento = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)

    def ahora(self) -> datetime:
        return self.momento

    def avanzar(self, **delta) -> None:
        self.momento += timedelta(**delta)


@pytest.fixture(scope="session", autouse=True)
def esquema():
    entorno = {**os.environ, "KUTTIWANA_DATABASE_URL": URL}
    for paso in (["downgrade", "base"], ["upgrade", "head"]):
        subprocess.run(["alembic", *paso], cwd=RAIZ_API, env=entorno, check=True, capture_output=True)


@pytest.fixture(scope="session")
async def app(esquema):
    os.environ["KUTTIWANA_DATABASE_URL"] = URL
    from kuttiwana.config import Settings
    from kuttiwana.main import crear_app

    aplicacion = crear_app(Settings(database_url=URL), despachador_en_segundo_plano=False, reloj=RelojAjustable())
    async with aplicacion.router.lifespan_context(aplicacion):
        yield aplicacion


@pytest.fixture
def reloj(app) -> RelojAjustable:
    return app.state.reloj


@pytest.fixture(autouse=True)
async def limpiar(app):
    app.state.reloj.momento = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
    motor = create_async_engine(URL)
    async with motor.begin() as c:
        await c.execute(text(f"TRUNCATE {', '.join(TABLAS)}"))
    await motor.dispose()


@pytest.fixture
async def cliente(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://prueba") as c:
        yield c
