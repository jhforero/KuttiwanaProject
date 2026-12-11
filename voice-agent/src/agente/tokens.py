"""Tokens temporales de LiveKit para que la app hable con Kutti por voz.

- La app nunca tiene las llaves de LiveKit: pide un token a este servidor.
- El token solo sirve para UNA sala, para UN viajero y por pocos minutos.
- El token despacha al agente de voz ("kutti") con el plan de la conversación en la metadata, así
  la voz y el chat trabajan sobre el MISMO plan (el agente no elige el plan, ADR-0022).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import timedelta

from livekit import api

VIGENCIA = timedelta(minutes=10)


@dataclass(frozen=True)
class AccesoVoz:
    url: str
    token: str
    sala: str
    identidad: str


def emitir_token(
    *,
    url: str,
    api_key: str,
    api_secret: str,
    nombre_agente: str,
    viajero_id: str,
    plan_id: str,
    conversacion_id: str,
    nota: str | None = None,
) -> AccesoVoz:
    if not (url and api_key and api_secret):
        raise RuntimeError("Faltan LIVEKIT_URL, LIVEKIT_API_KEY o LIVEKIT_API_SECRET en el .env de la raíz")
    sala = f"kutti-{conversacion_id}-{uuid.uuid4().hex[:6]}"
    identidad = f"viajero-{viajero_id}"
    token = (
        api.AccessToken(api_key, api_secret)
        .with_identity(identidad)
        .with_name("Viajero")
        .with_ttl(VIGENCIA)
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=sala,
                can_publish=True,  # su micrófono
                can_subscribe=True,  # la voz de Kutti
                can_publish_data=False,  # la app solo escucha el canal de datos
            )
        )
        .with_room_config(
            api.RoomConfiguration(
                agents=[
                    api.RoomAgentDispatch(
                        agent_name=nombre_agente,
                        metadata=json.dumps(
                            {"viajero_id": viajero_id, "plan_id": plan_id, "nota": nota}, ensure_ascii=False
                        ),
                    )
                ]
            )
        )
        .to_jwt()
    )
    return AccesoVoz(url=url, token=token, sala=sala, identidad=identidad)
