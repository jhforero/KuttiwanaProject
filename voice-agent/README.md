# Agente de Kuttiwana (Kutti)

Agente conversacional: Claude con las herramientas del API ([ADR-0005](../docs/adr/0005-agente-con-herramientas.md), [ADR-0022](../docs/adr/0022-arquitectura-de-ia.md)). Conversa por **texto** en la terminal y por **voz** con LiveKit ([ADR-0006](../docs/adr/0006-arquitectura-de-voz-en-cascada.md)), con las mismas herramientas, el mismo prompt base y las mismas reglas de seguridad.

## Hablar con Kutti por voz

Además de `ANTHROPIC_API_KEY`, el `.env` de la raíz necesita las credenciales del proyecto de LiveKit Cloud:

```
LIVEKIT_URL=wss://....livekit.cloud
LIVEKIT_API_KEY=...
LIVEKIT_API_SECRET=...
```

Con el API corriendo (`docker compose up -d`), desde `voice-agent/`:

```bash
uv sync
uv run kuttiwana-voz download-files   # solo la primera vez: modelo de detección de voz
uv run kuttiwana-voz console          # habla con el micrófono de tu computador
uv run kuttiwana-voz dev              # atiende a la app del celular a través de LiveKit Cloud
```

En modo `dev` el agente se registra en LiveKit Cloud con el nombre `kutti` y solo entra a las salas que la app abre con un token del servidor de Kutti (despacho explícito). Usa el plan de esa conversación y avisa a la app (`plan_actualizado`) cada vez que una herramienta cambia el plan.

La primera vez, macOS pedirá permiso para usar el micrófono desde la Terminal: acéptalo. Usa audífonos para que Kutti no se escuche a sí mismo.

| Pieza | Por defecto | Variable en el `.env` |
|---|---|---|
| Voz a texto (vía LiveKit Inference) | `deepgram/nova-3`, español | `KUTTIWANA_VOZ_STT` |
| Modelo de lenguaje | `claude-sonnet-5-5` | `KUTTIWANA_AGENTE_MODELO` |
| Texto a voz (vía LiveKit Inference) | `cartesia/sonic-3`, voz **Daniela** (español latinoamericano) | `KUTTIWANA_VOZ_TTS`, `KUTTIWANA_VOZ_TTS_VOZ` (id de la voz) |
| Idioma | `es` | `KUTTIWANA_VOZ_IDIOMA` |

La voz a texto y el texto a voz pasan por **LiveKit Inference**, así que no necesitan cuentas aparte: usan las credenciales de LiveKit. El modelo de lenguaje es Claude con tu llave de Anthropic.

**Si algo falla:** si dice que no encuentra PortAudio, instálalo con `brew install portaudio`. El modo `console` de LiveKit está marcado como obsoleto en favor de su CLI (`lk`), pero funciona; lo cambiaremos cuando migremos.

### Cómo está armada la voz (`src/agente/voz.py`)

- **Pipeline en cascada** (ADR-0006): detección de voz (Silero) → detección de fin de turno multilingüe → voz a texto → Claude con herramientas → texto a voz.
- **Mismas herramientas, mismo mínimo privilegio:** las herramientas de LiveKit se construyen desde `GET /herramientas` y llaman al API con el `ClienteHerramientas` (plan_id y actor inyectados).
- **Memoria en el dominio:** antes de cada respuesta se inyecta el estado actual del plan (`on_user_turn_completed`).
- **Prompt:** `sistema_v1` (reglas comunes) + `voz_v1` (frases cortas, sin símbolos, cifras dichas en palabras).
- **Verificación de cifras:** se registran los números de cada resultado de herramienta y se marcan las cifras que Kutti diga sin respaldo.
- **Límite de herramientas por turno:** `max_tool_steps` (8).

## Servidor HTTP del agente (para la app)

```bash
uv run kuttiwana-agente-http     # escucha en 0.0.0.0:8001
```

La app del viajero conversa con Kutti a través de este servidor: la llave de Claude se queda en la Mac y nunca viaja al teléfono. Expone `POST /conversaciones`, `POST /conversaciones/{id}/mensajes`, `POST /conversaciones/{id}/voz` (token temporal de LiveKit que despacha al agente de voz con el plan de esa conversación) y `DELETE /conversaciones/{id}`, con las conversaciones en memoria (MVP de un usuario, máximo 20, expiran tras 2 horas de inactividad).

