# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [versionado semántico](https://semver.org/lang/es/).

## [0.2.0] · Sprint 1 (parte 1): API y agente por texto · 2026-12-04

Primer incremento que funciona de punta a punta: un viajero conversa con Kutti, que arma, cotiza y amplía el plan; el viajero lo confirma.

### Agregado
- **API (FastAPI + PostgreSQL)**, monolito modular con Clean Architecture por módulo y 8 contratos de `import-linter` (ADR-0003, ADR-0021).
- **Proveedores:** registro, verificación con RNT simulado y suspensión (ADR-0011).
- **Catálogo:** temporadas, publicación con sanitización contra inyección de prompts (ADR-0022), disponibilidad, modelo de lectura CQRS alimentado por eventos (ADR-0017) y verificación de precios sobre el modelo de escritura.
- **Planificación (núcleo):** sesión con preferencias, plan en borrador, cotización con tarifa de servicio del 8 % que vence a los 15 minutos, sugerencias de extras (upselling) y confirmación del viajero con el evento `planning.PlanConfirmado.v1`.
- **10 herramientas del agente** con contratos Pydantic; ninguna confirma, paga ni reserva (ADR-0005, ADR-0007).
- **Outbox transaccional** con despachador idempotente (ADR-0009).
- **Kutti, el agente por texto** (`voice-agent/`): Claude con las herramientas, mínimo privilegio (el modelo no controla el plan ni el actor), contexto construido por turno, prompt versionado, límites de costo, degradación ante fallas y verificación de cifras (ADR-0022).
- **Datos ficticios de Cartagena:** generador y cargador vía API.
- **Docker Compose** (PostgreSQL + pgvector y API) y **CI** en GitHub Actions (ruff, import-linter y pytest para el API y el agente).

### Pruebas
- 45 pruebas del API (dominio + integración con PostgreSQL) y 12 del agente con modelo simulado.

## [0.1.0] · Sprint 0: arquitectura · 2026-12-03

### Agregado
- 23 ADRs, arquitectura de negocio, mapa de contextos (DDD), diagramas C4 y arquitectura de IA.
- Generador de datos ficticios de Cartagena.

[0.2.0]: https://github.com/jhforero/KuttiwanaProject/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/jhforero/KuttiwanaProject/releases/tag/v0.1.0
