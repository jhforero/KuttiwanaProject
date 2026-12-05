# ADR-0006: Arquitectura de voz: pipeline en cascada orquestado con LiveKit Agents

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

La voz es el gancho del producto ("un Jarvis para armar viajes") y de la demo de portafolio. Un agente de voz tiene requisitos que un chat no tiene:

- **Latencia conversacional:** una respuesta que tarda más de 1 a 1,5 segundos se siente rota.
- **Turnos de palabra:** detectar cuándo el usuario terminó de hablar y permitir interrupciones (*barge-in*).
- **Español colombiano:** acentos, nombres de lugares ("Barú", "Taganga", "Guatapé") y números (fechas, precios).
- **Herramientas:** el agente debe poder llamar a las herramientas de [ADR-0005](0005-agente-con-herramientas.md) a mitad de la conversación.

Hoy existen dos familias de arquitectura:

1. **Cascada (STT → LLM → TTS):** tres modelos especializados encadenados a través de texto.
2. **Speech-to-speech (S2S):** un solo modelo que recibe audio y produce audio (por ejemplo Realtime API de OpenAI, Gemini Live).

## Opciones consideradas

| Criterio | Cascada | Speech-to-speech |
|---|---|---|
| Latencia | Mayor; hay que optimizarla con *streaming* | Menor por diseño |
| Herramientas y control | Total: el LLM es intercambiable y las herramientas son estándar | Depende del proveedor |
| Depuración y auditoría | Hay transcripción de texto en cada turno | Más opaca |
| Intercambiar proveedores | Cada pieza por separado (STT, LLM, TTS) | Proveedor único |
| Costo | Controlable por componente | Generalmente mayor por minuto |

Para orquestar: construirlo a mano con WebSockets, usar una plataforma administrada (Vapi, Retell) o usar un framework abierto (LiveKit Agents, Pipecat).

## Decisión

**Pipeline en cascada orquestado con LiveKit Agents**, con el LLM detrás del mismo puerto que usa el chat de texto:

```
Navegador (WebRTC) ⇄ LiveKit ⇄ Worker del agente
                                 ├─ VAD + detección de turno
                                 ├─ STT en streaming (español)
                                 ├─ LLM con herramientas (ADR-0005) ──▶ API del monolito
                                 └─ TTS en streaming (voz en español latino)
```

Razones:

- **Control y auditoría:** cada turno deja transcripción, llamadas a herramientas y respuesta en texto. Es indispensable en un sistema que cotiza dinero.
- **Un solo cerebro para voz y texto:** el chat y la voz usan exactamente el mismo agente y las mismas herramientas; solo cambia el transporte.
- **Intercambiabilidad:** STT y TTS se eligen por calidad en español y se pueden cambiar sin tocar el dominio.
- **LiveKit Agents** resuelve transporte WebRTC, VAD, detección de turno e interrupciones; tiene SDK para Node.js, lo que mantiene un solo lenguaje (ver [ADR-0013](0013-stack-typescript-y-despliegue.md)).

**Técnicas de latencia obligatorias:**
- *Streaming* en las tres etapas (no esperar la frase completa para empezar a hablar).
- Frases de relleno naturales mientras corre una herramienta ("Déjame mirar qué hay disponible en Barú...").
- Respuestas habladas cortas; el detalle va a la pantalla (ver [ADR-0007](0007-voz-para-conversar-pantalla-para-confirmar.md)).

## Consecuencias

- ✅ Arquitectura de voz explicable y medible: un gran punto de conversación en entrevistas.
- ✅ Se puede comparar en el futuro con un modelo S2S detrás del mismo puerto, como un experimento documentado.
- ⚠️ La latencia es el riesgo técnico número uno; requiere el presupuesto y las mediciones de [ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md).
- ⚠️ El agente es un proceso de larga duración separado del monolito, con su propio despliegue y escalado.
- ⚠️ Costo por minuto de STT + LLM + TTS: se limita la duración de las sesiones en la demo pública.

## Criterio para revisar esta decisión

Si las mediciones muestran que la latencia percibida supera los 1,5 s en el percentil 50 aun con *streaming*, evaluar un modelo S2S manteniendo las herramientas y la transcripción.

## Nota de implementación (2026-12-04)

- **STT y TTS a través de LiveKit Inference:** en lugar de cuentas separadas con cada proveedor, la voz a texto y el texto a voz se consumen por LiveKit Inference con las credenciales del proyecto de LiveKit. Los proveedores siguen siendo intercambiables por configuración (`KUTTIWANA_VOZ_STT`, `KUTTIWANA_VOZ_TTS`). Valores iniciales: `deepgram/nova-3` y `cartesia/sonic-3` en español; se ajustarán según la calidad con acentos colombianos y nombres propios ("Barú", "Getsemaní").
- **LLM:** Claude mediante el plugin de Anthropic de LiveKit Agents (1.8). El plugin aún usa `httpx`, así que el SDK de Anthropic queda fijado en `<2` (la 2.x exige `httpx2`).
- **Mismo núcleo que el texto:** cliente de herramientas, prompt base y reglas de seguridad compartidas; la voz agrega un anexo de prompt (`voz_v1`).
- **Voz (2026-12-04):** la voz por defecto de Cartesia sonaba extranjera. Se probaron voces latinoamericanas y se eligió **Daniela** (`cartesia/sonic-3`, es-MX), la más natural para un público colombiano. No hay voces colombianas en la lista sugerida de LiveKit; queda pendiente explorar la biblioteca de Cartesia.
