# Kuttiwana: registro de decisiones de arquitectura (ADRs)

Kuttiwana es un marketplace turístico con un **agente de voz con IA** que arma planes de viaje completos dentro de Colombia. Funciona como un asesor de viajes: el viajero le habla y el agente arma el plan.

> "Quiero ir a Cartagena". "¡Listo! ¿Para cuándo? ¿Con quién vas?..."

El agente combina **alojamiento** publicado por anfitriones locales con **actividades** publicadas por proveedores independientes (lanchas, tours, guías). Cobra todo en un solo pago, reparte el dinero entre los proveedores y sugiere ventas adicionales (upselling) durante la conversación.

Este repositorio es, ante todo, una **pieza de portafolio de arquitectura de software**. El código demuestra que las decisiones documentadas aquí funcionan. El negocio es una hipótesis que se puede abandonar sin perder el valor del portafolio.

## Contexto de negocio (resumen)

| Bloque | Definición |
|---|---|
| Segmentos | Viajero colombiano local · Anfitriones con alojamiento · Proveedores de actividades |
| Propuesta de valor | Viajero: "dime a dónde quieres ir y te armo todo" · Proveedor: más clientes y ventas cruzadas sin hacer marketing |
| Canal | App móvil (React Native) con agente de voz y texto · Web para proveedores |
| Ingresos | Comisión dividida (tarifa de servicio al viajero + comisión al proveedor) sobre estadías y actividades, más el upselling del agente |
| Operación clave | Cobro único con dispersión a proveedores · Cancelación definida por cada proveedor · Verificación de proveedores (RNT, permisos, seguros) + reseñas |
| Fase 2 | Transporte, comida, anuncios destacados, apps nativas |

### Hipótesis de validación (simuladas)

Para este MVP de portafolio, la validación con usuarios reales se **simula**. Los supuestos se declaran explícitamente para que cualquier decisión que dependa de ellos se pueda rastrear.

| ID | Hipótesis | Supuesto simulado | Criterio de corte (si se validara en real) |
|---|---|---|---|
| H1 | Los viajeros prefieren armar un viaje conversando por voz antes que buscando en varias apps | 7 de 10 usuarios de prueba completan un plan por voz y lo califican como útil | Menos de 6 de 10 → priorizar texto y revisar la propuesta de valor |
| H2 | Los proveedores locales publicarían en una plataforma nueva si les trae ventas cruzadas | 6 de 10 proveedores entrevistados publicarían con una comisión ≤ 12% | Menos de 3 de 10 → pivotar a B2B (licenciar el agente a agencias) |
| H3 | El upselling del agente sube el valor promedio de la orden | El 30% de los planes acepta al menos una actividad extra | Menos del 10% → rediseñar la estrategia de sugerencias |

## Índice de decisiones

| # | Decisión | Estado |
|---|---|---|
| [0001](0001-registrar-decisiones-con-adrs.md) | Registrar las decisiones de arquitectura con ADRs | Aceptada |
| [0002](0002-alcance-mvp-portafolio.md) | Alcance del MVP: portafolio primero, integraciones externas simuladas | Aceptada |
| [0003](0003-monolito-modular.md) | Estilo arquitectónico: monolito modular con contextos delimitados | Aceptada |
| [0004](0004-cliente-pwa.md) | Cliente: Progressive Web App en lugar de apps nativas | Reemplazada por 0015 |
| [0005](0005-agente-con-herramientas.md) | Agente de IA con herramientas: el LLM nunca inventa inventario ni precios | Aceptada |
| [0006](0006-arquitectura-de-voz-en-cascada.md) | Arquitectura de voz: pipeline en cascada orquestado con LiveKit Agents | Aceptada |
| [0007](0007-voz-para-conversar-pantalla-para-confirmar.md) | Interfaz multimodal: voz para conversar, pantalla para confirmar | Aceptada |
| [0008](0008-saga-reservas-multiproveedor.md) | Reservas de varios proveedores con una saga orquestada | Aceptada |
| [0009](0009-eventos-de-dominio-y-outbox.md) | Comunicación entre módulos: eventos de dominio con outbox transaccional | Aceptada |
| [0010](0010-pagos-plataforma-recaudadora.md) | Pagos: la plataforma recauda y dispersa a los proveedores | Aceptada |
| [0011](0011-verificacion-de-proveedores.md) | Verificación de proveedores como proceso explícito con integración RNT simulada | Aceptada |
| [0012](0012-persistencia-postgresql.md) | Persistencia: un PostgreSQL con un esquema por módulo | Aceptada |
| [0013](0013-stack-typescript-y-despliegue.md) | Stack TypeScript de punta a punta y despliegue en contenedores | Reemplazada por 0016 |
| [0014](0014-observabilidad-y-evaluacion-del-agente.md) | Observabilidad, presupuesto de latencia y evaluación del agente | Aceptada |
| [0015](0015-app-viajero-react-native.md) | App del viajero en React Native (Expo) y panel web separado para proveedores | Aceptada |
| [0016](0016-backend-y-agente-en-python.md) | Backend y agente de voz en Python (FastAPI + LiveKit Agents) | Aceptada |
| [0017](0017-cqrs-catalogo-y-planificacion.md) | CQRS en catálogo y planificación con modelos de lectura en PostgreSQL | Aceptada |
| [0018](0018-sin-autenticacion-en-el-mvp.md) | Sin autenticación en el MVP, con la identidad aislada detrás de un puerto | Aceptada |
| [0019](0019-datos-personales-y-voz.md) | Datos personales y voz: solo transcripciones, sin datos reales en el MVP | Aceptada |
| [0020](0020-entornos-local-y-aws.md) | Entornos: Docker Compose en local, AWS como destino y emulación local de AWS | Aceptada |
| [0021](0021-clean-architecture-por-modulo.md) | Clean Architecture dentro de cada módulo, con intensidad según el subdominio | Aceptada |
| [0022](0022-arquitectura-de-ia.md) | Arquitectura de IA: contenido no confiable, prompts como código, contexto, resiliencia y costos | Aceptada |
| [0023](0023-estrategia-de-ramas-gitflow.md) | Estrategia de ramas: GitFlow | Aceptada |

