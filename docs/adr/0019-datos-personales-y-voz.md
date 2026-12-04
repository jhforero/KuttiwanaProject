# ADR-0019: Datos personales y voz: solo transcripciones, sin datos reales en el MVP

- **Estado:** Aceptada
- **Fecha:** 2026-12-03

## Contexto

Un agente de voz procesa datos personales: la voz misma, nombres, con quién viaja la persona, fechas, presupuesto y, del lado de los proveedores, documentos de identidad y permisos. En Colombia aplica el régimen de protección de datos personales (Ley 1581 de 2012), que exige, entre otras cosas, autorización del titular y una finalidad definida.

En el MVP el único usuario es el autor y todos los datos del catálogo son ficticios ([ADR-0002](0002-alcance-mvp-portafolio.md)), así que el riesgo actual es mínimo. Aun así, algunas decisiones de diseño son baratas hoy y muy caras de cambiar después.

> Nota: este ADR no es asesoría legal. Antes de abrir el producto a usuarios reales, el tratamiento de datos debe revisarse con un especialista.

## Decisión

**Principios que se aplican desde el MVP:**

1. **No se guarda el audio.** El audio solo existe en tránsito (WebRTC → STT). Lo que se persiste es la **transcripción** de cada turno, que además es lo que necesitan la auditoría y las evaluaciones ([ADR-0014](0014-observabilidad-y-evaluacion-del-agente.md)).
2. **Datos mínimos:** el agente pide solo lo necesario para armar el plan (fechas, número de personas, preferencias). No pide documentos ni datos de pago por voz.
3. **Transcripciones separadas de la identidad:** se guardan con el `session_id` y una referencia al viajero, de modo que puedan anonimizarse o borrarse sin romper las órdenes.
4. **Proveedores de IA en la nube:** se eligen o configuran para que no usen los datos para entrenar ni retengan contenido más allá de lo necesario, cuando el proveedor lo permita.
5. **Datos ficticios en el MVP:** el catálogo, los proveedores y sus documentos son inventados. No se cargan documentos reales.

**Pendiente para cuando haya usuarios reales:**
- Pedir autorización explícita del titular (consentimiento) al iniciar la primera conversación y al registrarse como proveedor.
- Política de tratamiento de datos publicada y tiempos de retención (por ejemplo, borrar transcripciones después de N días).
- Derecho a consultar y eliminar datos.

## Consecuencias

- ✅ No guardar audio reduce el riesgo, el costo de almacenamiento y la complejidad.
- ✅ El diseño queda listo para añadir consentimiento y retención sin migraciones dolorosas.
- ⚠️ Sin audio no se pueden re-escuchar conversaciones para depurar el STT; se compensa con las transcripciones y las métricas por etapa.
