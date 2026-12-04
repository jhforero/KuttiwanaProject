# ADR-0018: Sin autenticación en el MVP, con la identidad aislada detrás de un puerto

- **Estado:** Aceptada
- **Fecha:** 2026-12-03

## Contexto

El MVP lo usa una sola persona (el autor) para validar que el flujo funciona: hablar con el agente, armar un plan, pagar en sandbox y reservar. No se va a publicar todavía.

Pedir registro como primer paso añade fricción y trabajo (proveedor de identidad, sesiones, recuperación de contraseña, roles) sin aportar a lo que el MVP quiere demostrar. Además, en un producto de este tipo el registro debería llegar **lo más tarde posible**: idealmente, el viajero conversa y arma su plan sin cuenta y solo se identifica al momento de pagar.

Sin embargo, varias decisiones dependen de saber *quién* actúa:
- El plan, la orden y el pago pertenecen a un viajero.
- Un servicio pertenece a un proveedor.
- La verificación de documentos la hace un administrador.
- El agente de voz actúa *en nombre* del viajero y no debe poder hacer más que él.

## Opciones consideradas

1. **Autenticación completa desde el MVP** (proveedor de identidad administrado + roles): correcto, pero es trabajo que no se usa todavía.
2. **Nada de identidad en el código:** lo más rápido, pero el día que se agregue la autenticación habría que tocar todos los módulos.
3. **Sin autenticación, pero con la identidad como concepto explícito detrás de un puerto.**

## Decisión

**El MVP no tiene autenticación**, pero la identidad existe en el diseño:

- **Puerto `CurrentActor`** en cada caso de uso: devuelve `{actor_id, rol}` con rol `viajero`, `proveedor` o `admin`.
- **Adaptador del MVP `FixedActor`:** lee el actor de la configuración (o de un encabezado `X-Demo-Actor` solo en desarrollo), lo que permite al autor cambiar de rol para probar la app del viajero, la web de proveedores y el panel de verificación.
- **Todas las entidades guardan su dueño** (`traveler_id`, `provider_id`) desde el primer día.
- **El agente de voz recibe el actor de la sesión** y lo propaga en cada llamada a herramientas. Nunca elige el actor.
- Las reglas de autorización ("un proveedor solo edita sus servicios") se escriben en los casos de uso desde ahora, contra `CurrentActor`.

## Consecuencias

- ✅ Cero fricción para probar el MVP.
- ✅ Agregar autenticación después cambia un adaptador (`FixedActor` → adaptador del proveedor de identidad), no los módulos.
- ✅ Las reglas de autorización ya están escritas y probadas.
- ⚠️ El MVP **no se puede exponer públicamente** tal como está. Queda como condición explícita para cualquier despliegue público.
- ⚠️ El encabezado `X-Demo-Actor` debe estar deshabilitado fuera de desarrollo.

## Pendiente para un sprint futuro

ADR de identidad y acceso: proveedor de identidad (por ejemplo Amazon Cognito, coherente con [ADR-0020](0020-entornos-local-y-aws.md)), registro diferido hasta el pago, roles y cómo se autentica la sesión de voz de LiveKit (token emitido por la API para el viajero autenticado).
