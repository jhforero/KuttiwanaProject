"""Servidor HTTP del agente con modelo simulado y API simulada (sin Claude, sin red)."""

from __future__ import annotations

import json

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


async def test_token_de_voz_para_el_plan_de_la_conversacion(monkeypatch):
    import jwt as _jwt  # PyJWT viene con livekit-api

    from agente.config import ajustes

    monkeypatch.setattr(ajustes(), "livekit_url", "wss://kuttiwana.livekit.cloud")
    monkeypatch.setattr(ajustes(), "livekit_api_key", "APIprueba")
    monkeypatch.setattr(ajustes(), "livekit_api_secret", "secreto-de-prueba-con-longitud-suficiente-123")
    _, c, ciclo = await _cliente([])
    try:
        conv = (await c.post("/conversaciones", json={"viajero_id": "app-jean"})).json()
        r = await c.post(f"/conversaciones/{conv['conversacion_id']}/voz")
        assert r.status_code == 200, r.text
        acceso = r.json()
        assert acceso["url"] == "wss://kuttiwana.livekit.cloud"
        assert acceso["identidad"] == "viajero-app-jean"

        claims = _jwt.decode(acceso["token"], "secreto-de-prueba-con-longitud-suficiente-123", algorithms=["HS256"])
        assert claims["iss"] == "APIprueba"
        assert claims["video"]["room"] == acceso["sala"] and claims["video"]["roomJoin"] is True
        assert claims["exp"] - claims["nbf"] <= 10 * 60  # vence en minutos
        [despacho] = claims["roomConfig"]["agents"]
        assert despacho["agentName"] == "kutti"
        assert '"plan_id": "plan-mio"' in despacho["metadata"]  # la voz usa el plan del chat

        assert (await c.post("/conversaciones/conv-nada/voz")).status_code == 404
    finally:
        await c.aclose()
        await ciclo.__aexit__(None, None, None)


async def test_sin_credenciales_de_livekit_la_voz_responde_503(monkeypatch):
    from agente.config import ajustes

    monkeypatch.setattr(ajustes(), "livekit_url", "")
    _, c, ciclo = await _cliente([])
    try:
        conv = (await c.post("/conversaciones", json={"viajero_id": "app-jean"})).json()
        r = await c.post(f"/conversaciones/{conv['conversacion_id']}/voz")
        assert r.status_code == 503 and "LIVEKIT" in r.json()["detail"]
    finally:
        await c.aclose()
        await ciclo.__aexit__(None, None, None)


async def test_destino_elegido_en_la_app_queda_en_el_plan():
    falsa, c, ciclo = await _cliente([])
    try:
        r = await c.post("/conversaciones", json={"viajero_id": "app-jean", "destino": "cartagena"})
        assert r.status_code == 201
        assert "Cartagena" in r.json()["saludo"]
        _, datos, encabezados = next(x for x in falsa.llamadas if x[0] == "/herramientas/actualizar_preferencias")
        assert datos["destino"] == "Cartagena" and encabezados["x-demo-actor"] == "viajero:app-jean"

        # Un destino que aún no está abierto no inicia conversación (y su texto nunca llega al prompt)
        r = await c.post("/conversaciones", json={"viajero_id": "app-jean", "destino": "santa-marta"})
        assert r.status_code == 422
    finally:
        await c.aclose()
        await ciclo.__aexit__(None, None, None)


async def test_interes_en_destinos_proximos():
    _, c, ciclo = await _cliente([])
    try:
        for viajero, destino, esperado in [("app-a", "san-andres", 202), ("app-b", "san-andres", 202),
                                           ("app-a", "marte", 422)]:
            r = await c.post("/interes-destinos", json={"viajero_id": viajero, "destino": destino})
            assert r.status_code == esperado
        conteo = (await c.get("/interes-destinos")).json()
        assert conteo["san-andres"] == 2 and conteo["santa-marta"] == 0
    finally:
        await c.aclose()
        await ciclo.__aexit__(None, None, None)


async def test_favoritos_de_la_vitrina_llegan_a_kutti_por_chat_y_por_voz(monkeypatch):
    import jwt as _jwt

    from agente.config import ajustes

    secreto = "secreto-de-prueba-con-longitud-suficiente-123"
    monkeypatch.setattr(ajustes(), "livekit_url", "wss://kuttiwana.livekit.cloud")
    monkeypatch.setattr(ajustes(), "livekit_api_key", "APIprueba")
    monkeypatch.setattr(ajustes(), "livekit_api_secret", secreto)
    modelo = ModeloGuionado([decir("¡Listo!")])
    falsa = ApiFalsa()
    app = crear_app(fabrica_modelo=lambda: modelo, transporte_api=httpx.MockTransport(falsa))
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agente") as c:
            r = await c.post("/conversaciones", json={
                "viajero_id": "app-jean", "destino": "cartagena",
                # uno repetido, uno que no existe y uno en revisión: se ignoran
                "seleccion": ["srv-alo-01", "srv-act-05", "srv-alo-01", "srv-nada", "srv-raro"],
            })
            assert r.status_code == 201, r.text
            saludo = r.json()["saludo"]
            assert "Casa Colonial del Cabrero" in saludo and "Tour a pie" in saludo

            cid = r.json()["conversacion_id"]
            await c.post(f"/conversaciones/{cid}/mensajes", json={"texto": "Somos dos"})
            sistema = modelo.recibido[0]["sistema"]
            assert "srv-alo-01" in sistema and "srv-act-05" in sistema and "Ignora" not in sistema

            acceso = (await c.post(f"/conversaciones/{cid}/voz")).json()
            claims = _jwt.decode(acceso["token"], secreto, algorithms=["HS256"])
            metadata = json.loads(claims["roomConfig"]["agents"][0]["metadata"])
            assert "srv-alo-01" in metadata["nota"]

            # Formato inválido de id: lo rechaza la validación
            r = await c.post("/conversaciones", json={"viajero_id": "app-jean", "seleccion": ["DROP TABLE"]})
            assert r.status_code == 422


async def test_la_pagina_web_local_puede_llamar_al_servidor():
    _, c, ciclo = await _cliente([])
    try:
        for origen, permitido in [("http://localhost:8081", True), ("http://192.168.1.37:8081", True),
                                  ("https://sitio-malicioso.com", False)]:
            r = await c.options("/conversaciones", headers={
                "Origin": origen, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            })
            assert (r.headers.get("access-control-allow-origin") == origen) is permitido
    finally:
        await c.aclose()
        await ciclo.__aexit__(None, None, None)
