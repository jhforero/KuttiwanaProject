# ADR-0016: Backend y agente de voz en Python (FastAPI + LiveKit Agents)

- **Estado:** Aceptada
- **Fecha:** 2026-12-01
- **Reemplaza a:** [ADR-0013](0013-stack-typescript-y-despliegue.md)
- **Despliegue precisado por:** [ADR-0020](0020-entornos-local-y-aws.md) (AWS como destino, Docker Compose en local)

## Contexto

El [ADR-0013](0013-stack-typescript-y-despliegue.md) eligió TypeScript de punta a punta (Next.js + NestJS + LiveKit Agents para Node.js). Su principal argumento era **un solo lenguaje con contratos compartidos**.

El [ADR-0015](0015-app-viajero-react-native.md) cambia el cliente a React Native. Eso no invalida por sí solo el argumento de TypeScript, pero obliga a revisar la decisión con una pregunta distinta: **¿dónde está el núcleo técnico del producto?** La respuesta es el **agente de voz con IA**: herramientas, evaluaciones, procesamiento de audio y la integración con LLM, STT y TTS.

En ese terreno:

- El ecosistema de IA es más maduro en Python: SDK de proveedores de LLM, frameworks de evaluación, librerías de audio y la mayoría de ejemplos y documentación de agentes de voz.
- LiveKit Agents nació en Python y es su SDK de referencia.
- Las evaluaciones del agente ([ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md)) se iban a escribir en Python de todos modos.

## Opciones consideradas

1. **Mantener TypeScript (NestJS + agente en Node.js):** contratos compartidos y un solo lenguaje, pero con un ecosistema de IA menos maduro en el núcleo del producto.
2. **Híbrido:** API en NestJS y agente en Python. Toma lo mejor de cada lado, pero son dos lenguajes en el backend y la lógica de dominio queda separada de quien más la consume.
3. **Python en todo el backend:** API con FastAPI y agente con LiveKit Agents en Python.

## Decisión

**Python para todo el backend: API (FastAPI) y worker del agente de voz (LiveKit Agents).** TypeScript queda solo en los clientes.

```
apps/
  mobile/          → React Native (Expo)          [TypeScript]
  provider-web/    → React + Vite                  [TypeScript]
  api/             → FastAPI, monolito modular     [Python]
  voice-agent/     → LiveKit Agents (worker)       [Python]
packages/
  api-client/      → Cliente TypeScript generado desde OpenAPI
docs/
  adr/  ·  architecture/
```

### Cómo se mantienen las decisiones de arquitectura

| Decisión | Implementación en Python |
|---|---|
| Monolito modular ([ADR-0003](0003-monolito-modular.md)) | Un paquete por contexto (`catalog`, `providers`, `planning`, `booking`, `payments`, `reviews`), cada uno con `domain/`, `application/`, `adapters/` y una API pública en `__init__.py` |
| Fronteras verificadas en CI | `import-linter` con contratos de independencia entre módulos (reemplaza a `dependency-cruiser`) |
| Contratos y validación | Modelos de Pydantic como fuente de verdad → OpenAPI → cliente TypeScript generado para la app y la web |
| Herramientas del agente ([ADR-0005](0005-agente-con-herramientas.md)) | Definidas con Pydantic; el mismo esquema valida la entrada y describe la herramienta al LLM |
| Eventos y outbox ([ADR-0009](0009-eventos-de-dominio-y-outbox.md)) | Tabla outbox por esquema + despachador asíncrono en el mismo proceso |
| Persistencia ([ADR-0012](0012-persistencia-postgresql.md)) | SQLAlchemy 2.0 (async) + Alembic con migraciones por módulo + `pgvector` |
| Saga ([ADR-0008](0008-saga-reservas-multiproveedor.md)) | Máquina de estados persistida en `booking`, sin dependencias de frameworks externos |
| Observabilidad ([ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md)) | OpenTelemetry para Python; evaluaciones con `pytest` en CI |

### Herramientas del proyecto

- Gestión de dependencias y entornos con `uv`; *linting* y formato con `ruff`; tipado estático con `mypy` o `pyright` en modo estricto en el dominio.
- **Despliegue:** se mantiene lo del ADR-0013. Contenedores Docker en un PaaS de bajo costo y en una sola región, LiveKit Cloud y PostgreSQL administrado. La API y el worker del agente son dos contenedores con escalado independiente.

## Consecuencias

- ✅ El núcleo del producto (el agente) se construye en el ecosistema más fuerte para IA y voz.
- ✅ La lógica de dominio y el agente comparten lenguaje, modelos de Pydantic y pruebas.
- ✅ Los contratos siguen siendo verificables de extremo a extremo gracias al OpenAPI generado.
- ⚠️ Hay dos lenguajes en el sistema (Python en el backend y TypeScript en los clientes). Se acepta porque React Native ya obligaba a usar TypeScript en el cliente.
- ⚠️ Python no impone la modularidad tanto como los módulos de NestJS; la disciplina depende de `import-linter` y de las revisiones de código.
- ⚠️ El rendimiento de Python por proceso es menor, lo cual no es relevante en el MVP porque el cuello de botella es la latencia de los modelos, no la CPU de la API.

## Lección registrada

El ADR-0013 optimizó la **uniformidad del stack**. La decisión correcta era optimizar el **ecosistema del núcleo técnico del producto**. Cuando una pieza concentra el riesgo y el valor (aquí, el agente de voz), el stack se elige a su alrededor.
