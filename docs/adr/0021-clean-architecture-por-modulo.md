# ADR-0021: Clean Architecture dentro de cada módulo, con intensidad según el subdominio

- **Estado:** Aceptada
- **Fecha:** 2026-12-03
- **Relacionada con:** [ADR-0003](0003-monolito-modular.md), [ADR-0016](0016-backend-y-agente-en-python.md), [mapa de contextos](../architecture/mapa-de-contextos.md)

## Contexto

El [ADR-0003](0003-monolito-modular.md) define el estilo del sistema (monolito modular) y menciona "arquitectura hexagonal interna" en cada módulo, pero no explica cómo se organiza un módulo por dentro ni qué regla de dependencias se cumple. Esa organización interna es lo que hace que:

- las reglas de negocio se puedan probar sin base de datos, sin FastAPI y sin LLM;
- los servicios externos simulados del MVP (pagos, RNT, IA) se cambien por los reales tocando solo un adaptador ([ADR-0002](0002-alcance-mvp-portafolio.md));
- un revisor del repositorio entienda cualquier módulo después de leer uno.

Al mismo tiempo, no todos los módulos tienen la misma complejidad. Aplicar cuatro capas a un módulo que es casi un CRUD agrega ceremonia sin valor.

## Opciones consideradas

1. **Capas técnicas globales** (`controllers/`, `services/`, `repositories/` para todo el sistema): conocido, pero mezcla contextos y rompe la modularidad.
2. **Clean Architecture estricta e igual en todos los módulos:** uniforme, pero costosa donde no hay reglas que proteger.
3. **Clean Architecture dentro de cada módulo, con intensidad según el tipo de subdominio.**

## Decisión

**Clean Architecture (en su variante de puertos y adaptadores) dentro de cada módulo**, con una regla de dependencias verificada automáticamente.

### Estructura de un módulo

```
api/src/kuttiwana/<modulo>/
├── __init__.py          # API pública del módulo: lo único que otros módulos pueden importar
├── domain/              # Entidades, objetos de valor, agregados, eventos de dominio, reglas
├── application/         # Casos de uso (comandos y consultas) y puertos (interfaces)
└── adapters/
    ├── inbound/         # Endpoints FastAPI, consumidores de eventos, herramientas del agente
    └── outbound/        # Repositorios SQLAlchemy, proyectores, clientes externos, simulados
```

| Capa de Clean Architecture | Carpeta | Puede depender de | Ejemplo en Reservas |
|---|---|---|---|
| Entidades | `domain/` | Nada (solo el núcleo compartido: `Dinero`, `RangoFechas`, IDs) | `Orden`, `LineaReserva`, máquina de estados de la saga |
| Casos de uso | `application/` | `domain/` | `IniciarSagaDeOrden`, `CompensarOrden`; puertos `PaymentGateway`, `CatalogoDisponibilidad` |
| Adaptadores de interfaz | `adapters/inbound/` | `application/` | Endpoint `POST /ordenes`, consumidor de `PlanConfirmado` |
| Frameworks y drivers | `adapters/outbound/` | `application/` (implementa sus puertos) | Repositorio SQLAlchemy, cliente de la API de Pagos |

### Regla de dependencias

1. `domain/` no importa nada de `application/` ni de `adapters/`, ni librerías de infraestructura (SQLAlchemy, FastAPI, boto3, SDK de LLM).
2. `application/` define puertos (protocolos de Python) y no conoce sus implementaciones.
3. Los adaptadores se conectan a los puertos en un único punto de composición por módulo (inyección de dependencias en el arranque).
4. Entre módulos, solo se importa el `__init__.py` del otro módulo, y solo si el [mapa de contextos](../architecture/mapa-de-contextos.md) define esa relación.

Las cuatro reglas se verifican en CI con contratos de `import-linter` (capas y módulos independientes). Un PR que las rompa no entra.

### Intensidad según el subdominio

| Módulo | Tipo de subdominio | Aplicación |
|---|---|---|
| Planificación | Núcleo | **Completa.** Dominio rico, casos de uso explícitos, pruebas de dominio exhaustivas |
| Reservas | Soporte complejo | **Completa.** La saga vive en el dominio y se prueba sin infraestructura |
| Pagos | Soporte | **Completa.** Comisiones y libro contable en el dominio |
| Catálogo | Soporte | **Completa en escritura; ligera en lectura.** Las consultas CQRS van directo del adaptador al modelo de lectura, sin entidades de dominio |
| Proveedores | Soporte | **Completa.** Ciclo de vida de la verificación en el dominio |
| Reseñas | Genérico | **Ligera.** Dos capas: casos de uso simples sobre un repositorio; sin modelo de dominio rico |

El **agente de voz** es un adaptador de entrada externo (un proceso aparte) de Planificación: no tiene dominio propio ([mapa de contextos](../architecture/mapa-de-contextos.md)).

## Consecuencias

- ✅ Las reglas de negocio se prueban en milisegundos, sin contenedores ni red.
- ✅ Cambiar un servicio simulado por el real, o un proveedor de IA por otro, es escribir un adaptador.
- ✅ Todos los módulos se leen igual; la intensidad variable queda documentada, no improvisada.
- ⚠️ Más archivos y algo de código de mapeo entre capas (entidades ↔ modelos de persistencia ↔ DTOs).
- ⚠️ Requiere disciplina en las revisiones para no "atajar" importando infraestructura en el dominio; `import-linter` lo hace explícito.
