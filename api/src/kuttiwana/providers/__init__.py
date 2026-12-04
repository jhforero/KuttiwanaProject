"""Módulo Proveedores: registro y verificación de proveedores (contexto delimitado).

API pública: solo los contratos de eventos que otros módulos pueden consumir.
"""

from kuttiwana.providers.domain.proveedor import EVENTO_PROVEEDOR_SUSPENDIDO, EVENTO_PROVEEDOR_VERIFICADO

ESQUEMA = "providers"

__all__ = ["ESQUEMA", "EVENTO_PROVEEDOR_SUSPENDIDO", "EVENTO_PROVEEDOR_VERIFICADO"]
