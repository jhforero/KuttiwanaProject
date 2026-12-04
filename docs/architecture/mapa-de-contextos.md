# Kuttiwana: mapa de contextos y lenguaje del dominio (DDD)

Este documento describe **cómo se divide el dominio**, **cómo se relacionan sus partes** y **qué significa cada palabra en cada parte**. Es la base de la modularidad del [ADR-0003](../adr/0003-monolito-modular.md): cada contexto delimitado es un módulo, y las relaciones de este mapa son las únicas dependencias permitidas entre módulos.

---

## 1. Subdominios: dónde está el valor

| Subdominio | Tipo | Por qué | Contexto que lo implementa |
|---|---|---|---|
| Planificación conversacional (entender al viajero, armar el plan, sugerir extras) | **Núcleo** | Es lo que diferencia a Kuttiwana de Booking o Airbnb. Aquí va el mejor diseño y el mayor esfuerzo. | Planificación (+ Agente de voz como canal) |
| Oferta turística local (alojamientos y actividades publicados) | De soporte | Necesario y propio del negocio, pero no diferenciador por sí solo. | Catálogo |
| Gestión y verificación de proveedores | De soporte | Requisito de confianza y cumplimiento (RNT). | Proveedores |
| Reservas multiproveedor | De soporte (complejo) | Sin él no hay venta; su complejidad está en la coordinación (saga), no en ser diferenciador. | Reservas |
| Cobro, comisiones y dispersión | De soporte | Las reglas de comisión son propias; el procesamiento de pagos es genérico. | Pagos |
| Reseñas | Genérico | Patrón conocido, sin diferencia competitiva. | Reseñas |
| Voz (STT, TTS), LLM, pasarela de pagos, RNT, identidad (futuro) | Genérico / externo | Se compra o se integra; nunca se construye. | Adaptadores detrás de puertos |

> Regla práctica: el esfuerzo de diseño se concentra en **Planificación**. Los contextos genéricos se resuelven con lo más simple que funcione.

---

## 2. Contextos delimitados

| Contexto | Responsabilidad | Agregados | Lo que NO hace |
|---|---|---|---|
| **Proveedores** | Registrar proveedores, recibir documentos, verificarlos (RNT, permisos, seguros), suspenderlos | `Proveedor` (estado, documentos, verificaciones) | No publica servicios ni conoce precios |
| **Catálogo** | Publicar servicios (alojamientos, actividades), sus tarifas y su disponibilidad; ofrecer búsqueda (CQRS, [ADR-0017](../adr/0017-cqrs-catalogo-y-planificacion.md)) | `Servicio` (tarifas, política de cancelación, fotos), `CalendarioDisponibilidad` | No arma planes ni cobra |
| **Planificación** | Mantener la conversación, las preferencias del viajero y el borrador del plan; cotizar; sugerir extras | `SesionConversacional` (turnos, preferencias), `Plan` (ítems, cotización vigente) | No reserva ni cobra; no inventa oferta |
| **Agente de voz** *(canal de Planificación)* | Convertir voz en intenciones y llamar a las herramientas de Planificación y Catálogo | Ninguno propio: es un cliente | No tiene reglas de negocio ni estado de dominio |
| **Reservas** | Convertir un plan confirmado en una orden y ejecutar la saga con cada proveedor | `Orden` (líneas de reserva, estado de la saga) | No decide precios ni comisiones |
| **Pagos** | Autorizar, capturar, reembolsar, calcular comisiones, dispersar a proveedores, llevar el libro contable | `Pago`, `Dispersion`, `AsientoContable` | No sabe qué se reservó, solo montos y beneficiarios |
| **Reseñas** | Recibir y publicar calificaciones de viajeros con reservas completadas | `Resena` | No modera proveedores |

---

## 3. Mapa de contextos

```mermaid
flowchart LR
    subgraph EXT["Sistemas externos"]
        RNT[(RNT)]
        PSP[(Pasarela de pagos)]
        IA[(STT · LLM · TTS)]
    end

    PROV["Proveedores"]
    CAT["Catálogo"]
    PLAN["Planificación<br/>(núcleo)"]
    VOZ["Agente de voz"]
    RES["Reservas"]
    PAG["Pagos"]
    RSN["Reseñas"]

    RNT -- "ACL: TourismRegistry" --> PROV
    PROV -- "U → D · Cliente-Proveedor<br/>ProveedorVerificado / Suspendido" --> CAT
    CAT -- "U → D · OHS + Lenguaje publicado<br/>FichaServicio" --> PLAN
    PLAN -- "U → D · OHS<br/>herramientas del agente" --> VOZ
    IA -- "ACL: LanguageModel, STT, TTS" --> VOZ
    PLAN -- "U → D · Cliente-Proveedor<br/>PlanConfirmado" --> RES
    CAT -- "U → D · OHS<br/>bloquear / liberar disponibilidad" --> RES
    PAG -- "U → D · OHS<br/>autorizar / capturar / anular" --> RES
    PSP -- "ACL: PaymentGateway" --> PAG
    RES -- "U → D · eventos<br/>ReservaCompletada" --> RSN
    RSN -- "U → D · Conformista<br/>ResenaPublicada" --> CAT
```

