# ADR-0009: Comunicación entre módulos: eventos de dominio con outbox transaccional

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

Los módulos del monolito (ver [ADR-0003](0003-monolito-modular.md)) necesitan reaccionar a hechos de otros módulos. Por ejemplo: `PagoAutorizado` → `booking` avanza la saga, `ReservaConfirmada` → `payments` programa la dispersión, y `ProveedorVerificado` → `catalog` publica sus servicios.

Si un módulo guarda su estado y luego publica un evento en dos pasos separados, un fallo entre ambos deja el sistema inconsistente (el estado se guardó, pero nadie se enteró).

## Opciones consideradas

1. **Llamadas directas entre módulos:** es simple, pero acopla y propaga fallos.
2. **Bus de eventos en memoria:** desacopla, pero los eventos se pierden si el proceso cae.
3. **Broker externo (Kafka, RabbitMQ):** robusto, pero es infraestructura adicional desproporcionada para el MVP.
4. **Outbox transaccional sobre PostgreSQL:** el evento se guarda en la misma transacción que el cambio de estado y un despachador lo publica después.

## Decisión

**Eventos de dominio con patrón outbox sobre PostgreSQL.**

- Cada módulo escribe sus eventos en su tabla `outbox` **dentro de la misma transacción** que su cambio de estado.
- Un despachador lee el outbox y entrega los eventos a los suscriptores dentro del proceso; los marca como despachados al confirmar la entrega.
- Los consumidores son **idempotentes** (guardan los IDs de eventos procesados).
- Los eventos son contratos públicos versionados del módulo (`booking.ReservaConfirmada.v1`).
- Las lecturas síncronas entre módulos se permiten solo a través de su API pública y nunca para escribir en otro módulo.

## Consecuencias

- ✅ Garantía de entrega al menos una vez sin infraestructura adicional.
- ✅ El mismo contrato sirve cuando se migre a un broker externo: solo cambia el despachador.
- ✅ El outbox también funciona como bitácora de auditoría de hechos de negocio.
- ⚠️ La entrega es *al menos una vez*: los consumidores deben ser idempotentes.
- ⚠️ El despachador por sondeo (*polling*) añade algo de latencia, aceptable para estos flujos.
