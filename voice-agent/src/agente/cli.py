"""Chat de terminal con Kutti, el agente de Kuttiwana.

Uso (desde voice-agent/):
    uv run kuttiwana-chat            # conversación normal
    uv run kuttiwana-chat --debug    # muestra herramientas, tokens y tiempos de cada turno

Comandos:
    /plan        ver el plan como lo vería la pantalla
    /confirmar   simula el toque del viajero en "Confirmar" (el agente no puede hacerlo)
    /salir       terminar
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

import httpx

from agente.config import ajustes
from agente.herramientas import ClienteHerramientas
from agente.modelo import ModeloClaude
from agente.nucleo import Agente

BIENVENIDA = "¡Hola! Soy Kutti, tu asesor de viajes. ¿A dónde te gustaría ir?"


def _pesos(valor: int) -> str:
    return f"${valor:,}".replace(",", ".")


def _imprimir_plan(plan: dict) -> None:
    if not plan.get("items"):
        print("  (el plan está vacío)")
        return
    for i in plan["items"]:
        cuando = f"{i['desde']} → {i['hasta']}" if i["hasta"] else f"{i['desde']} {i['hora']}"
        print(f"  · {i['nombre']} — {cuando} — {i['personas']} personas")
    c = plan.get("cotizacion")
    if c:
        estado = "vigente" if c["vigente"] else "VENCIDA"
        print(f"  Subtotal {_pesos(c['subtotal_cop'])} + tarifa de servicio {_pesos(c['tarifa_servicio_cop'])}")
        print(f"  TOTAL {_pesos(c['total_cop'])} (cotización {estado})")
    else:
        print("  (sin cotizar)")
    print(f"  Estado: {plan['estado']}")


async def _leer(prompt: str) -> str:
    return await asyncio.get_running_loop().run_in_executor(None, input, prompt)


async def conversar(debug: bool) -> None:
    a = ajustes()
    logging.basicConfig(level=logging.INFO if debug else logging.ERROR, format="    [%(name)s] %(message)s")
    try:
        modelo = ModeloClaude(a.anthropic_api_key, a.modelo, a.max_tokens_respuesta)
    except RuntimeError as e:
        sys.exit(f"✗ {e}")

    async with httpx.AsyncClient(base_url=a.api_url, timeout=30) as http:
        try:
            (await http.get("/salud")).raise_for_status()
        except httpx.HTTPError:
            sys.exit(f"✗ No encuentro el API en {a.api_url}. ¿Corriste `docker compose up -d`?")

        herramientas = ClienteHerramientas(http, a.viajero_id)
        agente = Agente(
            modelo, herramientas,
            max_herramientas_por_turno=a.max_herramientas_por_turno,
            turnos_en_contexto=a.turnos_en_contexto,
            max_turnos=a.max_turnos,
        )
        plan_id = await agente.iniciar()
        print(f"\n(plan {plan_id} · modelo {a.modelo} · escribe /plan, /confirmar o /salir)\n")
        print(f"Kutti: {BIENVENIDA}\n")

        while True:
            try:
                texto = (await _leer("Tú: ")).strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not texto:
                continue
            if texto == "/salir":
                break
            if texto == "/plan":
                _imprimir_plan(await herramientas.ver_plan())
                print()
                continue
            if texto == "/confirmar":
                r = await herramientas.confirmar_en_pantalla()
                print(f"  ✓ Plan {r['estado']}\n" if "estado" in r else f"  ✗ {r.get('detalle', r)}\n")
                continue

            respuesta = await agente.turno(texto)
            print(f"\nKutti: {respuesta.texto}\n")
            if debug:
                t = respuesta.traza
                print(f"    herramientas={t.herramientas} tokens={t.tokens_entrada}/{t.tokens_salida} "
                      f"ms={t.duracion_ms}")
                if t.cifras_sin_respaldo:
                    print(f"    ⚠ cifras sin respaldo: {sorted(t.cifras_sin_respaldo)}")
                print()
    print("\n¡Buen viaje!")


def main() -> None:
    p = argparse.ArgumentParser(description="Chat de terminal con el agente de Kuttiwana")
    p.add_argument("--debug", action="store_true", help="muestra herramientas, tokens y tiempos")
    asyncio.run(conversar(p.parse_args().debug))


if __name__ == "__main__":
    main()