**Cómo leerlo:** la flecha va del contexto *upstream* (U, el que define el modelo) al *downstream* (D, el que lo consume). Por ejemplo, Catálogo es upstream de Planificación: Planificación usa el modelo de Catálogo tal como Catálogo lo publica.

### Relaciones explicadas

| Relación | Tipo | Por qué este tipo |
|---|---|---|
| RNT → Proveedores | **Capa anticorrupción (ACL)** | El modelo del RNT (y su API real, cuando exista) no debe contaminar el dominio. El puerto `TourismRegistry` traduce a `ResultadoVerificacion`. |
| Proveedores → Catálogo | **Cliente-Proveedor** | Catálogo necesita saber si un proveedor está habilitado. Proveedores publica `ProveedorVerificado` y `ProveedorSuspendido`; Catálogo reacciona publicando o retirando servicios. |
| Catálogo → Planificación | **Servicio abierto (OHS) + Lenguaje publicado** | Catálogo expone un modelo de lectura estable (`FichaServicio`) pensado para consumidores. Planificación no ve tablas internas de Catálogo. |
| Planificación → Agente de voz | **Servicio abierto (OHS)** | Las herramientas son la API pública de Planificación. El agente se adapta a ellas, nunca al revés. |
| IA → Agente de voz | **ACL** | Puertos `LanguageModel`, `SpeechToText`, `TextToSpeech`. Cambiar de proveedor no toca el dominio. |
| Planificación → Reservas | **Cliente-Proveedor** | Planificación entrega un `PlanConfirmado` con la **cotización congelada**. Reservas lo convierte en `Orden`. |
| Catálogo → Reservas | **OHS** | Reservas pide a Catálogo bloquear y liberar disponibilidad mediante comandos de su API pública. |
| Pagos → Reservas | **OHS** | Reservas (el orquestador de la saga) usa los comandos de Pagos: autorizar, capturar y anular. |
| Pasarela → Pagos | **ACL** | Puerto `PaymentGateway`. En el MVP es un adaptador simulado ([ADR-0010](../adr/0010-pagos-plataforma-recaudadora.md)). |
| Reservas → Reseñas | **Eventos** | Solo `ReservaCompletada` habilita una reseña. |
| Reseñas → Catálogo | **Conformista** | Catálogo acepta `ResenaPublicada` tal cual para actualizar la calificación en su modelo de lectura. |

### Núcleo compartido (mínimo)

Solo los **objetos de valor genéricos** (`Dinero` en centavos de COP, `RangoFechas`, identificadores tipados) viven en un paquete compartido. **Ninguna entidad de dominio se comparte.** Compartir más acoplaría los contextos.

---

## 4. Lenguaje ubicuo: la misma palabra significa cosas distintas

Este es el motivo principal para separar contextos: cada uno usa las palabras con un sentido preciso, y ese sentido **cambia** entre contextos.

| Palabra | En Catálogo | En Planificación | En Reservas | En Pagos |
|---|---|---|---|---|
| **Servicio** | Oferta publicada: un alojamiento o una actividad, con tarifas y calendario | — (se habla de **ítem del plan**) | — (se habla de **línea de reserva**) | — (solo un concepto cobrado) |
| **Precio** | **Tarifa** vigente según temporada y número de personas | **Cotización**: total con tarifa de servicio, congelado por un tiempo limitado | Monto de cada línea, tomado de la cotización | **Monto** en centavos, dividido en neto del proveedor y comisión |
| **Disponibilidad** | Calendario de fechas o cupos libres | Lo que el agente *cree* que está libre (modelo de lectura, puede estar desactualizado) | **Bloqueo temporal** (*hold*) y luego confirmación | — |
| **Proveedor** | Dueño del servicio (nombre visible + RNT) | Quien ofrece un ítem | Contraparte que confirma o rechaza una línea | **Beneficiario** de la dispersión (cuenta bancaria) |
| **Viajero** | — | Interlocutor con preferencias | **Titular** de la orden | **Pagador** |
| **Cancelar** | — | Quitar un ítem del borrador (sin efecto económico) | Anular la orden o una línea según la política | **Reembolsar** según la política de cada ítem |

---

## 5. Glosario