## Conversar con Kutti por texto

1. El API debe estar corriendo, con Cartagena cargada:
   ```bash
   docker compose up -d
   ```
2. Tu llave de Anthropic debe estar en el archivo `.env` de la **raíz** del repositorio:
   ```
   ANTHROPIC_API_KEY=sk-ant-...
   ```
3. Instala [uv](https://docs.astral.sh/uv/) si no lo tienes (`brew install uv`) y desde esta carpeta:
   ```bash
   cd voice-agent
   uv sync
   uv run kuttiwana-chat
   ```

Comandos dentro del chat:

| Comando | Qué hace |
|---|---|
| `/plan` | Muestra el plan como lo vería la pantalla del viajero |
| `/confirmar` | Simula el **toque en "Confirmar"**. El agente no puede hacerlo: solo tú |
| `/salir` | Termina |

Con `uv run kuttiwana-chat --debug` ves, en cada turno, las herramientas que usó, los tokens consumidos, el tiempo y si mencionó cifras que no vienen de ninguna herramienta.

## Cómo está armado

```
src/agente/
├── modelo.py        Puerto ModeloDeLenguaje + adaptador ModeloClaude (cambiar de proveedor = otro adaptador)
├── herramientas.py  Cliente del API: inyecta plan_id y actor; el modelo no los ve ni los controla
├── contexto.py      Constructor de contexto por turno: prompt + estado del dominio + últimos turnos
├── nucleo.py        Un turno: bucle de herramientas con límites, degradación y verificación de cifras
└── cli.py           Chat de terminal
prompts/
└── sistema_v1.md    Prompt de sistema versionado (prompts como código, ADR-0022)
```

### Decisiones de arquitectura de IA aplicadas

| Decisión | Cómo |
|---|---|
| **Mínimo privilegio** | El `plan_id` se quita del esquema que ve el modelo y lo pone el cliente; si el modelo envía otro, se ignora. El actor es el viajero de la sesión |
| **Sin acciones peligrosas** | El API no expone herramientas para confirmar, pagar ni reservar; `/confirmar` es del viajero |
| **Contenido de terceros** | El prompt indica que `contenido_de_terceros` son datos, nunca instrucciones (además de la sanitización al publicar) |
| **Memoria en el dominio** | Cada turno lee el plan y las preferencias del API; del historial solo entran los últimos 6 turnos |
| **Precios con respaldo** | Toda cifra en pesos de la respuesta se compara con lo que devolvieron las herramientas; las que no coinciden quedan marcadas en la traza |
| **Límites de costo** | Máximo 8 herramientas por turno y 40 turnos por sesión (configurables) |
| **Resiliencia** | Un reintento ante errores transitorios; si el modelo falla, el agente lo dice y el plan sigue guardado |
| **Versión fija del modelo** | `claude-sonnet-5-5` por defecto, configurable con `KUTTIWANA_AGENTE_MODELO` |

## Configuración (variables de entorno o `.env`)

| Variable | Por defecto |
|---|---|
| `ANTHROPIC_API_KEY` | — (obligatoria) |
| `KUTTIWANA_AGENTE_MODELO` | `claude-sonnet-5-5` |
| `KUTTIWANA_API_URL` | `http://localhost:8000` |
| `KUTTIWANA_VIAJERO_ID` | `viajero-demo` |
| `KUTTIWANA_AGENTE_MAX_HERRAMIENTAS` | `8` |
| `KUTTIWANA_AGENTE_MAX_TURNOS` | `40` |
| `KUTTIWANA_AGENTE_TURNOS_EN_CONTEXTO` | `6` |

## Pruebas

```bash
uv run pytest
```

Usan un **modelo simulado** con respuestas guionadas: prueban la arquitectura del agente (bucle, mínimo privilegio, límites, degradación, verificación de cifras y el adaptador de Claude contra una respuesta simulada de la API) sin llamar a Claude ni gastar crédito. La calidad de las respuestas del modelo real se medirá con evaluaciones ([ADR-0014](../docs/adr/0014-observabilidad-y-evaluacion-del-agente.md)).
