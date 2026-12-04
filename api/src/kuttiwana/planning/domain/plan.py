"""Agregado Plan: el viaje que el viajero arma conversando con el agente (subdominio núcleo).

Reglas principales:
- Un plan en BORRADOR se modifica libremente; cualquier cambio invalida la cotización.
- Agregar el mismo ítem dos veces no lo duplica (las herramientas del agente son idempotentes, ADR-0022).
- Las estadías no se solapan y las actividades caen dentro del viaje.
- La cotización es la única fuente de precios que el agente puede mencionar (ADR-0005) y vence.
- Confirmar exige una cotización vigente y produce el evento PlanConfirmado (contrato con Reservas).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import StrEnum

from kuttiwana.shared.dinero import Dinero
from kuttiwana.shared.errores import NoEncontrado, ReglaDeNegocioViolada
from kuttiwana.shared.eventos import EventoDeDominio

EVENTO_PLAN_CONFIRMADO = "planning.PlanConfirmado.v1"
MAX_NOCHES_POR_ESTADIA = 30
MAX_ITEMS = 20


class EstadoPlan(StrEnum):
    BORRADOR = "BORRADOR"
    CONFIRMADO = "CONFIRMADO"


class Categoria(StrEnum):
    ALOJAMIENTO = "alojamiento"
    ACTIVIDAD = "actividad"


@dataclass(frozen=True, slots=True)
class ItemPlan:
    id: str
    servicio_id: str
    categoria: Categoria
    nombre: str
    desde: date  # llegada (alojamiento) o fecha (actividad)
    hasta: date | None  # salida (alojamiento); None para actividades
    hora: str  # "" para alojamientos
    personas: int
    relacionados: tuple[str, ...] = ()  # servicios que el proveedor sugiere junto a este (upselling)

    @property
    def esencial(self) -> bool:
        return self.categoria is Categoria.ALOJAMIENTO

    @property
    def noches(self) -> int:
        return (self.hasta - self.desde).days if self.hasta else 0

    def es_el_mismo_que(self, otro: ItemPlan) -> bool:
        return (self.servicio_id, self.desde, self.hasta, self.hora) == (
            otro.servicio_id, otro.desde, otro.hasta, otro.hora
        )


@dataclass(frozen=True, slots=True)
class PrecioDeItem:
    """Precio y disponibilidad verificados contra el catálogo para un ítem."""

    item_id: str
    disponible: bool
    subtotal: Dinero | None = None
    politica_cancelacion: str = ""
    motivo: str = ""


@dataclass(frozen=True, slots=True)
class LineaCotizacion:
    item_id: str
    servicio_id: str
    nombre: str
    subtotal: Dinero
    politica_cancelacion: str


@dataclass(frozen=True, slots=True)
class Cotizacion:
    id: str
    lineas: tuple[LineaCotizacion, ...]
    subtotal: Dinero
    tarifa_servicio: Dinero
    total: Dinero
    tarifa_servicio_puntos_basicos: int
    generada_en: datetime
    vence_en: datetime

    def vigente(self, ahora: datetime) -> bool:
        return ahora < self.vence_en


class ItemsNoDisponibles(ReglaDeNegocioViolada):
    def __init__(self, problemas: list[PrecioDeItem]) -> None:
        self.problemas = problemas
        super().__init__("Hay ítems sin disponibilidad: " + ", ".join(p.item_id for p in problemas))


@dataclass
class Plan:
    id: str
    sesion_id: str
    viajero_id: str
    items: list[ItemPlan] = field(default_factory=list)
    cotizacion: Cotizacion | None = None
    sugerencias_descartadas: set[str] = field(default_factory=set)
    estado: EstadoPlan = EstadoPlan.BORRADOR
    version: int = 0
    eventos: list[EventoDeDominio] = field(default_factory=list, repr=False)

    # ------------------------------------------------------------------ consultas

    def item(self, item_id: str) -> ItemPlan:
        for i in self.items:
            if i.id == item_id:
                return i
        raise NoEncontrado(f"El plan no tiene el ítem {item_id}")

    def personas_del_viaje(self) -> int:
        return max((i.personas for i in self.items if i.esencial), default=0)

    def relacionados(self) -> set[str]:
        return {r for i in self.items for r in i.relacionados}

    def rango_del_viaje(self) -> tuple[date, date] | None:
        estadias = [i for i in self.items if i.esencial]
        if not estadias:
            return None
        return min(i.desde for i in estadias), max(i.hasta for i in estadias if i.hasta)

    # ------------------------------------------------------------------ cambios

    def agregar_alojamiento(
        self,
        item_id: str,
        servicio_id: str,
        nombre: str,
        llegada: date,
        salida: date,
        personas: int,
        relacionados: tuple[str, ...] = (),
    ) -> ItemPlan:
        nuevo = ItemPlan(
            item_id, servicio_id, Categoria.ALOJAMIENTO, nombre, llegada, salida, "", personas, relacionados
        )
        existente = self._existente(nuevo)
        if existente:
            return existente
        self._exigir_borrador()
        self._validar_personas(personas)
        if salida <= llegada:
            raise ReglaDeNegocioViolada("La salida debe ser posterior a la llegada")
        if nuevo.noches > MAX_NOCHES_POR_ESTADIA:
            raise ReglaDeNegocioViolada(f"Máximo {MAX_NOCHES_POR_ESTADIA} noches por estadía")
        for otra in (i for i in self.items if i.esencial):
            if llegada < otra.hasta and otra.desde < salida:
                raise ReglaDeNegocioViolada(
                    f"Las fechas se cruzan con otra estadía del plan ({otra.desde} a {otra.hasta})"
                )
        return self._agregar(nuevo)

    def agregar_actividad(
        self, item_id: str, servicio_id: str, nombre: str, fecha: date, hora: str, personas: int
    ) -> ItemPlan:
        nuevo = ItemPlan(item_id, servicio_id, Categoria.ACTIVIDAD, nombre, fecha, None, hora, personas)
        existente = self._existente(nuevo)
        if existente:
            return existente
        self._exigir_borrador()
        self._validar_personas(personas)
        rango = self.rango_del_viaje()
        if rango and not rango[0] <= fecha <= rango[1]:
            raise ReglaDeNegocioViolada(f"La actividad debe estar dentro del viaje ({rango[0]} a {rango[1]})")
        return self._agregar(nuevo)

    def quitar(self, item_id: str) -> ItemPlan:
        self._exigir_borrador()
        item = self.item(item_id)
        self.items.remove(item)
        self.cotizacion = None
        return item

    def descartar_sugerencia(self, servicio_id: str) -> None:
        """El viajero dijo que no: el agente no vuelve a sugerirlo (política de upselling, ADR-0005)."""
        self.sugerencias_descartadas.add(servicio_id)

    # ------------------------------------------------------------------ cotización y confirmación

    def cotizar(
        self,
        cotizacion_id: str,
        precios: dict[str, PrecioDeItem],
        tarifa_servicio_puntos_basicos: int,
        ahora: datetime,
        vigencia: timedelta,
    ) -> Cotizacion:
        self._exigir_borrador()
        if not self.items:
            raise ReglaDeNegocioViolada("El plan está vacío: no hay nada que cotizar")
        if not any(i.esencial for i in self.items):
            raise ReglaDeNegocioViolada("El plan necesita al menos un alojamiento para cotizarse")
        problemas = [
            precios.get(i.id) or PrecioDeItem(i.id, disponible=False, motivo="Sin precio")
            for i in self.items
            if not (precios.get(i.id) and precios[i.id].disponible and precios[i.id].subtotal)
        ]
        if problemas:
            raise ItemsNoDisponibles(problemas)

        lineas = tuple(
            LineaCotizacion(i.id, i.servicio_id, i.nombre, precios[i.id].subtotal, precios[i.id].politica_cancelacion)
            for i in self.items
        )
        subtotal = sum((linea.subtotal for linea in lineas), Dinero.cero())
        tarifa = subtotal.porcentaje_a_peso(tarifa_servicio_puntos_basicos)
        self.cotizacion = Cotizacion(
            id=cotizacion_id,
            lineas=lineas,
            subtotal=subtotal,
            tarifa_servicio=tarifa,
            total=subtotal + tarifa,
            tarifa_servicio_puntos_basicos=tarifa_servicio_puntos_basicos,
            generada_en=ahora,
            vence_en=ahora + vigencia,
        )
        return self.cotizacion

    def confirmar(self, ahora: datetime) -> None:
        """El viajero acepta el plan en pantalla (ADR-0007). Nunca lo hace el agente."""
        self._exigir_borrador()
        if self.cotizacion is None:
            raise ReglaDeNegocioViolada("Hay que cotizar el plan antes de confirmarlo")
        if not self.cotizacion.vigente(ahora):
            raise ReglaDeNegocioViolada("La cotización venció; hay que cotizar de nuevo")
        self.estado = EstadoPlan.CONFIRMADO
        c = self.cotizacion
        self.eventos.append(
            EventoDeDominio(
                tipo=EVENTO_PLAN_CONFIRMADO,
                datos={
                    "plan_id": self.id,
                    "sesion_id": self.sesion_id,
                    "viajero_id": self.viajero_id,
                    "cotizacion_id": c.id,
                    "total_centavos": c.total.centavos,
                    "subtotal_centavos": c.subtotal.centavos,
                    "tarifa_servicio_centavos": c.tarifa_servicio.centavos,
                    "lineas": [
                        {
                            "item_id": linea.item_id,
                            "servicio_id": linea.servicio_id,
                            "esencial": self.item(linea.item_id).esencial,
                            "desde": self.item(linea.item_id).desde.isoformat(),
                            "hasta": (h.isoformat() if (h := self.item(linea.item_id).hasta) else None),
                            "hora": self.item(linea.item_id).hora,
                            "personas": self.item(linea.item_id).personas,
                            "subtotal_centavos": linea.subtotal.centavos,
                            "politica_cancelacion": linea.politica_cancelacion,
                        }
                        for linea in c.lineas
                    ],
                },
            )
        )

    def extraer_eventos(self) -> list[EventoDeDominio]:
        eventos, self.eventos = self.eventos, []
        return eventos

    # ------------------------------------------------------------------ internos

    def _existente(self, nuevo: ItemPlan) -> ItemPlan | None:
        return next((i for i in self.items if i.es_el_mismo_que(nuevo)), None)

    def _agregar(self, item: ItemPlan) -> ItemPlan:
        if len(self.items) >= MAX_ITEMS:
            raise ReglaDeNegocioViolada(f"Un plan admite máximo {MAX_ITEMS} ítems")
        self.items.append(item)
        self.sugerencias_descartadas.discard(item.servicio_id)
        self.cotizacion = None
        return item

    def _exigir_borrador(self) -> None:
        if self.estado is not EstadoPlan.BORRADOR:
            raise ReglaDeNegocioViolada("El plan ya fue confirmado; no se puede modificar")

    @staticmethod
    def _validar_personas(personas: int) -> None:
        if not 1 <= personas <= 30:
            raise ReglaDeNegocioViolada("El número de personas debe estar entre 1 y 30")
