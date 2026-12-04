# ADR-0010: Pagos: la plataforma recauda y dispersa a los proveedores

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

Un plan incluye servicios de varios proveedores. El modelo de negocio cobra una **comisión dividida**: una tarifa de servicio al viajero y una comisión al proveedor. La experiencia buscada es un único pago.

## Opciones consideradas

1. **Cada proveedor cobra directamente:** sin riesgo financiero para la plataforma, pero rompe la experiencia de pago único y hace muy difícil cobrar la comisión.
2. **Modelo mixto:** la plataforma cobra el alojamiento y el resto se paga directo. Es inconsistente y difícil de explicar.
3. **La plataforma recauda todo y dispersa:** el viajero hace un pago; la plataforma retiene su comisión y paga a cada proveedor.

## Decisión

**La plataforma recauda y dispersa**, modelado en el módulo `payments`:

- **Cálculo de la orden (en el dominio):**
  `total_viajero = Σ precio_item + tarifa_servicio_viajero`
  `neto_proveedor_i = precio_item_i − comisión_proveedor_i`
  `ingreso_plataforma = tarifa_servicio_viajero + Σ comisión_proveedor_i`
- Los porcentajes son configuración por categoría (alojamiento, actividad), no constantes en el código.
- **Autorización → captura → dispersión** coordinadas por la saga ([ADR-0008](0008-saga-reservas-multiproveedor.md)).
- La dispersión se programa después del inicio del servicio (por ejemplo, 24 h después del *check-in* o de la actividad), lo cual protege al viajero ante incumplimientos.
- **Reembolsos** según la política de cancelación de cada ítem, elegida por el proveedor (flexible / moderada / estricta).
- Montos en COP como enteros (centavos); nunca de punto flotante.
- Un **libro contable de doble partida** interno registra cada movimiento (cobro, comisión, saldo por pagar al proveedor, dispersión, reembolso).
- La pasarela se accede por un puerto `PaymentGateway`. El MVP usa un adaptador **simulado o en modo sandbox**. La versión real requeriría una pasarela colombiana con soporte de *marketplace* o dispersión a terceros (PSE, tarjetas, Nequi).

## Consecuencias

- ✅ Experiencia de pago único y control total del ingreso de la plataforma.
- ✅ El libro contable y el modelo de comisiones son una muestra clara de diseño de dominio financiero.
- ⚠️ En producción real, la plataforma custodia dinero de terceros: implica obligaciones tributarias, de facturación y posiblemente regulatorias que **deben revisarse con un asesor legal y contable** antes de operar.
- ⚠️ Requiere conciliación con la pasarela; en el MVP solo queda documentada.
