# Kuttiwana: arquitectura de IA

Vista única de todas las decisiones de IA del proyecto. Cada sección resume y enlaza al ADR donde está la decisión completa.

**Principio rector:** el LLM conversa y decide qué consultar; **el dominio decide todo lo demás**. Precios, disponibilidad, reservas y pagos nunca dependen de lo que el modelo genere.

---

## 1. Vista general

```mermaid
flowchart LR
    U(["👤 Viajero"]) -- "voz" --> STT["STT<br/><small>streaming</small>"]
    STT --> CTX["Constructor de contexto<br/><small>prompt versionado + preferencias<br/>+ plan + resumen + últimos turnos</small>"]
    CTX --> LLM["LLM<br/><small>versión fija</small>"]
    LLM -- "llamadas a herramientas" --> TOOLS["Herramientas<br/><small>solo lectura o borrador del plan</small>"]
    TOOLS --> API["API (dominio)<br/><small>Catálogo · Planificación</small>"]
    API -- "datos estructurados +<br/>contenido de terceros marcado" --> LLM
    LLM --> TTS["TTS<br/><small>streaming</small>"] -- "voz" --> U
    API -- "tarjeta del plan" --> PANT["Pantalla<br/><small>confirmar y pagar</small>"]
    U -- "toque" --> PANT

    classDef ia fill:#1168bd,color:#fff,stroke:#0b4884
    classDef dom fill:#438dd5,color:#fff,stroke:#2e6295
    class STT,LLM,TTS ia
    class TOOLS,API,PANT,CTX dom
```

---

## 2. Decisiones por preocupación

| # | Preocupación | Decisión | ADR |
|---|---|---|---|
| 1 | **Patrón del agente** | Agente con herramientas y salida estructurada; el LLM orquesta, el dominio responde | [0005](../adr/0005-agente-con-herramientas.md) |
| 2 | **Alucinaciones de negocio** | Precios solo desde `cotizar_plan`; verificación posterior de los números mencionados | [0005](../adr/0005-agente-con-herramientas.md) |
| 3 | **Acciones peligrosas** | El agente no tiene herramientas de pago ni de reserva; las acciones con dinero son un toque en pantalla (humano en el ciclo) | [0005](../adr/0005-agente-con-herramientas.md), [0007](../adr/0007-voz-para-conversar-pantalla-para-confirmar.md) |
| 4 | **Inyección de prompts** | Contenido de terceros como datos marcados; sanitización al publicar; mínimo privilegio; evaluaciones adversarias | [0022](../adr/0022-arquitectura-de-ia.md) |
| 5 | **Memoria y contexto** | La memoria es el dominio (preferencias + plan); contexto construido por turno con ventana deslizante y resúmenes | [0005](../adr/0005-agente-con-herramientas.md), [0022](../adr/0022-arquitectura-de-ia.md) |
| 6 | **Voz** | Pipeline en cascada STT → LLM → TTS con LiveKit Agents; streaming y frases de relleno | [0006](../adr/0006-arquitectura-de-voz-en-cascada.md) |
| 7 | **Multimodalidad** | La voz resume, la pantalla detalla y confirma; cambio libre entre voz y texto | [0007](../adr/0007-voz-para-conversar-pantalla-para-confirmar.md) |
| 8 | **Búsqueda semántica** | Embeddings con pgvector en el modelo de lectura; búsqueda híbrida (filtros + similitud) en una consulta | [0017](../adr/0017-cqrs-catalogo-y-planificacion.md) |
| 9 | **Independencia del proveedor** | Puertos `LanguageModel`, `SpeechToText`, `TextToSpeech`; todo en la nube | [0005](../adr/0005-agente-con-herramientas.md), [0006](../adr/0006-arquitectura-de-voz-en-cascada.md) |
| 10 | **Prompts como código** | Prompts versionados en el repo; cada cambio ejecuta las evaluaciones | [0022](../adr/0022-arquitectura-de-ia.md) |
| 11 | **Evaluación** | Set de conversaciones de prueba en CI: herramientas, fidelidad de precios, política de upselling, guardrails, casos adversarios | [0014](../adr/0014-observabilidad-y-evaluacion-del-agente.md), [0022](../adr/0022-arquitectura-de-ia.md) |
| 12 | **Observabilidad** | Trazas OpenTelemetry por turno, con prompt, modelo, versión, latencia por etapa y costo | [0014](../adr/0014-observabilidad-y-evaluacion-del-agente.md) |
| 13 | **Latencia** | Presupuesto por etapa; voz a voz ≤ 1,2 s sin herramienta | [0014](../adr/0014-observabilidad-y-evaluacion-del-agente.md) |
| 14 | **Resiliencia** | Tiempos límite, reintento único, modelo de respaldo, degradación a texto | [0022](../adr/0022-arquitectura-de-ia.md) |
| 15 | **Costos** | Límites por sesión; costo por turno y por plan confirmado en las trazas | [0022](../adr/0022-arquitectura-de-ia.md) |
| 16 | **Versionado de modelos** | Versiones fijas; vectores marcados con su modelo de embeddings y regenerables | [0022](../adr/0022-arquitectura-de-ia.md) |
| 17 | **Privacidad** | No se guarda audio, solo transcripciones; datos mínimos | [0019](../adr/0019-datos-personales-y-voz.md) |

---

## 3. Superficie de confianza

Qué puede y qué no puede hacer el agente, aunque el modelo se equivoque o sea manipulado:

| El agente **puede** | El agente **no puede** |
|---|---|
| Buscar alojamientos y actividades | Pagar, reservar o cancelar |
| Agregar o quitar ítems del **borrador** del plan | Cambiar precios, tarifas o disponibilidad |
| Pedir una cotización al dominio | Mencionar precios que no vengan de la cotización |
| Sugerir extras (una por turno) | Leer o modificar datos de otros viajeros o proveedores |
| Enviar la tarjeta del plan a la pantalla | Actuar como otro usuario (el actor viene de la sesión, [ADR-0018](../adr/0018-sin-autenticacion-en-el-mvp.md)) |

---

## 4. Dónde vive cada pieza en el código

```
voice-agent/
├── prompts/              # Prompts versionados (ADR-0022)
├── context/              # Constructor de contexto por turno
├── tools/                # Adaptadores de las herramientas → API (contratos Pydantic)
├── pipeline/             # Configuración STT → LLM → TTS (LiveKit Agents)
└── evals/                # Conversaciones de prueba, incluidos casos adversarios

api/src/kuttiwana/
├── planning/             # Sesión, preferencias, plan, cotización, sugerencias (núcleo)
└── catalog/              # Modelo de lectura, embeddings, sanitización al publicar
```
