"""Servidor HTTP del agente con modelo simulado y API simulada (sin Claude, sin red)."""

from __future__ import annotations

import httpx

from agente.servidor import crear_app
from tests.test_agente import ApiFalsa, ModeloGuionado, decir, llamar


async def _cliente(guion):
    falsa = ApiFalsa()
    app = crear_app(fabrica_modelo=lambda: ModeloGuionado(list(guion)), transporte_api=httpx.MockTransport(falsa))
    ciclo = app.router.lifespan_context(app)
    await ciclo.__aenter__()
    cliente = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agente")
    return falsa, cliente, ciclo


async def test_conversacion_completa_desde_la_app():
    falsa, c, ciclo = await _cliente([llamar("cotizar_plan"), decir("Son $1.296.000 con la tarifa de servicio.")])
    try:
        r = await c.post("/conversaciones", json={"viajero_id": "app-jean"})
        assert r.status_code == 201
        conv = r.json()
        assert conv["plan_id"] == "plan-mio" and "Kutti" in conv["saludo"]

        r = await c.post(f"/conversaciones/{conv['conversacion_id']}/mensajes", json={"texto": "¿Cuánto es?"})
        assert r.status_code == 200
        cuerpo = r.json()
        assert cuerpo["respuesta"] == "Son $1.296.000 con la tarifa de servicio."
        assert cuerpo["herramientas"] == ["cotizar_plan"]
        # El agente actúa como el viajero de la app y sobre su propio plan
        _, datos, encabezados = next(x for x in falsa.llamadas if x[0] == "/herramientas/cotizar_plan")
        assert encabezados["x-demo-actor"] == "viajero:app-jean" and datos["plan_id"] == "plan-mio"
    finally:
        await c.aclose()
        await ciclo.__aexit__(None, None, None)


async def test_conversacion_inexistente_y_validaciones():
    _, c, ciclo = await _cliente([])
    try:
        assert (await c.post("/conversaciones/conv-nada/mensajes", json={"texto": "hola"})).status_code == 404
        assert (await c.post("/conversaciones", json={"viajero_id": "Con Espacios"})).status_code == 422
        r = await c.post("/conversaciones", json={"viajero_id": "app-jean"})
        cid = r.json()["conversacion_id"]
        assert (await c.post(f"/conversaciones/{cid}/mensajes", json={"texto": ""})).status_code == 422
    finally:
        await c.aclose()
        await ciclo.__aexit__(None, None, None)


async def test_sin_llave_de_anthropic_responde_503():
    def sin_llave():
        raise RuntimeError("Falta ANTHROPIC_API_KEY")

    app = crear_app(fabrica_modelo=sin_llave, transporte_api=httpx.MockTransport(ApiFalsa()))
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agente") as c:
            r = await c.post("/conversaciones", json={"viajero_id": "app-jean"})
    assert r.status_code == 503 and "ANTHROPIC_API_KEY" in r.json()["detail"]
