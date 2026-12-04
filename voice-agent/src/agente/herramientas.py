"""Cliente de las herramientas del API de Kuttiwana.

Mínimo privilegio (ADR-0022):
- El agente trabaja sobre UN plan: el `plan_id` lo pone este cliente, no el modelo. Se quita del
  esquema que ve el LLM, así que no puede apuntar a otro plan aunque lo intente.
- El actor es el viajero de la sesión (ADR-0018); el modelo no lo elige.
- Solo se exponen las herramientas que publica el API; ninguna confirma, paga ni reserva.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class ResultadoHerramienta:
    contenido: dict[str, Any]
    es_error: bool = False

    def como_texto(self) -> str:
        return json.dumps(self.contenido, ensure_ascii=False)


def _sin_plan_id(definicion: dict[str, Any]) -> dict[str, Any]:
    d = copy.deepcopy(definicion)
    esquema = d["input_schema"]
    esquema.get("properties", {}).pop("plan_id", None)
    if "required" in esquema:
        esquema["required"] = [r for r in esquema["required"] if r != "plan_id"]
    return d


class ClienteHerramientas:
    def __init__(self, cliente_http: httpx.AsyncClient, viajero_id: str) -> None:
        self._http = cliente_http
        self._viajero_id = viajero_id
        self._con_plan: set[str] = set()
        self.plan_id: str | None = None

    @property
    def _encabezados(self) -> dict[str, str]:
        return {"X-Demo-Actor": f"viajero:{self._viajero_id}"}

    async def iniciar_sesion(self) -> str:
        r = await self._http.post("/sesiones", json={}, headers=self._encabezados)
        r.raise_for_status()
        self.plan_id = r.json()["plan_id"]
        return self.plan_id

    async def definiciones(self) -> list[dict[str, Any]]:
        r = await self._http.get("/herramientas")
        r.raise_for_status()
        definiciones = r.json()
        self._con_plan = {d["name"] for d in definiciones if "plan_id" in d["input_schema"].get("properties", {})}
        return [_sin_plan_id(d) for d in definiciones]

    async def ejecutar(self, nombre: str, argumentos: dict[str, Any]) -> ResultadoHerramienta:
        datos = dict(argumentos)
        datos.pop("plan_id", None)  # aunque el modelo lo envíe, manda el de la sesión
        if nombre in self._con_plan:
            datos["plan_id"] = self.plan_id
        try:
            r = await self._http.post(f"/herramientas/{nombre}", json=datos, headers=self._encabezados)
        except httpx.HTTPError as e:
            return ResultadoHerramienta({"error": "El servicio no respondió", "detalle": str(e)}, es_error=True)
        if r.status_code == 404 and "Not Found" in r.text:
            return ResultadoHerramienta({"error": f"La herramienta {nombre} no existe"}, es_error=True)
        cuerpo = r.json() if r.content else {}
        if r.status_code >= 400:
            # Los errores de negocio (422) le sirven al modelo para explicar y ofrecer alternativas
            return ResultadoHerramienta(cuerpo if isinstance(cuerpo, dict) else {"error": cuerpo}, es_error=True)
        return ResultadoHerramienta(cuerpo)

    async def ver_plan(self) -> dict[str, Any]:
        return (await self.ejecutar("ver_plan", {})).contenido

    async def confirmar_en_pantalla(self) -> dict[str, Any]:
        """Simula el toque del viajero en la pantalla (ADR-0007). El modelo no tiene acceso a esto."""
        r = await self._http.post(f"/planes/{self.plan_id}/confirmacion", headers=self._encabezados)
        return r.json()
