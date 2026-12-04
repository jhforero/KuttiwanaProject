"""Pruebas del dominio de Planificación (núcleo): sin base de datos ni red."""

from datetime import UTC, date, datetime, timedelta

import pytest

from kuttiwana.planning.domain.plan import (
    EVENTO_PLAN_CONFIRMADO,
    EstadoPlan,
    ItemsNoDisponibles,
    Plan,
    PrecioDeItem,
)
from kuttiwana.planning.domain.sesion import Preferencias
from kuttiwana.shared.dinero import Dinero
from kuttiwana.shared.errores import ReglaDeNegocioViolada

AHORA = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
D = date


def _plan_con_casa() -> Plan:
    plan = Plan(id="plan-1", sesion_id="ses-1", viajero_id="v-1")
    plan.agregar_alojamiento("i-casa", "srv-casa", "Casa", D(2027, 3, 8), D(2027, 3, 11), 2, ("srv-plancton",))
    return plan


def _precios(plan: Plan, **subtotales_pesos: int) -> dict[str, PrecioDeItem]:
    return {
        i.id: PrecioDeItem(i.id, True, Dinero.desde_pesos(subtotales_pesos[i.id.replace("-", "_")]), "moderada")
        for i in plan.items
    }


def test_agregar_el_mismo_item_dos_veces_no_lo_duplica():
    plan = _plan_con_casa()
    repetido = plan.agregar_alojamiento("i-otro", "srv-casa", "Casa", D(2027, 3, 8), D(2027, 3, 11), 2)
    assert repetido.id == "i-casa"
    assert len(plan.items) == 1


def test_estadias_no_se_solapan():
    plan = _plan_con_casa()
    with pytest.raises(ReglaDeNegocioViolada, match="se cruzan"):
        plan.agregar_alojamiento("i-2", "srv-otra", "Otra", D(2027, 3, 10), D(2027, 3, 12), 2)
    # El día de salida de una puede ser la llegada de la otra
    plan.agregar_alojamiento("i-3", "srv-otra", "Otra", D(2027, 3, 11), D(2027, 3, 13), 2)
    assert plan.rango_del_viaje() == (D(2027, 3, 8), D(2027, 3, 13))


def test_actividad_dentro_del_viaje():
    plan = _plan_con_casa()
    plan.agregar_actividad("i-act", "srv-plancton", "Plancton", D(2027, 3, 9), "19:30", 2)
    with pytest.raises(ReglaDeNegocioViolada, match="dentro del viaje"):
        plan.agregar_actividad("i-x", "srv-tour", "Tour", D(2027, 3, 20), "08:00", 2)


def test_cotizacion_suma_y_aplica_tarifa_de_servicio_redondeada_al_peso():
    plan = _plan_con_casa()
    plan.agregar_actividad("i-act", "srv-plancton", "Plancton", D(2027, 3, 9), "19:30", 2)
    c = plan.cotizar("cot-1", _precios(plan, i_casa=1_350_000, i_act=280_333), 800, AHORA, timedelta(minutes=15))
    assert c.subtotal == Dinero.desde_pesos(1_630_333)
    assert c.tarifa_servicio == Dinero.desde_pesos(130_427)  # 8 % = 130.426,64 → 130.427
    assert c.total == Dinero.desde_pesos(1_760_760)
    assert c.vence_en == AHORA + timedelta(minutes=15)


def test_cualquier_cambio_invalida_la_cotizacion():
    plan = _plan_con_casa()
    plan.cotizar("cot-1", _precios(plan, i_casa=100), 800, AHORA, timedelta(minutes=15))
    plan.agregar_actividad("i-act", "srv-plancton", "Plancton", D(2027, 3, 9), "19:30", 2)
    assert plan.cotizacion is None


def test_no_se_cotiza_con_items_no_disponibles():
    plan = _plan_con_casa()
    precios = {"i-casa": PrecioDeItem("i-casa", False, motivo="Sin disponibilidad: 2027-03-09")}
    with pytest.raises(ItemsNoDisponibles) as err:
        plan.cotizar("cot-1", precios, 800, AHORA, timedelta(minutes=15))
    assert err.value.problemas[0].motivo.startswith("Sin disponibilidad")


def test_un_plan_sin_alojamiento_no_se_cotiza():
    plan = Plan(id="plan-1", sesion_id="ses-1", viajero_id="v-1")
    plan.agregar_actividad("i-act", "srv-tour", "Tour", D(2027, 3, 9), "08:00", 2)
    with pytest.raises(ReglaDeNegocioViolada, match="alojamiento"):
        plan.cotizar("cot-1", _precios(plan, i_act=100), 800, AHORA, timedelta(minutes=15))


def test_confirmar_exige_cotizacion_vigente_y_emite_evento():
    plan = _plan_con_casa()
    with pytest.raises(ReglaDeNegocioViolada, match="cotizar"):
        plan.confirmar(AHORA)
    plan.cotizar("cot-1", _precios(plan, i_casa=1_000), 800, AHORA, timedelta(minutes=15))
    with pytest.raises(ReglaDeNegocioViolada, match="venció"):
        plan.confirmar(AHORA + timedelta(minutes=16))

    plan.confirmar(AHORA + timedelta(minutes=5))

    assert plan.estado is EstadoPlan.CONFIRMADO
    [evento] = plan.extraer_eventos()
    assert evento.tipo == EVENTO_PLAN_CONFIRMADO
    assert evento.datos["total_centavos"] == 108_000  # $1.000 + 8 % = $1.080
    assert evento.datos["lineas"][0]["esencial"] is True


def test_un_plan_confirmado_no_se_modifica():
    plan = _plan_con_casa()
    plan.cotizar("cot-1", _precios(plan, i_casa=1_000), 800, AHORA, timedelta(minutes=15))
    plan.confirmar(AHORA)
    with pytest.raises(ReglaDeNegocioViolada, match="confirmado"):
        plan.quitar("i-casa")


def test_preferencias_conservan_lo_que_no_cambia():
    p = Preferencias(destino="Cartagena", personas=2).con(intereses=("snorkel",), personas=None)
    assert (p.destino, p.personas, p.intereses) == ("Cartagena", 2, ("snorkel",))
    with pytest.raises(ReglaDeNegocioViolada):
        p.con(llegada=D(2027, 3, 10), salida=D(2027, 3, 8))
