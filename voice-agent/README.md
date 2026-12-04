# Agente de Kuttiwana (Kutti)

Núcleo del agente conversacional: Claude con las herramientas del API ([ADR-0005](../docs/adr/0005-agente-con-herramientas.md), [ADR-0022](../docs/adr/0022-arquitectura-de-ia.md)). Hoy conversa por **texto en la terminal**; el mismo núcleo se conectará a la voz con LiveKit ([ADR-0006](../docs/adr/0006-arquitectura-de-voz-en-cascada.md)).

## Cómo conversar con Kutti en tu Mac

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
