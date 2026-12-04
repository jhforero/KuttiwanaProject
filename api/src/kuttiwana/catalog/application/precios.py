"""Verificación de precio y disponibilidad contra el modelo de ESCRITURA (ADR-0017).

El modelo de lectura sirve para sugerir; para cotizar se verifica aquí, con las reglas del dominio,
porque lo que se cotiza es lo que se va a cobrar.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from kuttiwana.catalog.application.puertos import (
    CalendarioRepositorio,
    ProveedoresHabilitados,
    ServicioRepositorio,
    TemporadasRepositorio,
)
from kuttiwana.catalog.domain.servicio import Categoria, Estado, Servicio


@dataclass(frozen=True)
class PrecioVerificado:
    servicio_id: str
    disponible: bool
    nombre: str = ""
    categoria: str = ""
    proveedor_id: str = ""
    subtotal_centavos: int = 0
    politica_cancelacion: str = ""
    sugerencias: tuple[str, ...] = ()
    motivo: str = ""


def _no(servicio_id: str, motivo: str, s: Servicio | None = None) -> PrecioVerificado:
    return PrecioVerificado(
        servicio_id=servicio_id,
        disponible=False,
        nombre=s.nombre if s else "",
        categoria=s.categoria.value if s else "",
        motivo=motivo,
    )


class VerificadorDePrecios:
    def __init__(
        self,
        servicios: ServicioRepositorio,
        calendario: CalendarioRepositorio,
        temporadas: TemporadasRepositorio,
        proveedores: ProveedoresHabilitados,
    ) -> None:
        self._servicios = servicios
        self._calendario = calendario
        self._temporadas = temporadas
        self._proveedores = proveedores

    async def _servicio_ofrecible(self, servicio_id: str, categoria: Categoria) -> Servicio | PrecioVerificado:
        s = await self._servicios.obtener(servicio_id)
        if s is None:
            return _no(servicio_id, "El servicio no existe")
        if s.categoria is not categoria:
            return _no(servicio_id, f"El servicio no es un {categoria.value}", s)
        if s.estado is not Estado.PUBLICADO or not await self._proveedores.esta_habilitado(s.proveedor_id):
            return _no(servicio_id, "El servicio no está disponible para la venta", s)
        return s

    async def alojamiento(self, servicio_id: str, llegada: date, salida: date, personas: int) -> PrecioVerificado:
        s = await self._servicio_ofrecible(servicio_id, Categoria.ALOJAMIENTO)
        if isinstance(s, PrecioVerificado):
            return s
        noches = (salida - llegada).days
        if noches < 1:
            return _no(servicio_id, "La salida debe ser posterior a la llegada", s)
        if personas > s.capacidad:
            return _no(servicio_id, f"Capacidad máxima: {s.capacidad} personas", s)
        minima = int(s.detalles.get("estancia_minima_noches", 1))
        if noches < minima:
            return _no(servicio_id, f"Estancia mínima: {minima} noches", s)

        entradas = {e.fecha: e for e in await self._calendario.obtener(servicio_id, llegada, salida - timedelta(1))}
        fechas = [llegada + timedelta(d) for d in range(noches)]
        ocupadas = [f for f in fechas if not (f in entradas and entradas[f].disponible)]
        if ocupadas:
            return _no(servicio_id, "Sin disponibilidad: " + ", ".join(f.isoformat() for f in ocupadas), s)

        calendario = await self._temporadas.obtener()
        total = s.precio_estadia([calendario.temporada_de(f) for f in fechas])
        return PrecioVerificado(
            servicio_id=servicio_id,
            disponible=True,
            nombre=s.nombre,
            categoria=s.categoria.value,
            proveedor_id=s.proveedor_id,
            subtotal_centavos=total.centavos,
            politica_cancelacion=s.politica_cancelacion.value,
            sugerencias=s.sugerencias,
        )

    async def actividad(self, servicio_id: str, fecha: date, hora: str, personas: int) -> PrecioVerificado:
        s = await self._servicio_ofrecible(servicio_id, Categoria.ACTIVIDAD)
        if isinstance(s, PrecioVerificado):
            return s
        if hora not in s.horarios:
            return _no(servicio_id, f"Horarios disponibles: {', '.join(s.horarios)}", s)
        salida = next((e for e in await self._calendario.obtener(servicio_id, fecha, fecha) if e.hora == hora), None)
        if salida is None or (salida.cupos or 0) < personas:
            cupos = salida.cupos if salida else 0
            return _no(servicio_id, f"Sin cupo suficiente el {fecha.isoformat()} a las {hora} (quedan {cupos})", s)

        calendario = await self._temporadas.obtener()
        total = s.precio_actividad(calendario.temporada_de(fecha), personas)
        return PrecioVerificado(
            servicio_id=servicio_id,
            disponible=True,
            nombre=s.nombre,
            categoria=s.categoria.value,
            proveedor_id=s.proveedor_id,
            subtotal_centavos=total.centavos,
            politica_cancelacion=s.politica_cancelacion.value,
            sugerencias=s.sugerencias,
        )
