# ADR-0003: Estilo arquitectónico: monolito modular con contextos delimitados

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

El dominio tiene subdominios claramente distintos: catálogo de oferta, gestión y verificación de proveedores, planificación conversacional, reservas, pagos y reseñas. Tienen reglas, ritmos de cambio y lenguajes diferentes (una "reserva" para Pagos no es lo mismo que para Catálogo).

Por otro lado, el equipo es **una persona**, el tráfico esperado es bajo y el presupuesto de infraestructura es mínimo.

## Opciones consideradas

1. **Microservicios:** un servicio por contexto, comunicación por red.
   - A favor: escalado y despliegue independientes; "se ve moderno".
   - En contra: complejidad operativa (red, observabilidad distribuida, despliegues, consistencia) desproporcionada para una persona. Es el antipatrón clásico de "microservicios prematuros".
2. **Monolito tradicional en capas** (controllers/services/repositories globales).
   - A favor: lo más rápido de arrancar.
   - En contra: los contextos se acoplan con el tiempo y no hay fronteras que demostrar.
3. **Monolito modular:** un solo despliegue, con módulos que respetan fronteras de contexto delimitado (DDD).

## Decisión

**Monolito modular.** Cada contexto delimitado es un módulo con:

- Su propia API pública (interfaz de aplicación). Ningún módulo importa clases internas de otro.
- Su propio esquema de base de datos (ver [ADR-0012](0012-persistencia-postgresql.md)). Nada de *joins* entre módulos.
- Comunicación asíncrona por eventos de dominio (ver [ADR-0009](0009-eventos-de-dominio-y-outbox.md)) o síncrona por la API pública del módulo.
- Arquitectura hexagonal interna: dominio → puertos → adaptadores.

Módulos iniciales:

| Módulo | Responsabilidad |
|---|---|
| `catalog` | Alojamientos y actividades publicados, disponibilidad, búsqueda |
| `providers` | Registro de proveedores, verificación (RNT, permisos, seguros), estado |
| `planning` | Sesión conversacional, borrador del plan, cotización, upselling |
| `booking` | Orden, saga de reserva multiproveedor, cancelaciones |
| `payments` | Cobro, comisión dividida, dispersión, reembolsos |
| `reviews` | Calificaciones de viajeros a proveedores |

El agente de voz (ver [ADR-0006](0006-arquitectura-de-voz-en-cascada.md)) es un **proceso separado**. No es una decisión de "microservicios", sino que tiene un perfil de ejecución distinto: conexiones de audio en tiempo real y de larga duración.

Las fronteras se verifican automáticamente con reglas de dependencias en CI (por ejemplo `dependency-cruiser`).

## Consecuencias

- ✅ Un despliegue, una base de datos y un solo lugar para depurar: viable para una persona.
- ✅ Las fronteras son explícitas y verificables; extraer un módulo a servicio en el futuro es mecánico, no una reescritura.
- ✅ Demuestra madurez: elegir la arquitectura según el contexto y no según la moda.
- ⚠️ Un módulo con fallos graves (por ejemplo, fugas de memoria) afecta a todo el proceso.
- ⚠️ La disciplina de fronteras depende de las reglas automáticas; sin ellas, el monolito modular se degrada a monolito acoplado.

## Criterio para revisar esta decisión

Extraer un módulo como servicio independiente solo si se cumple alguna de estas condiciones: necesita escalar de forma muy distinta al resto, necesita un ciclo de despliegue propio por un equipo distinto, o necesita aislamiento por cumplimiento normativo (por ejemplo, Pagos).
