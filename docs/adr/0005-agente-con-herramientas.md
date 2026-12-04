# ADR-0005: Agente de IA con herramientas: el LLM nunca inventa inventario ni precios

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

El corazón del producto es un agente que conversa con el viajero, recoge sus preferencias (destino, fechas, acompañantes, presupuesto, estilo), arma un plan y sugiere extras (upselling).

Un LLM por sí solo **alucina**: puede inventar hoteles, precios o disponibilidad. En un sistema que cobra dinero, eso es inaceptable. Además, el plan tiene que poder convertirse en una orden real, así que necesita una estructura verificable.

## Opciones consideradas

1. **Prompt con el catálogo completo en contexto:** simple, pero no escala, es caro y sigue permitiendo que el modelo "ajuste" precios.
2. **RAG puro** (búsqueda semántica + generación libre): mejora la relevancia, pero la salida sigue siendo texto libre, no verificable.
3. **Agente con herramientas (tool use) + salida estructurada:** el LLM decide *qué* consultar y *cómo* conversar; los datos y los cálculos siempre vienen del dominio.

## Decisión

**Agente con herramientas.** El LLM solo orquesta la conversación. Toda la información de negocio viene de herramientas respaldadas por la API pública de los módulos:

| Herramienta | Módulo | Efecto |
|---|---|---|
| `buscar_alojamiento(destino, fechas, huéspedes, presupuesto, preferencias)` | catalog | Solo lectura |
| `buscar_actividades(destino, fechas, intereses, tamaño_grupo)` | catalog | Solo lectura |
| `agregar_al_plan(item_id, fecha, cantidad)` | planning | Modifica el borrador |
| `quitar_del_plan(item_id)` | planning | Modifica el borrador |
| `cotizar_plan(plan_id)` | planning | Calcula el total con comisiones (en el dominio, no en el LLM) |
| `sugerir_extras(plan_id)` | planning | Devuelve candidatos a upselling según reglas + contexto |
| `presentar_plan_para_confirmar(plan_id)` | planning | Envía la tarjeta del plan a la pantalla (ver [ADR-0007](0007-voz-para-conversar-pantalla-para-confirmar.md)) |

**Reglas de diseño (guardrails):**

1. **El agente no tiene herramientas de pago ni de reserva.** Confirmar y pagar es una acción del usuario en la interfaz, nunca del LLM.
2. Los precios que el agente menciona deben provenir de la última respuesta de `cotizar_plan`. Una verificación posterior compara los números del texto generado con la cotización.
3. El estado de la conversación (preferencias, borrador del plan) vive en el módulo `planning`, no en la memoria del LLM. Esto permite retomar la sesión, cambiar de voz a texto y auditar.
4. El prompt de sistema define el rol, el tono (cercano, colombiano neutro, sin exagerar) y una política de upselling: máximo una sugerencia por turno y nunca después de un "no".
5. El proveedor del LLM se accede detrás de un puerto `LanguageModel`; el MVP usa Claude con tool use, pero el dominio no depende del proveedor.

## Consecuencias

- ✅ Cero inventario o precios inventados por diseño, no por esperanza.
- ✅ El plan es un objeto de dominio estructurado, listo para convertirse en orden.
- ✅ El upselling es una regla de negocio que se puede medir y ajustar (H3), no un comportamiento emergente del modelo.
- ✅ Patrón directamente transferible a agentes empresariales: es uno de los puntos más fuertes del portafolio.
- ⚠️ Más latencia por turno cuando hay llamadas a herramientas. Esto es crítico en voz y se mitiga en [ADR-0006](0006-arquitectura-de-voz-en-cascada.md) y [ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md).
- ⚠️ La calidad depende de buenas descripciones de las herramientas y de evaluaciones; requiere un set de conversaciones de prueba.

## Nota de implementación (2026-12-04)

Al implementar el plan, `agregar_al_plan` se dividió en `agregar_alojamiento` y `agregar_actividad` (parámetros más claros para el LLM) y se agregaron `actualizar_preferencias`, `ver_plan` y `descartar_sugerencia`. Las reglas de esta decisión no cambian. La lista vigente está en [api/README.md](../../api/README.md#herramientas-del-agente) y en `GET /herramientas`.
