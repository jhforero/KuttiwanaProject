# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [versionado semántico](https://semver.org/lang/es/).

## [Sin publicar]

### Agregado
- **Fechas más próximas:** herramienta del agente `fechas_disponibles` (alojamiento con noches seguidas o actividad con cupo, desde hoy en Colombia, nunca en el pasado). Kutti la usa cuando el viajero no tiene fechas (prompt `sistema_v2`).
- La vitrina muestra la **próxima fecha disponible** de cada hotel y plan (`proxima_fecha` en `GET /catalogo/vitrina`).
- Ocho destinos de Colombia "Próximamente" en el inicio: Santa Marta, Medellín, Eje Cafetero, Guatapé, Bogotá, Villa de Leyva, La Guajira y San Andrés.

### Cambiado
- Marca en azul; volver con flecha arriba a la izquierda; "Me interesa" como corazón con leyenda.

### Agregado
- **Vitrina del destino:** galería de fotos, hoteles y planes con su detalle; marcar favoritos y hablar con Kutti, que arranca la llamada sola y empieza por esos favoritos.
- **Fotos en el catálogo:** direcciones https con crédito en la ficha de cada servicio, `PUT /catalogo/servicios/{id}/fotos` para el proveedor y `GET /catalogo/vitrina` para la app. El script de carga pone fotos reales a los 30 servicios de Cartagena, también si ya estaban cargados.
- Durante la conversación se ven las fotos de los favoritos y de lo que Kutti agrega al plan.
- Encabezado con la marca en franja turquesa y acento amarillo.
- Inicio de la app con tarjetas de destinos con foto: Cartagena abre a Kutti con el destino ya elegido; los demás son "Próximamente" y registran interés.
- Kutti saluda con el destino elegido, por chat y por voz.

### Corregido
- Las frases dichas por voz ya no se repiten ni se cortan en el chat ("sí, sí, sí").
- La tarjeta del plan se relee al terminar cada turno de voz, aunque se pierda el aviso del canal de datos, y avisa si no se puede leer.
- La voz se habilita solo si la app trae el módulo nativo de WebRTC (en Expo Go muestra un aviso en lugar de fallar).

## [0.3.0] · Sprint 1 (parte 2): Kutti con voz · 2026-12-04

Kutti ya habla: el mismo agente, con las mismas herramientas y reglas de seguridad, ahora conversa por voz en español.

### Agregado
- **Agente de voz** (`kuttiwana-voz`) con LiveKit Agents: detección de voz (Silero), detección de fin de turno multilingüe, voz a texto y texto a voz en español vía LiveKit Inference, y Claude como modelo (ADR-0006).
- Herramientas de voz construidas desde el API con el mismo cliente de mínimo privilegio que el chat de texto (ADR-0022).
- Estado del plan inyectado antes de cada respuesta (la memoria vive en el dominio).
- Anexo de prompt para voz (`voz_v1`): frases cortas, sin símbolos y cifras dichas en palabras.
- Voz por defecto **Daniela** (español latinoamericano), elegida en pruebas reales.

### Cambiado
- Python 3.13 fijado para el API y el agente (`.python-version`): `onnxruntime` aún no tiene versión para Python 3.15.
- SDK de Anthropic fijado en `<2` por compatibilidad con el plugin de LiveKit.

### Pruebas
- 15 pruebas del agente (texto y voz) con modelo simulado, sin audio ni red.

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

[0.3.0]: https://github.com/jhforero/KuttiwanaProject/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/jhforero/KuttiwanaProject/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/jhforero/KuttiwanaProject/releases/tag/v0.1.0
