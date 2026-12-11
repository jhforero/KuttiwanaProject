"""Agregados del Catálogo: Servicio y su calendario de disponibilidad."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

from kuttiwana.catalog.domain.texto import parece_instruccion, sanitizar
from kuttiwana.shared.dinero import Dinero
from kuttiwana.shared.errores import ReglaDeNegocioViolada
from kuttiwana.shared.eventos import EventoDeDominio

EVENTO_SERVICIO_PUBLICADO = "catalog.ServicioPublicado.v1"
EVENTO_DISPONIBILIDAD_REGISTRADA = "catalog.DisponibilidadRegistrada.v1"
EVENTO_FOTOS_ACTUALIZADAS = "catalog.FotosDelServicioActualizadas.v1"

MAX_NOMBRE = 120
MAX_DESCRIPCION = 1000
MAX_ETIQUETA = 40
MAX_ETIQUETAS = 12
MAX_FOTOS = 8
MAX_URL_FOTO = 500
MAX_CREDITO = 80


def normalizar_fotos(fotos: list[dict[str, Any]]) -> tuple[dict[str, str], ...]:
    """Las fotos son DIRECCIONES de archivos en un almacenamiento de objetos, nunca los archivos.

    Solo se aceptan direcciones https (la app las descarga directamente) y un crédito corto del
    autor. La imagen no se guarda en la base: así la base sigue liviana (ADR-0017, ADR-0020).
    """
    if len(fotos) > MAX_FOTOS:
        raise ReglaDeNegocioViolada(f"Máximo {MAX_FOTOS} fotos por servicio")
    limpias = []
    for f in fotos:
        url = str(f.get("url", "")).strip()
        if not url.startswith("https://") or len(url) > MAX_URL_FOTO or any(c.isspace() for c in url):
            raise ReglaDeNegocioViolada("Cada foto necesita una dirección https válida")
        limpias.append({"url": url, "credito": sanitizar(str(f.get("credito", "")), MAX_CREDITO)})
    return tuple(limpias)


class Categoria(StrEnum):
    ALOJAMIENTO = "alojamiento"
    ACTIVIDAD = "actividad"


class Estado(StrEnum):
    PUBLICADO = "PUBLICADO"
    EN_REVISION = "EN_REVISION"  # el texto parece contener instrucciones (ADR-0022)


class PoliticaCancelacion(StrEnum):
    FLEXIBLE = "flexible"
    MODERADA = "moderada"
    ESTRICTA = "estricta"


class UnidadPrecio(StrEnum):
    POR_NOCHE = "por_noche"
    POR_PERSONA = "por_persona"
    POR_GRUPO = "por_grupo"


@dataclass
class Servicio:
    id: str
    proveedor_id: str
    categoria: Categoria
    subtipo: str
    nombre: str
    descripcion: str
    zona: str
    capacidad: int
    unidad_precio: UnidadPrecio
    tarifas: dict[str, Dinero]  # temporada → precio
    politica_cancelacion: PoliticaCancelacion
    etiquetas: tuple[str, ...]
    detalles: dict[str, Any]  # habitaciones, estancia mínima, duración, horarios…
    sugerencias: tuple[str, ...]
    estado: Estado
    motivo_revision: str | None = None
    fotos: tuple[dict[str, str], ...] = ()
    version: int = 0
    eventos: list[EventoDeDominio] = field(default_factory=list, repr=False)

    @property
    def esencial(self) -> bool:
        """El alojamiento es esencial en un plan; las actividades son opcionales (mapa de contextos §5)."""
        return self.categoria is Categoria.ALOJAMIENTO

    @property
    def horarios(self) -> tuple[str, ...]:
        return tuple(self.detalles.get("horarios", ()))

    @classmethod
    def publicar(
        cls,
        *,
        id: str,
        proveedor_id: str,
        categoria: Categoria,
        subtipo: str,
        nombre: str,
        descripcion: str,
        zona: str,
        capacidad: int,
        unidad_precio: UnidadPrecio,
        tarifas: dict[str, Dinero],
        politica_cancelacion: PoliticaCancelacion,
        etiquetas: list[str],
        detalles: dict[str, Any],
        sugerencias: list[str],
        temporadas_validas: frozenset[str],
        fotos: list[dict[str, Any]] | None = None,
    ) -> Servicio:
        nombre = sanitizar(nombre, MAX_NOMBRE)
        descripcion = sanitizar(descripcion, MAX_DESCRIPCION)
        etiquetas_limpias = tuple(
            e for e in (sanitizar(x, MAX_ETIQUETA).lower() for x in etiquetas[:MAX_ETIQUETAS]) if e
        )

        if not nombre:
            raise ReglaDeNegocioViolada("El servicio necesita un nombre")
        if capacidad < 1:
            raise ReglaDeNegocioViolada("La capacidad debe ser al menos 1")
        if set(tarifas) != set(temporadas_validas):
            raise ReglaDeNegocioViolada(
                f"Debe haber una tarifa por cada temporada: {', '.join(sorted(temporadas_validas))}"
            )
        if any(not t.es_positivo() for t in tarifas.values()):
            raise ReglaDeNegocioViolada("Las tarifas deben ser positivas")
        if categoria is Categoria.ALOJAMIENTO and unidad_precio is not UnidadPrecio.POR_NOCHE:
            raise ReglaDeNegocioViolada("Un alojamiento se cobra por noche")
        if categoria is Categoria.ACTIVIDAD:
            if unidad_precio is UnidadPrecio.POR_NOCHE:
                raise ReglaDeNegocioViolada("Una actividad no se cobra por noche")
            if not detalles.get("horarios"):
                raise ReglaDeNegocioViolada("Una actividad necesita al menos un horario de salida")

        sospechoso = [t for t in (nombre, descripcion, *etiquetas_limpias) if parece_instruccion(t)]
        estado = Estado.EN_REVISION if sospechoso else Estado.PUBLICADO

        servicio = cls(
            id=id,
            proveedor_id=proveedor_id,
            categoria=categoria,
            subtipo=sanitizar(subtipo, MAX_ETIQUETA),
            nombre=nombre,
            descripcion=descripcion,
            zona=sanitizar(zona, MAX_ETIQUETA * 2),
            capacidad=capacidad,
            unidad_precio=unidad_precio,
            tarifas=dict(tarifas),
            politica_cancelacion=politica_cancelacion,
            etiquetas=etiquetas_limpias,
            detalles=dict(detalles),
            sugerencias=tuple(sugerencias),
            estado=estado,
            motivo_revision="El texto parece contener instrucciones para un modelo de IA" if sospechoso else None,
            fotos=normalizar_fotos(fotos or []),
        )
        servicio.eventos.append(EventoDeDominio(tipo=EVENTO_SERVICIO_PUBLICADO, datos=servicio.instantanea()))
        return servicio

    def cambiar_fotos(self, fotos: list[dict[str, Any]]) -> None:
        """El proveedor reemplaza las fotos de su servicio (el orden importa: la primera es la portada)."""
        self.fotos = normalizar_fotos(fotos)
        self.eventos.append(EventoDeDominio(tipo=EVENTO_FOTOS_ACTUALIZADAS, datos=self.instantanea()))

    def precio_estadia(self, temporadas_por_noche: list[str]) -> Dinero:
        """Suma la tarifa de cada noche según su temporada."""
        if self.categoria is not Categoria.ALOJAMIENTO:
            raise ReglaDeNegocioViolada("Solo un alojamiento tiene precio por estadía")
        return sum((self.tarifas[t] for t in temporadas_por_noche), Dinero.cero())

    def precio_actividad(self, temporada: str, personas: int) -> Dinero:
        if self.categoria is not Categoria.ACTIVIDAD:
            raise ReglaDeNegocioViolada("Solo una actividad tiene precio por salida")
        tarifa = self.tarifas[temporada]
        return tarifa.por(personas) if self.unidad_precio is UnidadPrecio.POR_PERSONA else tarifa

    def instantanea(self) -> dict[str, Any]:
        """Representación completa del servicio: contrato del evento y del almacenamiento."""
        return {
            "id": self.id,
            "proveedor_id": self.proveedor_id,
            "categoria": self.categoria.value,
            "esencial": self.esencial,
            "subtipo": self.subtipo,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "zona": self.zona,
            "capacidad": self.capacidad,
            "unidad_precio": self.unidad_precio.value,
            "tarifas_centavos": {k: v.centavos for k, v in self.tarifas.items()},
            "politica_cancelacion": self.politica_cancelacion.value,
            "etiquetas": list(self.etiquetas),
            "detalles": self.detalles,
            "sugerencias": list(self.sugerencias),
            "estado": self.estado.value,
            "motivo_revision": self.motivo_revision,
            "fotos": [dict(f) for f in self.fotos],
        }

    @classmethod
    def desde_instantanea(cls, d: dict[str, Any], version: int) -> Servicio:
        return cls(
            id=d["id"],
            proveedor_id=d["proveedor_id"],
            categoria=Categoria(d["categoria"]),
            subtipo=d["subtipo"],
            nombre=d["nombre"],
            descripcion=d["descripcion"],
            zona=d["zona"],
            capacidad=d["capacidad"],
            unidad_precio=UnidadPrecio(d["unidad_precio"]),
            tarifas={k: Dinero(v) for k, v in d["tarifas_centavos"].items()},
            politica_cancelacion=PoliticaCancelacion(d["politica_cancelacion"]),
            etiquetas=tuple(d["etiquetas"]),
            detalles=d["detalles"],
            sugerencias=tuple(d["sugerencias"]),
            estado=Estado(d["estado"]),
            motivo_revision=d.get("motivo_revision"),
            fotos=tuple(d.get("fotos", [])),
            version=version,
        )

    def extraer_eventos(self) -> list[EventoDeDominio]:
        eventos, self.eventos = self.eventos, []
        return eventos


# ------------------------------------------------------------------------------ Disponibilidad


@dataclass(frozen=True, slots=True)
class EntradaDisponibilidad:
    fecha: date
    hora: str = ""  # "" para alojamientos (la noche completa)
    disponible: bool | None = None  # alojamientos
    cupos: int | None = None  # actividades


def validar_disponibilidad(servicio: Servicio, entradas: list[EntradaDisponibilidad]) -> EventoDeDominio:
    """Reglas del calendario de un servicio. Devuelve el evento a publicar."""
    if not entradas:
        raise ReglaDeNegocioViolada("No hay entradas de disponibilidad")
    vistas: set[tuple[date, str]] = set()
    for e in entradas:
        clave = (e.fecha, e.hora)
        if clave in vistas:
            raise ReglaDeNegocioViolada(f"Entrada repetida: {e.fecha} {e.hora}".strip())
        vistas.add(clave)
        if servicio.categoria is Categoria.ALOJAMIENTO:
            if e.hora or e.disponible is None or e.cupos is not None:
                raise ReglaDeNegocioViolada("Un alojamiento registra noches libres u ocupadas, sin hora ni cupos")
        else:
            if e.hora not in servicio.horarios:
                raise ReglaDeNegocioViolada(f"La hora {e.hora!r} no es un horario de {servicio.nombre}")
            if e.cupos is None or not 0 <= e.cupos <= servicio.capacidad:
                raise ReglaDeNegocioViolada(f"Los cupos deben estar entre 0 y {servicio.capacidad}")
    return EventoDeDominio(
        tipo=EVENTO_DISPONIBILIDAD_REGISTRADA,
        datos={
            "servicio_id": servicio.id,
            "entradas": [
                {"fecha": e.fecha.isoformat(), "hora": e.hora, "disponible": e.disponible, "cupos": e.cupos}
                for e in entradas
            ],
        },
    )
