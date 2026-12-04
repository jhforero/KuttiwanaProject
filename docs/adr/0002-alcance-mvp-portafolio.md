# ADR-0002: Alcance del MVP: portafolio primero, integraciones externas simuladas

- **Estado:** Aceptada
- **Fecha:** 2026-12-01

## Contexto

El proyecto lo desarrolla una sola persona, con presupuesto limitado. Tiene dos objetivos en orden de prioridad:

1. **Portafolio:** demostrar dominio de arquitectura empresarial, de software y de agentes de IA con voz.
2. **Negocio (opcional):** si hay señal, evolucionar hacia un producto real. Si no, abandonarlo rápido sin pérdida.

Un MVP "completo" (pagos reales, integración real con el RNT, apps nativas, varios destinos) tomaría meses y diluiría el foco del portafolio.

## Opciones consideradas

1. Construir el producto completo y en producción.
2. Hacer solo documentación de arquitectura, sin código.
3. **Tajada vertical funcional:** un flujo completo de punta a punta, con las integraciones externas simuladas detrás de puertos (interfaces).

## Decisión

El MVP implementa **un solo flujo de punta a punta**:

> El viajero habla con el agente → el agente arma un plan con alojamiento + actividades → el viajero lo confirma en pantalla → se cobra (sandbox) → se reserva con cada proveedor (saga) → se confirma o compensa.

**Dentro del alcance:**
- Agente de voz y texto en español.
- Un solo destino piloto con unos 15 alojamientos y 15 actividades sembrados (*seed data*).
- Panel web mínimo para que un proveedor publique un servicio.
- Saga de reserva con compensación.

**Simulado detrás de puertos (adaptadores falsos):**
- Pasarela de pagos (modo sandbox o adaptador simulado).
- Consulta del Registro Nacional de Turismo (RNT).
- Confirmación de disponibilidad del proveedor (con fallos aleatorios configurables para demostrar compensación).
- Validación con usuarios (ver hipótesis simuladas en el [README](README.md)).

**Fuera del alcance:** apps nativas, transporte, comida, varios destinos, facturación electrónica, multi-idioma.

## Consecuencias

- ✅ Se puede terminar en semanas, no meses.
- ✅ Cada simulación está detrás de un puerto (arquitectura hexagonal). Pasar a la integración real cambia un adaptador, no el dominio. Esto en sí mismo demuestra arquitectura.
- ✅ Los fallos simulados permiten *mostrar* en una demo la resiliencia (sagas, reintentos), algo difícil de provocar con servicios reales.
- ⚠️ El MVP no prueba la viabilidad comercial; solo la técnica. Queda declarado explícitamente.
- ⚠️ Riesgo de que lo simulado esconda complejidad real (por ejemplo, conciliación de pagos). Se mitiga documentando en cada adaptador qué haría la versión real.
