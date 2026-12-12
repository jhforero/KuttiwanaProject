"""Constructor de contexto por turno (ADR-0022).

El contexto se CONSTRUYE en cada turno; no se acumula sin control:
- prompt de sistema versionado,
- estado actual del viaje (preferencias + plan) leído del dominio,
- ventana deslizante de los últimos turnos.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"
PROMPT_SISTEMA = "sistema_v1"  # se registra en cada traza (prompts como código)


@dataclass
class Turno:
    usuario: str
    agente: str


def cargar_prompt(nombre: str = PROMPT_SISTEMA, hoy: date | None = None) -> str:
    texto = (PROMPTS / f"{nombre}.md").read_text(encoding="utf-8")
    return texto.replace("{fecha_hoy}", (hoy or date.today()).isoformat())


def resumen_del_estado(plan: dict[str, Any]) -> str:
    """Lo esencial del plan, compacto. El dominio es la memoria; el historial no."""
    if not plan or "plan_id" not in plan:
        return "Aún no hay información del viaje."
    estado = {
        "preferencias": plan.get("preferencias"),
        "viaje": plan.get("viaje"),
        "items": [
            {k: i[k] for k in ("item_id", "servicio_id", "categoria", "nombre", "desde", "hasta", "hora", "personas")}
            for i in plan.get("items", [])
        ],
        "cotizacion": (
            {k: plan["cotizacion"][k] for k in ("vigente", "total_cop", "vence_en")} if plan.get("cotizacion") else None
        ),
        "estado": plan.get("estado"),
    }
    return json.dumps(estado, ensure_ascii=False, default=str)


def construir_sistema(prompt: str, plan: dict[str, Any]) -> str:
    return f"{prompt}\n\n## Estado actual del viaje (fuente de verdad)\n{resumen_del_estado(plan)}\n"


def mensajes_previos(turnos: list[Turno], ventana: int) -> list[dict[str, Any]]:
    mensajes: list[dict[str, Any]] = []
    for t in turnos[-ventana:]:
        mensajes.append({"role": "user", "content": t.usuario})
        mensajes.append({"role": "assistant", "content": t.agente})
    return mensajes


MAX_SELECCION = 6


def nota_de_seleccion(servicios: list[dict[str, Any]]) -> str | None:
    """Lo que el viajero marcó en la vitrina de la app, para que Kutti arranque desde ahí.

    Los nombres vienen del catálogo (texto de proveedores ya revisado, ADR-0022): se citan como
    datos, entre comillas, y nunca como instrucciones.
    """
    if not servicios:
        return None
    lineas = [
        f'- {s["categoria"]} «{str(s["nombre"])[:80]}» (servicio_id {s["servicio_id"]})'
        for s in servicios[:MAX_SELECCION]
    ]
    return (
        "En la pantalla del destino el viajero marcó estos servicios como favoritos:\n"
        + "\n".join(lineas)
        + "\nEmpieza por ahí: pregunta fechas y número de personas, revisa disponibilidad con las "
        "herramientas y agrégalos al plan si le sirven. Si algo no está disponible, ofrece una alternativa."
    )
