# Kuttiwana: arquitectura de negocio

Este documento describe **qué hace el negocio** (capacidades), **cómo entrega valor** (cadena de valor) y **quién participa** (actores), independientemente de la tecnología. Es la capa de negocio que conecta el modelo de negocio ([README de ADRs](../adr/README.md)) con el mapa de contextos ([mapa-de-contextos.md](mapa-de-contextos.md)) y los diagramas C4 ([c4.md](c4.md)).

---

## 1. Actores

| Actor | Qué busca | Cómo interactúa |
|---|---|---|
| **Viajero** | Armar un viaje completo dentro de Colombia sin buscar en varias apps | App móvil: conversa por voz o texto con el agente, confirma y paga en pantalla |
| **Anfitrión** | Llenar su alojamiento y ganar más con experiencias | Web de proveedores: publica su casa, tarifas, disponibilidad y documentos |
| **Proveedor de actividades** | Vender lanchas, tours o guianzas a viajeros que ya vienen al destino | Web de proveedores: publica actividades, cupos y documentos |
| **Administrador de la plataforma** | Mantener la confianza y el cumplimiento | Panel de verificación: aprueba o rechaza proveedores |
| **Agente de IA** *(actor sistémico)* | Convertir la intención del viajero en un plan vendible | Conversa con el viajero y usa las herramientas de la plataforma |
| **Externos** | — | Registro Nacional de Turismo, pasarela de pagos, servicios de IA en la nube |

---

## 2. Mapa de capacidades de negocio

Una capacidad es **lo que** el negocio debe ser capaz de hacer, no **cómo** lo hace. Se agrupan en estratégicas, centrales y de soporte.

| Capacidades estratégicas | Capacidades centrales | Capacidades de soporte |
|---|---|---|
| **1. Gestión del ecosistema** | **3. Planificación de viajes** ⭐ | **6. Gestión financiera** |
| 1.1 Adquisición de proveedores | 3.1 Comprensión de la intención del viajero | 6.1 Cobro |
| 1.2 Definición de comisiones y tarifas | 3.2 Gestión de preferencias | 6.2 Cálculo de comisiones |
| 1.3 Selección de destinos | 3.3 Composición del plan | 6.3 Dispersión a proveedores |
| **2. Medición y aprendizaje** | 3.4 Cotización | 6.4 Reembolsos |
| 2.1 Validación de hipótesis (H1–H3) | 3.5 Recomendación de extras (*upselling*) | 6.5 Contabilidad interna |
| 2.2 Analítica de conversión | **4. Gestión de la oferta** | **7. Confianza y cumplimiento** |
| 2.3 Calidad del agente (evaluaciones) | 4.1 Publicación de servicios | 7.1 Verificación de proveedores (RNT, permisos, seguros) |
| | 4.2 Gestión de tarifas y temporadas | 7.2 Re-verificación periódica |
| | 4.3 Gestión de disponibilidad | 7.3 Reseñas y reputación |
| | 4.4 Búsqueda y descubrimiento | 7.4 Protección de datos personales *(futuro)* |
| | **5. Gestión de reservas** | **8. Gestión de identidad** *(futuro)* |
| | 5.1 Creación de órdenes | 8.1 Registro de viajeros y proveedores |
| | 5.2 Coordinación multiproveedor | 8.2 Autenticación y roles |
| | 5.3 Manejo de fallos y alternativas | |
| | 5.4 Cancelaciones | |

⭐ **Capacidad diferenciadora.** Es donde Kuttiwana compite y donde se concentra la inversión.

### Nivel de madurez objetivo en el MVP

| Capacidad | MVP | Comentario |
|---|---|---|
| 3. Planificación de viajes | **Alta** | Es lo que el MVP demuestra |
| 4. Gestión de la oferta | Media | Datos ficticios, panel de proveedores mínimo |
| 5. Gestión de reservas | Media | Saga completa con fallos simulados |
| 6. Gestión financiera | Media | Comisiones y libro contable reales; pasarela simulada |
| 7. Confianza y cumplimiento | Baja | Proceso de verificación diseñado; RNT simulado |
| 2. Medición y aprendizaje | Baja | Hipótesis simuladas; evaluaciones del agente sí |
| 1. Gestión del ecosistema | Ninguna | Fuera del alcance del MVP |
| 8. Gestión de identidad | Ninguna | Diferida ([ADR-0018](../adr/0018-sin-autenticacion-en-el-mvp.md)) |

