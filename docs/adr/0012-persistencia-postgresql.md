# ADR-0012: Persistencia: un PostgreSQL con un esquema por módulo

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

Cada módulo necesita persistir su propio modelo. Hay necesidades variadas: datos transaccionales (órdenes, pagos, libro contable), búsqueda en el catálogo (filtros + preferencias en lenguaje natural) y el outbox ([ADR-0009](0009-eventos-de-dominio-y-outbox.md)).

Operar varias bases de datos es costoso para una persona.

## Opciones consideradas

1. **Base de datos por módulo en motores distintos** (políglota): flexible, pero con alta carga operativa.
2. **Una base de datos compartida sin fronteras:** simple, pero destruye la modularidad (*joins* entre módulos).
3. **Un PostgreSQL con un esquema por módulo**, más extensiones donde haga falta.

## Decisión

**Una instancia de PostgreSQL con un esquema por módulo** (`catalog`, `providers`, `planning`, `booking`, `payments`, `reviews`).

- Cada módulo accede solo a su esquema, con un usuario de base de datos propio cuando sea posible.
- **Prohibido** hacer *joins* o claves foráneas entre esquemas. Las referencias entre módulos son IDs y la consistencia se maneja por eventos.
- Migraciones versionadas por módulo.
- **Búsqueda del catálogo:** filtros SQL (destino, fechas, capacidad, precio) más `pgvector` para que coincidan preferencias expresadas en lenguaje natural ("algo tranquilo, cerca del mar, que acepten mascotas") con las descripciones de la oferta.
- El estado de la sesión del agente (borrador del plan, preferencias) se guarda en `planning`.

## Consecuencias

- ✅ Una sola base de datos para operar, respaldar y monitorear.
- ✅ Las fronteras de datos son claras: extraer un módulo después significa mover su esquema.
- ✅ Una búsqueda híbrida (estructurada + semántica) sin introducir otro motor.
- ⚠️ Todos los módulos comparten recursos de la misma instancia (vecino ruidoso).
- ⚠️ La disciplina de "no *joins* entre esquemas" debe vigilarse con revisiones y reglas automáticas.
