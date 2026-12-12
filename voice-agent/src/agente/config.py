"""Configuración del agente. Lee el .env de la raíz del repositorio (ADR-0020)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_RAIZ = Path(__file__).resolve().parents[3]


class Ajustes(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_RAIZ / ".env", ".env"), extra="ignore", populate_by_name=True
    )

    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")

    # Versión fija del modelo, nunca un alias que cambie solo (ADR-0022)
    modelo: str = Field(default="claude-sonnet-5-5", alias="KUTTIWANA_AGENTE_MODELO")
    max_tokens_respuesta: int = Field(default=1024, alias="KUTTIWANA_AGENTE_MAX_TOKENS")

    api_url: str = Field(default="http://localhost:8000", alias="KUTTIWANA_API_URL")
    viajero_id: str = Field(default="viajero-demo", alias="KUTTIWANA_VIAJERO_ID")

    # LiveKit (voz en la app): el servidor emite tokens temporales; las llaves no salen de la Mac
    livekit_url: str = Field(default="", alias="LIVEKIT_URL")
    livekit_api_key: str = Field(default="", alias="LIVEKIT_API_KEY")
    livekit_api_secret: str = Field(default="", alias="LIVEKIT_API_SECRET")
    nombre_agente_voz: str = Field(default="kutti", alias="KUTTIWANA_AGENTE_VOZ_NOMBRE")

    # Página web (Expo web): orígenes del navegador permitidos. En desarrollo, la Mac y la red local.
    cors_origenes_regex: str = Field(
        default=r"^http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3})(:\d+)?$",
        alias="KUTTIWANA_CORS_ORIGENES_REGEX",
    )

    # Límites de costo y de seguridad por sesión (ADR-0022)
    max_turnos: int = Field(default=40, alias="KUTTIWANA_AGENTE_MAX_TURNOS")
    max_herramientas_por_turno: int = Field(default=8, alias="KUTTIWANA_AGENTE_MAX_HERRAMIENTAS")
    turnos_en_contexto: int = Field(default=6, alias="KUTTIWANA_AGENTE_TURNOS_EN_CONTEXTO")


@lru_cache
def ajustes() -> Ajustes:
    return Ajustes()
