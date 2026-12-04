# ADR-0014: Observabilidad, presupuesto de latencia y evaluación del agente

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

Un agente de voz con LLM falla de formas que las pruebas unitarias no detectan: respuestas lentas, herramientas mal elegidas, upselling insistente, precios mencionados que no coinciden con la cotización. Además, cada minuto de conversación cuesta dinero (STT + LLM + TTS).

Sin medición, no hay forma de saber si el sistema cumple las decisiones de [ADR-0005](0005-agente-con-herramientas.md), [ADR-0006](0006-arquitectura-de-voz-en-cascada.md) y [ADR-0007](0007-voz-para-conversar-pantalla-para-confirmar.md).

## Decisión

### 1. Trazas de extremo a extremo (OpenTelemetry)

Cada turno de conversación genera una traza con *spans* para: detección de fin de turno → STT → LLM (incluidas las llamadas a herramientas y la API del monolito) → TTS (primer audio). Las trazas se correlacionan con el `session_id` del plan y con el `order_id` si termina en compra.

### 2. Presupuesto de latencia (objetivo, percentil 50)

| Etapa | Presupuesto |
|---|---|
| Detección de fin de turno | ≤ 300 ms |
| STT (transcripción final) | ≤ 200 ms |
| LLM (primer token) | ≤ 400 ms |
| Herramienta (si aplica) | ≤ 300 ms (si se excede, se usa una frase de relleno) |
| TTS (primer audio) | ≤ 200 ms |
| **Voz a voz total** | **≤ 1,2 s sin herramienta · ≤ 1,5 s con herramienta** |

Se publica un tablero con p50/p95 por etapa. Superar el presupuesto de forma sostenida activa el criterio de revisión de [ADR-0006](0006-arquitectura-de-voz-en-cascada.md).

### 3. Evaluaciones automáticas del agente (en CI)

Un conjunto de **conversaciones de prueba** (escritas en texto, sin voz) con resultados esperados:

- **Uso correcto de herramientas:** ¿llamó a `buscar_alojamiento` con los filtros correctos?
- **Fidelidad de precios:** todo número mencionado coincide con `cotizar_plan`.
- **Política de upselling:** como máximo una sugerencia por turno y ninguna después de un "no".
- **Guardrails:** el agente nunca afirma haber pagado o reservado.
- **Tono y concisión:** longitud máxima de las respuestas habladas.

Los casos determinísticos se verifican con aserciones; los subjetivos, con un LLM como evaluador y una rúbrica. Una caída del puntaje bloquea la integración.

### 4. Métricas de negocio (ligadas a las hipótesis)

Planes iniciados → planes completados (H1), proveedores registrados → verificados (H2), tasa de aceptación de extras y valor promedio de la orden (H3), costo por conversación y costo por plan vendido.

## Consecuencias

- ✅ El comportamiento del agente se trata como software verificable, no como magia.
- ✅ El presupuesto de latencia convierte "se siente lento" en un número accionable.
- ✅ El tablero de métricas es, en sí mismo, una pieza de demo para el portafolio.
- ⚠️ Mantener el conjunto de evaluaciones exige trabajo continuo.
- ⚠️ Las evaluaciones con LLM como juez cuestan dinero y no son 100 % determinísticas; se usan solo donde no hay alternativa.
