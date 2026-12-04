from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración por entorno (12-factor, ADR-0020). Variables con prefijo KUTTIWANA_."""

    model_config = SettingsConfigDict(env_prefix="KUTTIWANA_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://kuttiwana:kuttiwana@localhost:5432/kuttiwana"

    # Identidad del MVP sin autenticación (ADR-0018): "rol:id"
    demo_actor: str = "admin:admin-demo"
    # Solo en desarrollo: permite cambiar de actor con el encabezado X-Demo-Actor
    allow_demo_actor_header: bool = True

    # Despachador de eventos (outbox, ADR-0009)
    outbox_poll_seconds: float = 1.0

    # Cotización (ADR-0010): tarifa de servicio al viajero en puntos básicos (800 = 8 %) y vigencia
    tarifa_servicio_puntos_basicos: int = 800
    vigencia_cotizacion_minutos: int = 15


@lru_cache
def get_settings() -> Settings:
    return Settings()
