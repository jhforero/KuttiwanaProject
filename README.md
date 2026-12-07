# Kuttiwana

Marketplace turístico con un **agente de voz con IA** que arma planes de viaje completos dentro de Colombia: alojamiento de anfitriones locales más actividades de proveedores independientes, con un solo pago y sugerencias adicionales (upselling) durante la conversación.

> "Quiero ir a Cartagena". "¡Listo! ¿Para cuándo? ¿Con quién vas?..."

Este repositorio es ante todo una **pieza de portafolio de arquitectura de software**: las decisiones están documentadas y justificadas, y el código demuestra que funcionan.

## Estado

- **v0.1.0 · Sprint 0 (arquitectura):** cerrado.
- **v0.2.0 y v0.3.0 · Sprint 1 (walking skeleton):** API con Proveedores, Catálogo (CQRS) y Planificación: el agente ya puede buscar, armar el plan, cotizarlo y sugerir extras, y el viajero confirmarlo. **Kutti conversa por texto y por voz** (Claude + LiveKit).

## Cómo correrlo en tu Mac

Necesitas [Docker Desktop](https://www.docker.com/products/docker-desktop/) y `git`.

```bash
git clone https://github.com/jhforero/KuttiwanaProject.git
cd KuttiwanaProject
docker compose up --build -d          # base de datos + API
python3 tools/seed/cargar_catalogo.py # carga los datos ficticios de Cartagena
```

- Documentación interactiva de la API: http://localhost:8000/docs
- Para detener todo: `docker compose down` (agrega `-v` para borrar también los datos)

Para conversar con el agente necesitas una llave de Anthropic en un archivo `.env` en la raíz (`ANTHROPIC_API_KEY=sk-ant-...`) y luego `cd voice-agent && uv sync && uv run kuttiwana-chat`. Detalles en [voice-agent/README.md](voice-agent/README.md).

Para usar Kutti **desde tu celular** (Expo Go + QR), sigue [mobile/README.md](mobile/README.md).

Para correr las pruebas, instala [uv](https://docs.astral.sh/uv/) (`brew install uv`) y luego `cd api && uv sync && uv run pytest`. Más detalles en [api/README.md](api/README.md).

## Documentación

| Documento | Contenido |
|---|---|
| [Decisiones de arquitectura (ADRs)](docs/adr/README.md) | 23 decisiones con contexto, alternativas y consecuencias; índice, hipótesis y pendientes |
| [Arquitectura de negocio](docs/architecture/arquitectura-de-negocio.md) | Actores, mapa de capacidades, cadena de valor, modelo de negocio |
| [Mapa de contextos (DDD)](docs/architecture/mapa-de-contextos.md) | Subdominios, contextos delimitados, relaciones, lenguaje ubicuo, eventos |
| [Diagramas C4](docs/architecture/c4.md) | Contexto, contenedores, despliegue local y en AWS |
| [Arquitectura de IA](docs/architecture/arquitectura-ia.md) | Agente con herramientas, voz, defensa contra inyección de prompts, contexto, evaluación y costos |

## Stack

React Native (Expo) · React · Python (FastAPI) · LiveKit Agents · PostgreSQL + pgvector · Docker Compose · AWS (destino) · Terraform

## Estructura

```
api/                 API en Python (FastAPI): Proveedores, Catálogo, Planificación, herramientas del agente
voice-agent/         Agente conversacional (Claude + herramientas) por texto y por voz (LiveKit) y su servidor HTTP
mobile/              App del viajero (React Native · Expo): Kutti por texto y voz, tarjeta del plan y Confirmar
docs/adr/            Decisiones de arquitectura
docs/architecture/   Arquitectura de negocio, mapa de contextos, C4
tools/seed/          Generador y cargador de datos ficticios
infra/               Configuración de infraestructura local
seed/cartagena/      Catálogo ficticio de Cartagena (generado)
```

## Ramas

GitFlow ([ADR-0023](docs/adr/0023-estrategia-de-ramas-gitflow.md)): `main` (versiones liberadas) · `develop` (integración) · `feature/*` · `release/*` · `hotfix/*`. Todo entra por pull request.

## Datos de prueba

```bash
python tools/seed/generar_catalogo.py
```

Todos los datos son ficticios. Ver [tools/seed/README.md](tools/seed/README.md).
