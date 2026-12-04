# API de Kuttiwana

Monolito modular en Python (FastAPI + PostgreSQL), con Clean Architecture dentro de cada módulo ([ADR-0003](../docs/adr/0003-monolito-modular.md), [ADR-0016](../docs/adr/0016-backend-y-agente-en-python.md), [ADR-0021](../docs/adr/0021-clean-architecture-por-modulo.md)).

## Qué hay en esta versión (walking skeleton, partes 1 y 2)

| Módulo | Qué hace | Endpoints |
|---|---|---|
| **Proveedores** | Registro, verificación con RNT simulado y suspensión | `POST /proveedores`, `GET /proveedores/{id}`, `POST /proveedores/{id}/verificacion`, `POST /proveedores/{id}/suspension` |
| **Catálogo** | Temporadas, publicación de servicios (con sanitización contra inyección de prompts) y disponibilidad. CQRS: los proyectores llenan el modelo de lectura | `PUT /catalogo/temporadas`, `POST /catalogo/servicios`, `GET /catalogo/servicios/{id}`, `PUT /catalogo/servicios/{id}/disponibilidad` |
| **Planificación** (núcleo) | Sesión y preferencias, plan en borrador, cotización con tarifa de servicio, sugerencias de extras y confirmación por el viajero | `POST /sesiones`, `GET /planes/{id}`, `POST /planes/{id}/confirmacion` y las herramientas del agente |

### Herramientas del agente

Todas se describen al LLM con `GET /herramientas` (esquema JSON generado de los contratos Pydantic).

| Herramienta | Qué hace | Efecto |
|---|---|---|
| `buscar_alojamiento` | Casas con todas las noches libres, precio de referencia y coincidencias con los gustos | Solo lectura |
| `buscar_actividades` | Actividades con cupo en una fecha | Solo lectura |
| `actualizar_preferencias` | Guarda destino, fechas, personas, presupuesto e intereses (la memoria del agente) | Sesión |
| `ver_plan` | Plan actual, preferencias y cotización | Solo lectura |
| `agregar_alojamiento` / `agregar_actividad` | Agregan al borrador verificando disponibilidad real; idempotentes | Borrador |
| `quitar_del_plan` | Quita un ítem | Borrador |
| `cotizar_plan` | Total real verificado contra el modelo de escritura + 8 % de tarifa de servicio; vence en 15 min. Si algo se ocupó, devuelve qué y por qué | Borrador |
| `sugerir_extras` / `descartar_sugerencia` | Upselling: primero lo que recomienda el anfitrión, luego lo que coincide con los intereses; lo descartado no se vuelve a ofrecer | Borrador |

**No existe** herramienta para confirmar, pagar ni reservar: confirmar es `POST /planes/{id}/confirmacion`, un toque del viajero en pantalla ([ADR-0007](../docs/adr/0007-voz-para-conversar-pantalla-para-confirmar.md)). Al confirmar se publica `planning.PlanConfirmado.v1`, el contrato con Reservas.

La documentación interactiva de todos los endpoints queda en **http://localhost:8000/docs**.

## Estructura de un módulo

```
src/kuttiwana/<modulo>/
├── __init__.py      API pública (lo único que otros módulos pueden importar)
├── domain/          Entidades, reglas y eventos. Sin FastAPI, SQLAlchemy ni Pydantic
├── application/     Casos de uso y puertos
└── adapters/
    ├── inbound/     HTTP y suscripciones a eventos
    └── outbound/    PostgreSQL, proyectores, servicios simulados
```

Las fronteras se verifican con `import-linter` (configurado en `pyproject.toml`).

## Flujo de un evento (outbox, ADR-0009)

```
POST /proveedores/{id}/verificacion
  └─ transacción: proveedor VERIFICADO + evento en providers.outbox
       └─ despachador ─▶ catalog.habilitar_proveedor      (escritura del Catálogo)
                     └─▶ catalog.proyector.visibilidad   (modelo de lectura)
```

El despachador corre justo después de cada escritura y, como respaldo, cada segundo en segundo plano. Cada consumidor registra los eventos que ya procesó, así que repetir un despacho no duplica nada.

## Identidad en el MVP (ADR-0018)

No hay autenticación. El actor sale de `KUTTIWANA_DEMO_ACTOR` (por defecto `admin:admin-demo`) o del encabezado `X-Demo-Actor`, con formato `rol:id`:

```bash
curl -H "X-Demo-Actor: proveedor:prov-anf-01" ...
```

## Comandos útiles

```bash
uv sync                    # instala dependencias
uv run pytest              # pruebas (necesita PostgreSQL: docker compose up -d db)
uv run lint-imports        # verifica las fronteras de arquitectura
uv run ruff check .        # estilo
uv run alembic upgrade head
uv run uvicorn kuttiwana.main:app --reload
```
