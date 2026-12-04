# ADR-0011: Verificación de proveedores como proceso explícito con integración RNT simulada

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

Cualquier persona con una casa, una lancha o un tour puede registrarse como proveedor. La confianza del viajero y el cumplimiento normativo dependen de que solo se publiquen proveedores legítimos.

En Colombia, la Ley 2068 de 2020 y el Decreto 1836 de 2021 imponen obligaciones a los prestadores de servicios turísticos y a las plataformas digitales que los intermedian, entre ellas la inscripción en el **Registro Nacional de Turismo (RNT)**, mostrar el número de RNT del prestador y retirar los anuncios que no cumplan. La regulación sigue en evolución (hay proyectos de decreto en 2026 que endurecen la verificación periódica).

> Nota: este ADR no es asesoría legal. Antes de operar comercialmente, los requisitos deben revisarse con un abogado especialista en turismo.

## Opciones consideradas

1. **Publicación libre + reseñas:** crecimiento rápido, pero alto riesgo legal y de confianza.
2. **Curaduría manual de cada proveedor:** máxima calidad, pero no escala.
3. **Verificación documental como proceso del dominio + reseñas posteriores.**

## Decisión

**La verificación es un proceso explícito en el módulo `providers`**, con un ciclo de vida:

```
REGISTRADO ─▶ DOCUMENTOS_ENVIADOS ─▶ EN_REVISIÓN ─▶ VERIFICADO ─▶ (re-verificación periódica)
                                          └─▶ RECHAZADO          └─▶ SUSPENDIDO (RNT vencido, quejas)
```

- **Requisitos por tipo de proveedor** como configuración:
  - Alojamiento: RNT vigente, documento de identidad y autorización de propiedad horizontal cuando aplique.
  - Actividades acuáticas: RNT, permisos de la embarcación y póliza de seguro.
  - Guías: RNT y tarjeta profesional cuando aplique.
- **Puerto `TourismRegistry`** para consultar el RNT. En el MVP es un **adaptador simulado** con casos vigente / vencido / inexistente.
- Solo los proveedores `VERIFICADO` se publican en el catálogo (evento `ProveedorVerificado`, ver [ADR-0009](0009-eventos-de-dominio-y-outbox.md)). Un `ProveedorSuspendido` retira sus servicios automáticamente.
- **Re-verificación periódica** programada (configurable).
- El número de RNT se muestra en cada anuncio.
- Las **reseñas** solo las pueden escribir viajeros con una reserva completada.

## Consecuencias

- ✅ El cumplimiento normativo se modela como una capacidad de negocio, no como un parche.
- ✅ El agente solo puede recomendar oferta verificada, porque el catálogo solo la contiene.
- ✅ El paso a la integración real cambia un adaptador.
- ⚠️ El proceso de verificación agrega fricción al registro de proveedores, lo cual puede afectar a H2.
- ⚠️ La revisión de documentos en el MVP es manual (panel de administración mínimo).
