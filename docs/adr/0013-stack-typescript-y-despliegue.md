# ADR-0013: Stack TypeScript de punta a punta y despliegue en contenedores

- **Estado:** Reemplazada por [ADR-0016](0016-backend-y-agente-en-python.md)
- **Fecha:** 2026-12-01

## Contexto

Una sola persona desarrolla el frontend (PWA), el backend (monolito modular) y el worker del agente de voz. Cambiar de lenguaje entre capas tiene un costo cognitivo y de duplicación (tipos, validaciones, contratos).

## Opciones consideradas

1. **Python** (FastAPI + LiveKit Agents en Python) + frontend TypeScript: buen ecosistema de IA, pero dos lenguajes.
2. **TypeScript en todas las capas:** Next.js + NestJS + LiveKit Agents para Node.js.
3. **Java/Kotlin** (Spring Modulith): excelente para monolitos modulares, pero más pesado para iterar solo y sin SDK de agentes de voz de primer nivel.

## Decisión

**TypeScript de punta a punta**, en un monorepo:

```
apps/
  web/            → Next.js (PWA: viajero + panel de proveedores)
  api/            → NestJS (monolito modular, ADR-0003)
  voice-agent/    → Worker de LiveKit Agents (Node.js)
packages/
  contracts/      → Esquemas compartidos (Zod): eventos, DTOs, herramientas del agente
  domain-kit/     → Utilidades de dominio (Money, IDs, Result)
docs/
  adr/            → Este registro
  architecture/   → Diagramas C4, capacidades, cadena de valor
```

- **Contratos compartidos con Zod:** la definición de cada herramienta del agente ([ADR-0005](0005-agente-con-herramientas.md)) se declara una sola vez y sirve para validar en la API, describir la herramienta al LLM y tipar el cliente.
- **Despliegue:** contenedores Docker en un PaaS de bajo costo, en una sola región. LiveKit en su modalidad en la nube (capa gratuita o de bajo costo) para no operar servidores de medios. PostgreSQL administrado.
- **CI:** pruebas, reglas de fronteras entre módulos, evaluaciones del agente ([ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md)) y construcción de imágenes.
- Infraestructura como código ligera (archivo de configuración del PaaS + `docker-compose` para desarrollo local).

## Consecuencias

- ✅ Un lenguaje, tipos compartidos y menos fricción para una persona.
- ✅ Los contratos de las herramientas del agente son verificables de extremo a extremo.
- ✅ El repositorio cuenta la arquitectura con su propia estructura de carpetas.
- ⚠️ El ecosistema de IA en Node.js es algo menos maduro que el de Python para algunas tareas (evaluación, ML clásico). Las evaluaciones pueden escribirse en Python si hace falta, sin afectar el runtime.
- ⚠️ Depender de servicios administrados (LiveKit Cloud, PaaS) genera acoplamiento con el proveedor; se mitiga con contenedores estándar.