### Capacidades → contextos (módulos)

| Capacidad | Contexto que la implementa |
|---|---|
| 3. Planificación de viajes | Planificación + Agente de voz |
| 4. Gestión de la oferta | Catálogo |
| 5. Gestión de reservas | Reservas |
| 6. Gestión financiera | Pagos |
| 7.1–7.2 Verificación | Proveedores |
| 7.3 Reseñas | Reseñas |
| 2.3 Calidad del agente | Observabilidad y evaluaciones ([ADR-0014](../adr/0014-observabilidad-y-evaluacion-del-agente.md)) |

---

## 3. Cadena de valor: "Del 'quiero viajar' al 'quiero volver'"

La cadena de valor principal, vista desde el viajero. Cada etapa lista su resultado y las capacidades que la habilitan.

```mermaid
flowchart LR
    A["1. Inspirarse<br/><i>'Quiero ir a Cartagena'</i>"] --> B["2. Definir el viaje<br/><i>fechas, con quién, presupuesto</i>"]
    B --> C["3. Armar el plan<br/><i>casa + actividades</i>"]
    C --> D["4. Ampliar el plan<br/><i>extras sugeridos</i>"]
    D --> E["5. Confirmar y pagar<br/><i>un solo pago</i>"]
    E --> F["6. Reservar<br/><i>cada proveedor confirma</i>"]
    F --> G["7. Viajar<br/><i>servicios prestados</i>"]
    G --> H["8. Calificar y volver<br/><i>reseña, próximo viaje</i>"]
```

| Etapa | Resultado para el viajero | Capacidades | Valor para el negocio |
|---|---|---|---|
| 1. Inspirarse | Siente que alguien lo escucha | 3.1 | Inicio de la conversión |
| 2. Definir el viaje | Sus preferencias quedan claras sin formularios | 3.1, 3.2 | Datos para personalizar |
| 3. Armar el plan | Un plan concreto con opciones reales | 3.3, 4.4 | Primer ítem vendible |
| 4. Ampliar el plan | Descubre experiencias que no conocía | 3.5, 4.4 | **Upselling: sube el valor de la orden** |
| 5. Confirmar y pagar | Paga una vez y sabe exactamente qué compró | 3.4, 6.1, 6.2 | Ingreso: tarifa de servicio + comisión |
| 6. Reservar | Recibe confirmación o una alternativa si algo falla | 5.1–5.3, 4.3 | Confianza; menos cancelaciones |
| 7. Viajar | Los servicios se prestan como se prometió | 6.3, 7.1 | Dispersión a proveedores; retención de proveedores |
| 8. Calificar y volver | Su opinión cuenta; recibe ideas para otro viaje | 7.3, 3.5 | Reputación y recompra |

### Cadena de valor secundaria: el proveedor

```mermaid
flowchart LR
    P1["Registrarse"] --> P2["Enviar documentos"] --> P3["Ser verificado"] --> P4["Publicar servicios"] --> P5["Recibir reservas"] --> P6["Prestar el servicio"] --> P7["Recibir su pago"]
```

Capacidades: 7.1 → 4.1–4.3 → 5.2 → 6.3.

---

## 4. Modelo de negocio (resumen)

| Bloque | Definición |
|---|---|
| Segmentos | Viajero colombiano local · Anfitriones · Proveedores de actividades |
| Propuesta de valor | Viajero: "dime a dónde quieres ir y te armo todo". Proveedor: más clientes y ventas cruzadas sin hacer marketing |
| Canales | App móvil con agente de voz · Web de proveedores |
| Relación con clientes | Asistida por IA (conversacional), autoservicio para proveedores |
| Fuentes de ingreso | Tarifa de servicio al viajero + comisión al proveedor, sobre estadías y actividades; upselling |
| Recursos clave | Agente de IA, catálogo verificado, red de proveedores locales |
| Actividades clave | Adquirir y verificar proveedores, mejorar el agente, operar pagos y reservas |
| Socios clave | Proveedores locales, pasarela de pagos, proveedores de IA, LiveKit |
| Estructura de costos | IA por minuto (STT + LLM + TTS), infraestructura, comisiones de la pasarela, adquisición de proveedores |
