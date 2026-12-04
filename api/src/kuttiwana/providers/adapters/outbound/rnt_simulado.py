"""Adaptador simulado del Registro Nacional de Turismo (ADR-0002, ADR-0011).

Reglas del simulador:
- RNT con prefijo "DEMO-" → vigente (datos semilla).
- RNT que contiene "VENCIDO" → no vigente.
- Cualquier otro → no encontrado.

La versión real reemplaza esta clase; el dominio no cambia.
"""

from kuttiwana.providers.domain.proveedor import ResultadoConsultaRNT


class RegistroNacionalDeTurismoSimulado:
    async def consultar(self, rnt: str) -> ResultadoConsultaRNT:
        if "VENCIDO" in rnt.upper():
            return ResultadoConsultaRNT(vigente=False, motivo="RNT vencido")
        if rnt.upper().startswith("DEMO-"):
            return ResultadoConsultaRNT(vigente=True)
        return ResultadoConsultaRNT(vigente=False, motivo="RNT no encontrado")
