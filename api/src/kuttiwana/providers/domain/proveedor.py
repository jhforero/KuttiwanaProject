"""Agregado Proveedor: registro, verificación y suspensión (ADR-0011).

Ciclo de vida del MVP:
    REGISTRADO ──verificar──▶ VERIFICADO ──suspender──▶ SUSPENDIDO
         └──────(RNT no vigente)──▶ RECHAZADO
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from kuttiwana.shared.errores import ReglaDeNegocioViolada
from kuttiwana.shared.eventos import EventoDeDominio

EVENTO_PROVEEDOR_VERIFICADO = "providers.ProveedorVerificado.v1"
EVENTO_PROVEEDOR_SUSPENDIDO = "providers.ProveedorSuspendido.v1"


class Estado(StrEnum):
    REGISTRADO = "REGISTRADO"
    VERIFICADO = "VERIFICADO"
    RECHAZADO = "RECHAZADO"
    SUSPENDIDO = "SUSPENDIDO"


class RolProveedor(StrEnum):
    ANFITRION = "anfitrion"
    OPERADOR_ACTIVIDADES = "operador_actividades"


# Requisitos documentales por tipo de proveedor (configuración de negocio, ADR-0011)
DOCUMENTOS_REQUERIDOS: dict[RolProveedor, frozenset[str]] = {
    RolProveedor.ANFITRION: frozenset({"rnt", "identificacion"}),
    RolProveedor.OPERADOR_ACTIVIDADES: frozenset({"rnt", "identificacion"}),
}


@dataclass(frozen=True, slots=True)
class ResultadoConsultaRNT:
    vigente: bool
    motivo: str = ""


@dataclass
class Proveedor:
    id: str
    rol: RolProveedor
    nombre: str
    tipo_persona: str
    rnt: str
    documentos: frozenset[str]
    estado: Estado = Estado.REGISTRADO
    motivo: str | None = None
    version: int = 0
    eventos: list[EventoDeDominio] = field(default_factory=list, repr=False)

    @classmethod
    def registrar(
        cls, id: str, rol: RolProveedor, nombre: str, tipo_persona: str, rnt: str, documentos: set[str]
    ) -> Proveedor:
        if not nombre.strip():
            raise ReglaDeNegocioViolada("El proveedor necesita un nombre")
        if not rnt.strip():
            raise ReglaDeNegocioViolada("El proveedor necesita un número de RNT")
        return cls(
            id=id,
            rol=rol,
            nombre=nombre.strip(),
            tipo_persona=tipo_persona,
            rnt=rnt.strip(),
            documentos=frozenset(documentos),
        )

    def documentos_faltantes(self) -> set[str]:
        return set(DOCUMENTOS_REQUERIDOS[self.rol] - self.documentos)

    def verificar(self, consulta_rnt: ResultadoConsultaRNT) -> None:
        if self.estado not in (Estado.REGISTRADO, Estado.RECHAZADO):
            raise ReglaDeNegocioViolada(f"No se puede verificar un proveedor en estado {self.estado}")
        faltantes = self.documentos_faltantes()
        if faltantes:
            raise ReglaDeNegocioViolada(f"Faltan documentos: {', '.join(sorted(faltantes))}")
        if not consulta_rnt.vigente:
            self.estado = Estado.RECHAZADO
            self.motivo = consulta_rnt.motivo or "RNT no vigente"
            return
        self.estado = Estado.VERIFICADO
        self.motivo = None
        self.eventos.append(
            EventoDeDominio(
                tipo=EVENTO_PROVEEDOR_VERIFICADO,
                datos={"proveedor_id": self.id, "nombre": self.nombre, "rnt": self.rnt, "rol": self.rol.value},
            )
        )

    def suspender(self, motivo: str) -> None:
        if self.estado is not Estado.VERIFICADO:
            raise ReglaDeNegocioViolada("Solo se puede suspender un proveedor verificado")
        if not motivo.strip():
            raise ReglaDeNegocioViolada("La suspensión necesita un motivo")
        self.estado = Estado.SUSPENDIDO
        self.motivo = motivo.strip()
        self.eventos.append(
            EventoDeDominio(tipo=EVENTO_PROVEEDOR_SUSPENDIDO, datos={"proveedor_id": self.id, "motivo": self.motivo})
        )

    def extraer_eventos(self) -> list[EventoDeDominio]:
        eventos, self.eventos = self.eventos, []
        return eventos
