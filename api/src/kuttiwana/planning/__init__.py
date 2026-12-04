"""Módulo Planificación (núcleo): sesión conversacional, plan, cotización y herramientas del agente.

API pública: el contrato del evento que consume Reservas.
"""

from kuttiwana.planning.domain.plan import EVENTO_PLAN_CONFIRMADO

ESQUEMA = "planning"

__all__ = ["ESQUEMA", "EVENTO_PLAN_CONFIRMADO"]