| Término | Contexto | Definición |
|---|---|---|
| **Sesión conversacional** | Planificación | Una conversación entre el viajero y el agente, por voz o texto. Guarda turnos (solo transcripción, [ADR-0019](../adr/0019-datos-personales-y-voz.md)) y preferencias. |
| **Turno** | Planificación | Un intercambio: lo que dijo el viajero, las herramientas llamadas y lo que respondió el agente. |
| **Preferencias** | Planificación | Lo que el agente sabe del viaje: destino, fechas, acompañantes, presupuesto, intereses. |
| **Plan (borrador)** | Planificación | Conjunto de ítems que el viajero está armando. Se puede modificar libremente. |
| **Ítem del plan** | Planificación | Un servicio del catálogo con fecha, cantidad y personas. Puede ser **esencial** o **opcional**. |
| **Ítem esencial** | Planificación, Reservas | Sin él, el plan no tiene sentido (el alojamiento). Si falla su reserva, se cancela la orden. |
| **Ítem opcional** | Planificación, Reservas | Complementa el plan (una actividad). Si falla, se ofrece una alternativa o se quita. |
| **Sugerencia** | Planificación | Un ítem que el agente propone añadir (*upselling*), según reglas medibles (H3). Máximo una por turno. |
| **Cotización** | Planificación | Cálculo del total con tarifa de servicio. Es la única fuente de precios que el agente puede mencionar. Vence a los N minutos. |
| **Plan confirmado** | Planificación → Reservas | Plan aceptado por el viajero en pantalla, con la cotización congelada. Es el contrato entre ambos contextos. |
| **Orden** | Reservas | Lo que se va a reservar y cobrar. Tiene líneas y un estado de saga. |
| **Línea de reserva** | Reservas | La reserva de un ítem con un proveedor concreto. |
| **Bloqueo temporal (*hold*)** | Catálogo, Reservas | Disponibilidad apartada mientras la saga termina. Expira si no se confirma. |
| **Compensación** | Reservas | Acción que deshace un paso ya hecho (liberar un bloqueo, anular una autorización). |
| **Tarifa de servicio** | Pagos | Porcentaje que paga el viajero a la plataforma. |
| **Comisión** | Pagos | Porcentaje que la plataforma retiene del precio del proveedor. |
| **Dispersión** | Pagos | Pago al proveedor de su neto, programado después de prestado el servicio. |
| **Política de cancelación** | Catálogo, Pagos | Regla elegida por el proveedor para cada servicio: flexible, moderada o estricta. |
| **Proveedor verificado** | Proveedores | Proveedor con documentos aprobados y RNT vigente. Solo sus servicios se publican. |
| **RNT** | Proveedores | Registro Nacional de Turismo. Requisito para prestar servicios turísticos en Colombia. |
| **Ficha de servicio** | Catálogo | Documento desnormalizado del modelo de lectura que consumen las herramientas del agente. |

---

## 6. Eventos de dominio que cruzan contextos

Estos son los **contratos públicos** entre módulos ([ADR-0009](../adr/0009-eventos-de-dominio-y-outbox.md)). Los eventos internos de un contexto no se listan aquí.

| Evento | Publica | Consume | Efecto |
|---|---|---|---|
| `ProveedorVerificado` | Proveedores | Catálogo | Habilita la publicación de sus servicios |
| `ProveedorSuspendido` | Proveedores | Catálogo | Retira sus servicios del modelo de lectura |
| `ServicioPublicado` / `ServicioActualizado` | Catálogo | Catálogo (proyector) | Actualiza `FichaServicio` |
| `DisponibilidadCambiada` | Catálogo | Catálogo (proyector) | Actualiza `disponibilidad_por_fecha` |
| `PlanConfirmado` | Planificación | Reservas | Crea la `Orden` e inicia la saga |
| `PagoAutorizado` / `PagoRechazado` | Pagos | Reservas | Avanza o termina la saga |
| `LineaReservada` / `LineaRechazada` | Reservas (interno de la saga) | Reservas | Decide entre continuar, ofrecer alternativa o compensar |
| `OrdenConfirmada` | Reservas | Pagos, Planificación | Captura el pago; cierra la sesión del plan |
| `OrdenCancelada` | Reservas | Pagos, Catálogo | Anula o reembolsa; libera bloqueos |
| `ReservaCompletada` | Reservas | Reseñas, Pagos | Habilita la reseña; libera la dispersión |
| `ResenaPublicada` | Reseñas | Catálogo | Actualiza la calificación en `FichaServicio` |

---

## 7. Reglas que este mapa impone al código

1. Un módulo solo importa la **API pública** de los módulos con los que tiene una relación en este mapa (verificado con `import-linter`, [ADR-0016](../adr/0016-backend-y-agente-en-python.md)).
2. Nunca hay claves foráneas ni *joins* entre esquemas de distintos contextos ([ADR-0012](../adr/0012-persistencia-postgresql.md)).
3. Cada sistema externo entra por una capa anticorrupción (un puerto + un adaptador).
4. Si una palabra empieza a significar dos cosas dentro de un mismo contexto, es una señal de que el límite del contexto está mal trazado: se revisa este mapa antes de seguir.