## Documentación de arquitectura

| Documento | Contenido |
|---|---|
| [Arquitectura de negocio](../architecture/arquitectura-de-negocio.md) | Actores, mapa de capacidades, cadena de valor, modelo de negocio |
| [Mapa de contextos](../architecture/mapa-de-contextos.md) | Subdominios, contextos delimitados, relaciones, lenguaje ubicuo, glosario, eventos |
| [Diagramas C4](../architecture/c4.md) | Contexto, contenedores, despliegue local y en AWS |
| [Arquitectura de IA](../architecture/arquitectura-ia.md) | Vista única de todas las decisiones de IA: agente, voz, seguridad, contexto, evaluación, costos |

## Pendientes (diferidos conscientemente)

| Tema | Cuándo | Nota |
|---|---|---|
| Contratos de las herramientas del agente | Sprint 1, junto al código | Solo las 2 o 3 herramientas del primer flujo; el resto crece con el código |
| Cargador de datos semilla (vía comandos de la API) | Sprint 1 | Generador listo: Cartagena, en `tools/seed/` |
| Diseño conversacional del agente | Sprint 1–2 | Personalidad, conversación de ejemplo, manejo de errores |
| Identidad y acceso | Antes de cualquier uso por terceros | Ver [ADR-0018](0018-sin-autenticacion-en-el-mvp.md) |
| Consentimiento y retención de datos | Antes de usuarios reales | Ver [ADR-0019](0019-datos-personales-y-voz.md) |
| Escenarios de atributos de calidad (disponibilidad, costo) | Antes de publicar | La latencia ya está en [ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md) |
| Estimación de costos y registro de riesgos | Antes de desplegar en AWS | |

## Mapa de módulos (vista rápida)

```
┌──── App viajero (React Native/Expo) ────┐   ┌── Web proveedores (React) ──┐
│ Voz (WebRTC) · Chat · Plan · Checkout   │   │ Servicios · Docs · Reservas │
└──────┬───────────────────────┬──────────┘   └──────────────┬──────────────┘
       │ audio (LiveKit)       │ HTTPS (cliente generado desde OpenAPI)
┌──────▼───────────┐   ┌───────▼──────────────────────────────▼──────────────┐
│ Voice Agent       │   │  Monolito modular · FastAPI (Python)                │
│ LiveKit Agents    │──▶│  ┌────────────┐ ┌───────────────────────────────┐   │
│ STT → LLM → TTS   │   │  │ catalog    │ │ providers (verificación RNT)  │   │
│ (Python)          │   │  ├────────────┤ ├───────────────────────────────┤   │
└───────────────────┘   │  │ planning   │ │ booking (saga)                │   │
                        │  ├────────────┤ ├───────────────────────────────┤   │
                        │  │ payments   │ │ reviews                       │   │
                        │  └────────────┘ └───────────────────────────────┘   │
                        │        eventos de dominio + outbox transaccional    │
                        └──────────────────────────┬──────────────────────────┘
                                                   │
                                    ┌──────────────▼──────────────┐
                                    │ PostgreSQL + pgvector        │
                                    │ (un esquema por módulo)      │
                                    └─────────────────────────────┘
```

El agente de voz llama a la API del monolito solo a través de las herramientas definidas en el ADR-0005.

## Plantilla

Para nuevas decisiones se usa [MADR](https://adr.github.io/madr/) simplificado: Contexto → Opciones → Decisión → Consecuencias.
