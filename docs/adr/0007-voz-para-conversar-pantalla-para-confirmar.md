# ADR-0007: Interfaz multimodal: voz para conversar, pantalla para confirmar

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

La voz es excelente para expresar intención ("quiero ir a Cartagena con mi pareja en enero") y pésima para revisar detalles: nadie retiene de oído tres opciones de alojamiento con precios, fechas y políticas de cancelación.

Además, pagar exige un consentimiento explícito y verificable. Un "sí" mal transcrito no puede convertirse en un cobro.

## Opciones consideradas

1. **Solo voz:** experiencia "pura", pero mala para comparar y riesgosa para confirmar pagos.
2. **Solo texto:** seguro y claro, pero pierde el gancho del producto.
3. **Multimodal:** la voz conduce la conversación y la pantalla muestra el estado del plan y recibe las confirmaciones.

## Decisión

**Multimodal, con estas reglas:**

1. **La voz resume y la pantalla detalla.** Cuando el agente encuentra opciones, dice algo breve ("Encontré tres casas cerca de la playa, te las muestro") y la herramienta empuja tarjetas a la interfaz.
2. **El plan es un componente vivo en pantalla**, sincronizado con el borrador del módulo `planning` por eventos en tiempo real.
3. **Las acciones con efectos económicos solo se ejecutan con un toque en pantalla:** confirmar plan, aceptar política de cancelación, pagar. El agente puede invitar a hacerlo, pero nunca ejecutarlo (refuerza [ADR-0005](0005-agente-con-herramientas.md)).
4. **Cambio libre de modalidad:** el usuario puede alternar entre hablar y escribir en la misma sesión sin perder contexto, porque el estado vive en el servidor.
5. **Las políticas de cancelación de cada proveedor se muestran por ítem** antes de pagar (cada proveedor define la suya).

## Consecuencias

- ✅ Combina el gancho de la voz con la claridad y la seguridad de la pantalla.
- ✅ El consentimiento de pago queda registrado como un evento explícito del usuario, auditable.
- ✅ Respuestas habladas más cortas → menos latencia y menos costo de TTS.
- ⚠️ Hay que sincronizar en tiempo real el agente, el servidor y la interfaz (canal de datos de LiveKit o eventos enviados por el servidor).
- ⚠️ Es más difícil de diseñar en UX que una sola modalidad.
