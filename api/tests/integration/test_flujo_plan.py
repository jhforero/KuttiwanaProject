"""Flujo del plan: el agente arma, cotiza y sugiere; solo el viajero confirma."""

from __future__ import annotations

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from tests.integration.conftest import URL
from tests.integration.test_flujo_catalogo import (
    _casa,
    _noches_libres,
    _proveedor_verificado,
    _temporadas,
    como,
)

VIAJERO = {"X-Demo-Actor": "viajero:v-1"}


def _lancha(pid: str) -> dict:
    return {
        "id": "srv-lancha",
        "proveedor_id": pid,
        "categoria": "actividad",
        "subtipo": "lancha",
        "nombre": "Snorkel en Islas del Rosario",
        "descripcion": "Salida en lancha con snorkel en el arrecife.",
        "zona": "Islas del Rosario",
        "capacidad": 10,
        "unidad_precio": "por_persona",
        "tarifas_centavos": {"alta": 20_000_000, "baja": 15_000_000},
        "politica_cancelacion": "flexible",
        "etiquetas": ["snorkel"],
        "detalles": {"horarios": ["08:00"], "duracion_horas": 4},
    }


async def _catalogo(c: httpx.AsyncClient) -> None:
    """Casa en Barú libre del 1 al 7 de febrero y lancha con 10 cupos esos días."""
    await _temporadas(c)
    await _proveedor_verificado(c, "prov-casa")
    await _proveedor_verificado(c, "prov-lancha", rol="operador_actividades")
    casa = _casa("prov-casa") | {"sugerencias": ["srv-lancha"]}
    assert (await c.post("/catalogo/servicios", headers=como("prov-casa"), json=casa)).status_code == 201
    lancha = await c.post("/catalogo/servicios", headers=como("prov-lancha"), json=_lancha("prov-lancha"))
    assert lancha.status_code == 201
    await _noches_libres(c, "prov-casa")
    r = await c.put(
        "/catalogo/servicios/srv-lancha/disponibilidad",
        headers=como("prov-lancha"),
        json={"entradas": [{"fecha": f"2027-02-{d:02d}", "hora": "08:00", "cupos": 10} for d in range(1, 8)]},
    )
    assert r.status_code == 200, r.text


async def _herramienta(c: httpx.AsyncClient, nombre: str, actor: dict = VIAJERO, **datos) -> httpx.Response:
    return await c.post(f"/herramientas/{nombre}", headers=actor, json=datos)


async def _plan_con_casa_y_lancha(c: httpx.AsyncClient) -> str:
    await _catalogo(c)
    plan_id = (await c.post("/sesiones", headers=VIAJERO, json={})).json()["plan_id"]
    r = await _herramienta(c, "agregar_alojamiento", plan_id=plan_id, servicio_id="srv-casa",
                           llegada="2027-02-02", salida="2027-02-05", personas=2)
    assert r.status_code == 200, r.text
    r = await _herramienta(c, "agregar_actividad", plan_id=plan_id, servicio_id="srv-lancha",
                           fecha="2027-02-03", hora="08:00", personas=2)
    assert r.status_code == 200, r.text
    return plan_id


async def test_el_agente_arma_y_cotiza_y_el_viajero_confirma(cliente):
    plan_id = await _plan_con_casa_y_lancha(cliente)

    r = await _herramienta(cliente, "cotizar_plan", plan_id=plan_id)
    cot = r.json()
    assert cot["cotizable"] is True
    c = cot["cotizacion"]
    # Casa: 3 noches de temporada baja a $300.000; lancha: 2 personas a $150.000
    assert [linea["subtotal_cop"] for linea in c["lineas"]] == [900_000, 300_000]
    assert c["subtotal_cop"] == 1_200_000
    assert c["tarifa_servicio_cop"] == 96_000  # 8 %
    assert c["total_cop"] == 1_296_000
    assert "no puedes confirmar ni pagar" in cot["nota_para_el_agente"]

    r = await cliente.post(f"/planes/{plan_id}/confirmacion", headers=VIAJERO)
    assert r.status_code == 200 and r.json()["estado"] == "CONFIRMADO"

    motor = create_async_engine(URL)
    async with motor.connect() as conexion:
        fila = (await conexion.execute(text("SELECT tipo, datos FROM planning.outbox"))).one()
    await motor.dispose()
    assert fila.tipo == "planning.PlanConfirmado.v1"
    assert fila.datos["total_centavos"] == 129_600_000


