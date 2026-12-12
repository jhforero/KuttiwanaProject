# ADR-0017: CQRS en catálogo y planificación con modelos de lectura en PostgreSQL

- **Estado:** Aceptada
- **Fecha:** 2026-12-03
- **Relacionada con:** [ADR-0005](0005-agente-con-herramientas.md), [ADR-0009](0009-eventos-de-dominio-y-outbox.md), [ADR-0012](0012-persistencia-postgresql.md), [ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md)

## Contexto

En el catálogo y en la planificación, las lecturas y las escrituras son muy distintas:

- **Escrituras** (pocas, con reglas de negocio): un proveedor publica un servicio, cambia un precio o bloquea fechas. Hay que validar que esté verificado, que la temporada sea coherente y que los precios sean válidos.
- **Lecturas** (muchas, sensibles a la latencia): las herramientas del agente (`buscar_alojamiento`, `buscar_actividades`, `sugerir_extras`) consultan el catálogo en cada turno de la conversación de voz. El presupuesto del [ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md) es de unos 300 ms por herramienta.

Si se usa un mismo modelo normalizado para ambas cosas, las consultas del agente terminan con varios *joins* (servicio + proveedor + fotos + políticas + disponibilidad + reseñas agregadas), y la respuesta que recibe el LLM queda dispersa.

### Antecedente: el proyecto original

La versión anterior de Kuttiwana (C#) ya aplicaba CQRS con **persistencia políglota**: los planes se leían desde **MongoDB** por velocidad de carga y la facturación se guardaba en **PostgreSQL**. La intuición era correcta: separar el modelo de lectura del de escritura. Este ADR conserva esa idea y revisa la tecnología del lado de lectura.

## Opciones consideradas

1. **Sin CQRS:** un solo modelo normalizado para leer y escribir. Es simple, pero las consultas del agente son costosas y el modelo de dominio se contamina con necesidades de presentación.
2. **CQRS con MongoDB como modelo de lectura** (como en el proyecto original).
   - A favor: documentos desnormalizados nativos, ya conocido por el equipo.
   - En contra: una segunda base de datos que operar, respaldar y sincronizar; la búsqueda semántica tendría que vivir en otro lugar o combinarse aparte con los filtros.
3. **CQRS con modelos de lectura en PostgreSQL** (`JSONB` + `pgvector`), alimentados por los eventos del outbox.

## Decisión

**CQRS en los módulos `catalog` y `planning`, con modelos de lectura en PostgreSQL.**

```
 Proveedor (web)                                         Agente de voz (herramientas)
       │ comandos                                                   │ consultas
       ▼                                                            ▼
┌──────────────────────┐   eventos (outbox)   ┌────────────────────────────────────────┐
│  LADO DE ESCRITURA    │ ───────────────────▶ │  PROYECTORES                            │
│  catalog.write        │  ServicioPublicado   │  actualizan los modelos de lectura      │
│  modelo normalizado   │  PrecioActualizado   └───────────────────┬────────────────────┘
│  + reglas de negocio  │  DisponibilidadCamb.                     ▼
└──────────────────────┘  ProveedorSuspendido  ┌────────────────────────────────────────┐
                           ReseñaPublicada      │  LADO DE LECTURA  catalog.read          │
                                                │  ficha_servicio (JSONB desnormalizado)  │
                                                │  embedding (pgvector)                   │
                                                │  disponibilidad_por_fecha               │
                                                └────────────────────────────────────────┘
```

### Lado de escritura

- Modelo de dominio normalizado, con agregados (`Servicio`, `Tarifa`, `CalendarioDisponibilidad`) y sus invariantes.
- Cada comando exitoso emite eventos de dominio en el outbox ([ADR-0009](0009-eventos-de-dominio-y-outbox.md)).

### Lado de lectura

- **`ficha_servicio`:** un documento `JSONB` por servicio con todo lo que el agente necesita en una sola fila: nombre, descripción, precio vigente, política de cancelación, RNT, fotos, calificación promedio, ubicación y etiquetas. Es lo que hacía MongoDB en el proyecto original.
- **`embedding`:** un vector (`pgvector`) de la descripción, para entender preferencias como "algo tranquilo, cerca del mar".
- **`disponibilidad_por_fecha`:** una tabla plana optimizada para filtrar por rango de fechas.
- **Búsqueda híbrida en una sola consulta:** filtros SQL (destino, fechas, capacidad, precio) + orden por similitud vectorial.
- Los modelos de lectura **solo los escriben los proyectores**; nadie más los modifica.

### Planificación

- El borrador del plan (`planning`) se escribe con comandos (`agregar_al_plan`, `quitar_del_plan`) y se lee como una **vista del plan** desnormalizada que se envía a la pantalla del viajero ([ADR-0007](0007-voz-para-conversar-pantalla-para-confirmar.md)).

### Dónde NO se aplica CQRS

- **`booking` y `payments`** se quedan con un solo modelo. Ahí importa la consistencia fuerte y el volumen de lectura es bajo; CQRS solo añadiría complejidad.

### Consistencia y reconstrucción

- Los modelos de lectura tienen **consistencia eventual** (milisegundos a pocos segundos de retraso).
- **La disponibilidad y el precio se re-verifican en el lado de escritura** al cotizar (`cotizar_plan`) y al reservar (saga, [ADR-0008](0008-saga-reservas-multiproveedor.md)). El modelo de lectura sirve para *sugerir*, nunca para *cobrar*.
- Los proyectores son idempotentes y los modelos de lectura se pueden **reconstruir desde cero** volviendo a procesar los eventos.
- Si hace falta más velocidad, se agrega Redis como caché delante del lado de lectura, sin cambiar el diseño.

## Consecuencias

- ✅ Las herramientas del agente responden con una sola consulta indexada, dentro del presupuesto de latencia.
- ✅ La búsqueda semántica y los filtros conviven en la misma consulta y la misma base de datos.
- ✅ El modelo de dominio queda limpio de necesidades de presentación.
- ✅ Conserva el aprendizaje del proyecto original (separar lectura y escritura) con menos infraestructura.
- ⚠️ Consistencia eventual: el agente puede sugerir algo que se acaba de llenar. Se mitiga con la re-verificación al cotizar y reservar.
- ⚠️ Hay más piezas: proyectores, eventos y la reconstrucción de los modelos de lectura.
- ⚠️ Lectura y escritura comparten la misma instancia de PostgreSQL.

## Criterio para revisar esta decisión

Mover el lado de lectura a un almacén dedicado (MongoDB, OpenSearch o una réplica de lectura) si las consultas del catálogo compiten de forma medible con las transacciones de `booking` y `payments`, o si el p95 de las herramientas supera el presupuesto del [ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md). Como el lado de lectura está detrás de un puerto (`CatalogQueries`), el cambio se limita a los proyectores y a un adaptador.

## Nota de implementación: fotos (2026-12-11)

- Las fotos de un servicio son **direcciones** (https) con el crédito del autor, guardadas en la instantánea del servicio y proyectadas a `ficha_servicio`. Los archivos viven fuera de la base, en un almacenamiento de objetos (ADR-0020); en el MVP, fotos de Unsplash bajo su licencia.
- El proveedor dueño las reemplaza con `PUT /catalogo/servicios/{id}/fotos`, que emite `catalog.FotosDelServicioActualizadas.v1` con la instantánea completa; el mismo proyector de la ficha la reprocesa. Guardado con concurrencia optimista (versión).
- Reglas del dominio: máximo 8 fotos, solo `https://`, sin espacios, crédito saneado. La primera es la portada.
