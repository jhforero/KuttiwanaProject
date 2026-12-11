"""Pruebas del agente de voz sin audio, sin LiveKit Cloud y sin llamar a Claude.

Verifican lo que es nuestro: que las herramientas de LiveKit se construyan desde el API con
mínimo privilegio, que se registren las cifras para la verificación y que la memoria del
dominio se inyecte antes de cada respuesta.
"""

from __future__ import annotations

import httpx
import pytest
from livekit.agents import llm
from livekit.agents.llm.tool_context import get_raw_function_info

from agente.herramientas import ClienteHerramientas
from agente.voz import KuttiVoz, construir_herramientas, instrucciones
from tests.test_agente import ApiFalsa


@pytest.fixture
async def cliente():
    falsa = ApiFalsa()
    async with httpx.AsyncClient(transport=httpx.MockTransport(falsa), base_url="http://api") as http:
        c = ClienteHerramientas(http, "v-1")
        await c.iniciar_sesion()
        yield falsa, c


async def test_herramientas_de_livekit_sin_plan_id_y_con_inyeccion(cliente):
    falsa, c = cliente
    vistas: set[int] = set()
    herramientas = construir_herramientas(c, await c.definiciones(), vistas)

    esquemas = {get_raw_function_info(h).raw_schema["name"]: get_raw_function_info(h).raw_schema for h in herramientas}
    assert set(esquemas) == {"buscar_alojamiento", "cotizar_plan", "ver_plan"}
    assert "plan_id" not in esquemas["cotizar_plan"]["parameters"]["properties"]

    cotizar = next(h for h in herramientas if get_raw_function_info(h).name == "cotizar_plan")
    salida = await cotizar(raw_arguments={"plan_id": "plan-de-otro"})

    _, cuerpo, encabezados = falsa.llamadas[-1]
    assert cuerpo["plan_id"] == "plan-mio"
    assert encabezados["x-demo-actor"] == "viajero:v-1"
    assert "1296000" in salida
    assert 1_296_000 in vistas  # queda como cifra con respaldo


async def test_antes_de_responder_se_inyecta_el_estado_del_plan(cliente):
    _, c = cliente
    agente = KuttiVoz(c, [], set())
    ctx = llm.ChatContext.empty()
    mensaje = ctx.add_message(role="user", content="¿Qué llevo en el plan?")

    await agente.on_user_turn_completed(ctx, mensaje)

    sistema = [m for m in ctx.items if getattr(m, "role", None) == "system"]
    assert sistema and "Estado actual del viaje" in sistema[-1].text_content
    assert "BORRADOR" in sistema[-1].text_content


def test_las_instrucciones_de_voz_suman_las_reglas_de_texto_y_las_de_voz():
    texto = instrucciones()
    assert "No puedes confirmar, reservar ni pagar" in texto  # reglas comunes (sistema_v1)
    assert "Estás hablando por VOZ" in texto  # anexo de voz (voz_v1)


async def test_las_herramientas_que_cambian_el_plan_avisan_a_la_app(cliente):
    _, c = cliente
    avisos: list[str] = []

    async def avisar(nombre: str) -> None:
        avisos.append(nombre)

    herramientas = {
        get_raw_function_info(h).name: h
        for h in construir_herramientas(c, await c.definiciones(), set(), avisar)
    }
    await herramientas["buscar_alojamiento"](raw_arguments={"llegada": "2027-02-02", "salida": "2027-02-05"})
    await herramientas["cotizar_plan"](raw_arguments={})
    assert avisos == ["cotizar_plan"]  # buscar no cambia el plan; cotizar sí


def test_el_despacho_de_la_app_trae_viajero_y_plan():
    from agente.voz import VIAJERO_ID, datos_del_despacho

    assert datos_del_despacho('{"viajero_id": "app-jean", "plan_id": "plan-1"}') == ("app-jean", "plan-1")
    assert datos_del_despacho("") == (VIAJERO_ID, None)  # modo console: plan nuevo
    assert datos_del_despacho("no es json") == (VIAJERO_ID, None)


def test_saludo_de_voz_usa_el_destino_elegido_en_la_app():
    from agente.voz import SALUDO, saludo_de_voz

    assert saludo_de_voz(None) == SALUDO
    assert saludo_de_voz({"plan_id": "p", "preferencias": None}) == SALUDO
    con_destino = saludo_de_voz({"plan_id": "p", "preferencias": {"destino": "Cartagena"}})
    assert "Cartagena" in con_destino and "no preguntes el destino" in con_destino


def test_la_nota_de_la_pantalla_viaja_en_el_despacho():
    from agente.voz import nota_del_despacho, saludo_de_voz

    assert nota_del_despacho('{"viajero_id": "a", "plan_id": "p", "nota": "Marcó la Casa X"}') == "Marcó la Casa X"
    assert nota_del_despacho('{"viajero_id": "a"}') is None
    assert nota_del_despacho('{"nota": 5}') is None
    assert nota_del_despacho("no es json") is None
    assert "favorito" in saludo_de_voz({"preferencias": {"destino": "Cartagena"}}, "Marcó la Casa X")