async def test_el_agente_no_tiene_herramienta_para_confirmar_ni_pagar(cliente):
    nombres = {t["name"] for t in (await cliente.get("/herramientas")).json()}
    assert not any(p in n for n in nombres for p in ("confirm", "pag", "reserv"))


async def test_herramientas_de_agregar_son_idempotentes(cliente):
    plan_id = await _plan_con_casa_y_lancha(cliente)
    r = await _herramienta(cliente, "agregar_alojamiento", plan_id=plan_id, servicio_id="srv-casa",
                           llegada="2027-02-02", salida="2027-02-05", personas=2)
    assert len(r.json()["items"]) == 2


async def test_no_se_agrega_lo_que_no_esta_disponible(cliente):
    await _catalogo(cliente)
    plan_id = (await cliente.post("/sesiones", headers=VIAJERO, json={})).json()["plan_id"]
    r = await _herramienta(cliente, "agregar_alojamiento", plan_id=plan_id, servicio_id="srv-casa",
                           llegada="2027-02-06", salida="2027-02-10", personas=2)
    assert r.status_code == 422
    assert "Sin disponibilidad" in r.json()["detalle"]


async def test_si_algo_se_ocupa_la_cotizacion_lo_reporta_para_ofrecer_alternativas(cliente):
    plan_id = await _plan_con_casa_y_lancha(cliente)
    # Se llena la lancha después de agregarla (otro viajero la compró)
    await cliente.put(
        "/catalogo/servicios/srv-lancha/disponibilidad",
        headers=como("prov-lancha"),
        json={"entradas": [{"fecha": "2027-02-03", "hora": "08:00", "cupos": 1}]},
    )
    r = await _herramienta(cliente, "cotizar_plan", plan_id=plan_id)
    resultado = r.json()
    assert resultado["cotizable"] is False
    [problema] = resultado["no_disponibles"]
    assert problema["nombre"] == "Snorkel en Islas del Rosario"
    assert "quedan 1" in problema["motivo"]


async def test_la_cotizacion_vence(cliente, reloj):
    plan_id = await _plan_con_casa_y_lancha(cliente)
    await _herramienta(cliente, "cotizar_plan", plan_id=plan_id)
    reloj.avanzar(minutes=16)

    r = await cliente.post(f"/planes/{plan_id}/confirmacion", headers=VIAJERO)
    assert r.status_code == 422
    assert "venció" in r.json()["detalle"]
    plan = (await _herramienta(cliente, "ver_plan", plan_id=plan_id)).json()
    assert plan["cotizacion"]["vigente"] is False


async def test_otro_viajero_no_puede_tocar_el_plan(cliente):
    plan_id = await _plan_con_casa_y_lancha(cliente)
    otro = {"X-Demo-Actor": "viajero:intruso"}
    assert (await _herramienta(cliente, "ver_plan", actor=otro, plan_id=plan_id)).status_code == 403
    assert (await cliente.post(f"/planes/{plan_id}/confirmacion", headers=otro)).status_code == 403


async def test_sugerencias_priorizan_lo_relacionado_y_respetan_el_no(cliente):
    await _catalogo(cliente)
    plan_id = (await cliente.post("/sesiones", headers=VIAJERO, json={})).json()["plan_id"]
    await _herramienta(cliente, "agregar_alojamiento", plan_id=plan_id, servicio_id="srv-casa",
                       llegada="2027-02-02", salida="2027-02-05", personas=2)

    r = await _herramienta(cliente, "sugerir_extras", plan_id=plan_id)
    [sugerencia] = r.json()["sugerencias"]
    assert sugerencia["servicio_id"] == "srv-lancha"
    assert sugerencia["fecha"] == "2027-02-02"
    assert "anfitrión" in sugerencia["motivo"]
    assert "una sola sugerencia por turno" in r.json()["nota_para_el_agente"]

    await _herramienta(cliente, "descartar_sugerencia", plan_id=plan_id, servicio_id="srv-lancha")
    r = await _herramienta(cliente, "sugerir_extras", plan_id=plan_id)
    assert r.json()["sugerencias"] == []


async def test_las_preferencias_quedan_en_la_sesion(cliente):
    plan_id = (await cliente.post("/sesiones", headers=VIAJERO, json={})).json()["plan_id"]
    await _herramienta(cliente, "actualizar_preferencias", plan_id=plan_id, destino="Cartagena", personas=2)
    r = await _herramienta(cliente, "actualizar_preferencias", plan_id=plan_id, intereses=["snorkel"])
    p = r.json()["preferencias"]
    assert (p["destino"], p["personas"], p["intereses"]) == ("Cartagena", 2, ["snorkel"])
