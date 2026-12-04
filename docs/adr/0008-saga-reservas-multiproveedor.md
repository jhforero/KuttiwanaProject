# ADR-0008: Reservas de varios proveedores con una saga orquestada

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

Un plan típico combina varios proveedores independientes: la casa de un anfitrión, la lancha de otro y el tour de un tercero. El viajero paga **una sola vez** (ver [ADR-0010](0010-pagos-plataforma-recaudadora.md)), pero cada pieza se confirma por separado y cualquiera puede fallar (sin disponibilidad, el proveedor rechaza o no responde a tiempo).

No existe una transacción ACID que abarque a todos los proveedores. Se necesita consistencia eventual con reglas claras de compensación.

## Opciones consideradas

1. **Commit en dos fases (2PC):** no es viable con proveedores externos que no participan en un protocolo transaccional.
2. **Saga coreografiada:** cada módulo reacciona a eventos del otro. Hay bajo acoplamiento, pero el flujo queda disperso y es difícil de seguir y de demostrar.
3. **Saga orquestada:** un orquestador en el módulo `booking` dirige los pasos y sus compensaciones, con estado persistido.

## Decisión

**Saga orquestada en el módulo `booking`**, modelada como una máquina de estados persistida.

```
PENDIENTE
  └─▶ AUTORIZAR_PAGO ──(falla)──▶ FALLIDA
        └─▶ RESERVAR_ITEMS (una reserva por proveedor, en paralelo)
              ├─ todas OK ─────────────▶ CAPTURAR_PAGO ─▶ CONFIRMADA ─▶ dispersión programada
              └─ alguna falla ─▶ DECISIÓN
                    ├─ ítem opcional (actividad) → proponer alternativa al viajero (ventana de 15 min)
                    │       ├─ acepta → reservar alternativa
                    │       └─ rechaza/expira → liberar ítem y ajustar monto
                    └─ ítem esencial (alojamiento) → COMPENSAR: liberar reservas hechas + anular autorización ─▶ CANCELADA
```

Reglas:

- **Autorizar antes, capturar después:** el dinero se retiene, pero solo se cobra cuando todas las piezas esenciales están confirmadas.
- **Ítem esencial vs. opcional:** el alojamiento es esencial; las actividades son opcionales y se pueden reemplazar. Es una regla de negocio explícita, no un detalle técnico.
- **Idempotencia:** cada paso lleva una llave de idempotencia; los reintentos no duplican reservas ni cobros.
- **Tiempos límite:** si un proveedor no responde en el tiempo configurado, se trata como fallo.
- Los pasos se disparan y registran mediante eventos con outbox (ver [ADR-0009](0009-eventos-de-dominio-y-outbox.md)).
- El adaptador simulado de proveedores permite **inyectar fallos** para demostrar cada rama en la demo.

## Consecuencias

- ✅ Comportamiento correcto y explicable ante fallos parciales, el problema más interesante de un marketplace multiproveedor.
- ✅ El flujo completo es visible en un solo lugar y se puede dibujar: excelente material para el portafolio.
- ✅ La regla esencial/opcional abre una oportunidad de upselling ("la lancha de las 9 a. m. se llenó, pero hay una a las 11 a. m.").
- ⚠️ Mayor complejidad que una reserva simple: máquina de estados, tiempos límite e idempotencia.
- ⚠️ La consistencia es eventual: el viajero ve "confirmando..." durante unos segundos o minutos.
