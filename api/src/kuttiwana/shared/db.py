"""Infraestructura de base de datos compartida: motor y fábrica de sesiones (ADR-0012)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine


def crear_motor(database_url: str) -> AsyncEngine:
    return create_async_engine(database_url, pool_pre_ping=True)


def crear_fabrica_de_sesiones(motor: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(motor, expire_on_commit=False)
