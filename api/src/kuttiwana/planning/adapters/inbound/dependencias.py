"""Dependencias compartidas por los adaptadores HTTP de Planificación."""

from __future__ import annotations

from datetime import timedelta

from fastapi import Request

from kuttiwana.config import get_settings
from kuttiwana.planning.application.puertos import PoliticaDeCotizacion
from kuttiwana.shared.reloj import Reloj


def politica_de_cotizacion() -> PoliticaDeCotizacion:
    a = get_settings()
    return PoliticaDeCotizacion(
        tarifa_servicio_puntos_basicos=a.tarifa_servicio_puntos_basicos,
        vigencia=timedelta(minutes=a.vigencia_cotizacion_minutos),
    )


def reloj(request: Request) -> Reloj:
    return request.app.state.reloj
