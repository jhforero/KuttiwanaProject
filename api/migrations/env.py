import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from kuttiwana.config import get_settings


def _ejecutar(conexion) -> None:
    context.configure(connection=conexion, target_metadata=None)
    with context.begin_transaction():
        context.run_migrations()


async def _online() -> None:
    motor = create_async_engine(get_settings().database_url)
    async with motor.connect() as conexion:
        await conexion.run_sync(_ejecutar)
    await motor.dispose()


asyncio.run(_online())
