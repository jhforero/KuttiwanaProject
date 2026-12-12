"""Servidor HTTP del agente: la app del viajero conversa con Kutti a través de él.

Decisión de seguridad: la llave de Anthropic NUNCA va dentro de la app (cualquiera podría
extraerla del teléfono). La app le habla a este servidor y este servidor usa el mismo núcleo
del agente (mismas herramientas, mismo mínimo privilegio, mismos límites, ADR-0022).

Las conversaciones viven en memoria: es un MVP de un solo usuario (ADR-0018).

Uso (desde voice-agent/):
    uv run kuttiwana-agente-http          # escucha en 0.0.0.0:8001 para que el teléfono llegue
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
import uuid
from collections import Counter
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Annotated, Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agente.cli import BIENVENIDA
from agente.config import ajustes
from agente.contexto import MAX_SELECCION, nota_de_seleccion
from agente.herramientas import ClienteHerramientas
from agente.modelo import ModeloClaude, ModeloDeLenguaje
from agente.nucleo import Agente
from agente.tokens import emitir_token

log = logging.getLogger("kuttiwana.agente.http")

# Destinos que la app puede abrir con Kutti. Solo Cartagena tiene catálogo en el MVP; el resto se
# muestran como "Próximamente" y solo registran interés. Lista cerrada: el texto llega al prompt.
DESTINOS_ACTIVOS = {"cartagena": "Cartagena"}
DESTINOS_PROXIMOS = {
    "santa-marta": "Santa Marta",
    "san-andres": "San Andrés",
    "medellin": "Medellín",
    "eje-cafetero": "Eje Cafetero",
    "guatape": "Guatapé",
    "bogota": "Bogotá",
    "villa-de-leyva": "Villa de Leyva",
    "la-guajira": "La Guajira",
}


def saludo_para(destino: str | None, favoritos: list[str] | None = None) -> str:
    if destino and favoritos:
        lista = " y ".join(f"«{n}»" for n in favoritos[:2]) + (" y más" if len(favoritos) > 2 else "")
        return f"¡Hola! Soy Kutti. Vi que te gustaron {lista} en {destino}. ¿Cuándo llegas y cuántos viajan?"
    if destino:
        return f"¡Hola! Soy Kutti, tu asesor de viajes. Armemos tu viaje a {destino}: ¿cuándo llegas y cuántos viajan?"
    return BIENVENIDA

MAX_CONVERSACIONES = 20
INACTIVIDAD_MAXIMA_S = 2 * 60 * 60


@dataclass
class Conversacion:
    id: str
    viajero_id: str
    agente: Agente
    herramientas: ClienteHerramientas
    candado: asyncio.Lock = field(default_factory=asyncio.Lock)
    ultima_actividad: float = field(default_factory=time.monotonic)
    nota_de_pantalla: str | None = None


class NuevaConversacion(BaseModel):
    viajero_id: str = Field(pattern=r"^[a-z0-9-]{3,40}$", description="Identificador del viajero (MVP sin login)")
    destino: str | None = Field(default=None, description="Destino elegido en el inicio de la app, p. ej. 'cartagena'")
    seleccion: list[Annotated[str, Field(pattern=r"^srv-[a-z0-9-]{1,40}$")]] = Field(
        default_factory=list, max_length=MAX_SELECCION, description="Servicios marcados en la vitrina del destino"
    )


class InteresEnDestino(BaseModel):
    viajero_id: str = Field(pattern=r"^[a-z0-9-]{3,40}$")
    destino: str = Field(pattern=r"^[a-z0-9-]{3,40}$")


class ConversacionCreada(BaseModel):
    conversacion_id: str
    plan_id: str
    saludo: str


class Mensaje(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


class AccesoVozSalida(BaseModel):
    url: str
    token: str
    sala: str
    identidad: str


class RespuestaKutti(BaseModel):
    respuesta: str
    plan_id: str
    herramientas: list[str]
    duracion_ms: int


def crear_app(
    fabrica_modelo: Callable[[], ModeloDeLenguaje] | None = None,
    transporte_api: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    a = ajustes()

    def modelo_por_defecto() -> ModeloDeLenguaje:
        return ModeloClaude(a.anthropic_api_key, a.modelo, a.max_tokens_respuesta)

    fabrica = fabrica_modelo or modelo_por_defecto
    conversaciones: dict[str, Conversacion] = {}
    # Interés en destinos que aún no están (validar demanda antes de abrirlos). En memoria por ahora.
    interes: Counter[str] = Counter()

    @contextlib.asynccontextmanager
    async def ciclo(app: FastAPI) -> AsyncIterator[None]:
        app.state.http = httpx.AsyncClient(base_url=a.api_url, timeout=30, transport=transporte_api)
        yield
        await app.state.http.aclose()

    app = FastAPI(title="Kuttiwana · Servidor del agente", version="0.4.0", lifespan=ciclo)
    # La página web llama a este servidor desde el navegador (otro origen): CORS solo para orígenes locales
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=a.cors_origenes_regex,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    def _purgar() -> None:
        ahora = time.monotonic()
        for cid in [c.id for c in conversaciones.values() if ahora - c.ultima_actividad > INACTIVIDAD_MAXIMA_S]:
            conversaciones.pop(cid, None)

    @app.get("/salud")
    async def salud() -> dict[str, str]:
        return {"estado": "ok", "modelo": a.modelo}

    @app.post("/conversaciones", status_code=201, response_model=ConversacionCreada)
    async def crear(e: NuevaConversacion) -> ConversacionCreada:
        _purgar()
        if len(conversaciones) >= MAX_CONVERSACIONES:
            raise HTTPException(429, "Hay demasiadas conversaciones abiertas; intenta más tarde")
        try:
            modelo = fabrica()
        except RuntimeError as err:  # falta la llave de Anthropic
            raise HTTPException(503, str(err)) from err
        destino = None
        if e.destino is not None:
            destino = DESTINOS_ACTIVOS.get(e.destino)
            if destino is None:
                raise HTTPException(422, f"El destino '{e.destino}' todavía no está disponible")
        herramientas = ClienteHerramientas(app.state.http, e.viajero_id)
        agente = Agente(
            modelo, herramientas,
            max_herramientas_por_turno=a.max_herramientas_por_turno,
            turnos_en_contexto=a.turnos_en_contexto,
            max_turnos=a.max_turnos,
        )
        try:
            plan_id = await agente.iniciar()
        except httpx.HTTPError as err:
            raise HTTPException(503, f"No se pudo contactar el API de Kuttiwana en {a.api_url}") from err
        favoritos = await _favoritos(e.seleccion)
        nota = nota_de_seleccion(favoritos)
        agente.nota_de_pantalla = nota
        if destino:
            # El destino elegido en la pantalla queda en las preferencias del plan: Kutti lo ve en su contexto
            r = await herramientas.ejecutar("actualizar_preferencias", {"destino": destino})
            if r.es_error:
                log.warning("No se pudo guardar el destino %s: %s", destino, r.contenido)
        c = Conversacion(f"conv-{uuid.uuid4().hex[:12]}", e.viajero_id, agente, herramientas, nota_de_pantalla=nota)
        conversaciones[c.id] = c
        return ConversacionCreada(
            conversacion_id=c.id, plan_id=plan_id, saludo=saludo_para(destino, [f["nombre"] for f in favoritos])
        )

    async def _favoritos(ids: list[str]) -> list[dict[str, Any]]:
        """Solo cuentan los servicios que existen y están publicados (el resto se ignora sin error)."""
        favoritos = []
        for sid in dict.fromkeys(ids):  # sin repetidos, en el orden en que se marcaron
            try:
                r = await app.state.http.get(f"/catalogo/servicios/{sid}")
            except httpx.HTTPError:
                continue
            if r.status_code == 200 and r.json().get("estado") == "PUBLICADO":
                d = r.json()
                favoritos.append({"servicio_id": d["id"], "nombre": d["nombre"], "categoria": d["categoria"]})
        return favoritos

    @app.post("/interes-destinos", status_code=202)
    async def registrar_interes(e: InteresEnDestino) -> dict[str, int]:
        """Un viajero tocó un destino "Próximamente". Sirve para decidir qué destino abrir después."""
        if e.destino not in DESTINOS_PROXIMOS:
            raise HTTPException(422, "Destino desconocido")
        interes[e.destino] += 1
        log.info("interes_destino destino=%s viajero=%s", e.destino, e.viajero_id)
        return {e.destino: interes[e.destino]}

    @app.get("/interes-destinos")
    async def ver_interes() -> dict[str, int]:
        return {d: interes[d] for d in DESTINOS_PROXIMOS}

    @app.post("/conversaciones/{conversacion_id}/mensajes", response_model=RespuestaKutti)
    async def mensaje(conversacion_id: str, m: Mensaje) -> RespuestaKutti:
        c = conversaciones.get(conversacion_id)
        if c is None:
            raise HTTPException(404, "La conversación no existe o expiró; empieza una nueva")
        async with c.candado:  # un turno a la vez por conversación
            r = await c.agente.turno(m.texto.strip())
            c.ultima_actividad = time.monotonic()
        return RespuestaKutti(
            respuesta=r.texto, plan_id=c.herramientas.plan_id or "",
            herramientas=r.traza.herramientas, duracion_ms=r.traza.duracion_ms,
        )

    @app.post("/conversaciones/{conversacion_id}/voz", response_model=AccesoVozSalida)
    async def voz(conversacion_id: str) -> AccesoVozSalida:
        """Token temporal de LiveKit para hablar con Kutti sobre el plan de ESTA conversación."""
        c = conversaciones.get(conversacion_id)
        if c is None:
            raise HTTPException(404, "La conversación no existe o expiró; empieza una nueva")
        try:
            acceso = emitir_token(
                url=a.livekit_url, api_key=a.livekit_api_key, api_secret=a.livekit_api_secret,
                nombre_agente=a.nombre_agente_voz, viajero_id=c.viajero_id,
                plan_id=c.herramientas.plan_id or "", conversacion_id=c.id, nota=c.nota_de_pantalla,
            )
        except RuntimeError as err:
            raise HTTPException(503, str(err)) from err
        c.ultima_actividad = time.monotonic()
        return AccesoVozSalida(**acceso.__dict__)

    @app.delete("/conversaciones/{conversacion_id}", status_code=204)
    async def cerrar(conversacion_id: str) -> None:
        conversaciones.pop(conversacion_id, None)

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(crear_app(), host="0.0.0.0", port=8001)  # noqa: S104 - el teléfono debe alcanzarlo en la red local


if __name__ == "__main__":
    main()
