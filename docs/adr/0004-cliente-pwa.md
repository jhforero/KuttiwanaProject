# ADR-0004: Cliente: Progressive Web App en lugar de apps nativas

- **Estado:** Reemplazada por [ADR-0015](0015-app-viajero-react-native.md)
- **Fecha:** 2026-12-01

## Contexto

La experiencia objetivo es "un Jarvis en el celular": el viajero habla y el agente responde con voz. Esto requiere micrófono, audio en tiempo real y una interfaz que se sienta como una app.

Construir y mantener apps nativas para iOS y Android, más publicarlas en las tiendas, es costoso para una sola persona. Además, el panel de proveedores igual tiene que ser web.

## Opciones consideradas

1. **Apps nativas** (Swift + Kotlin): mejor experiencia, pero son dos bases de código y requieren pasar por las tiendas.
2. **Multiplataforma** (React Native / Flutter): una base de código móvil, pero sigue habiendo tiendas y una segunda base de código para la web de proveedores.
3. **PWA (Next.js):** una sola base de código para viajeros y proveedores, instalable en la pantalla de inicio, con micrófono y WebRTC soportados por los navegadores móviles modernos.

## Decisión

**PWA con Next.js**, instalable, con dos superficies en la misma aplicación:

- `/` → experiencia del viajero (voz + chat + tarjeta de plan + checkout).
- `/proveedores` → panel para publicar y gestionar servicios.

El audio viaja por **WebRTC** usando el SDK cliente de LiveKit (ver [ADR-0006](0006-arquitectura-de-voz-en-cascada.md)), que funciona en Chrome y Safari móviles.

## Consecuencias

- ✅ Una sola base de código y un despliegue; las actualizaciones llegan sin pasar por las tiendas.
- ✅ La demo de portafolio se comparte con un enlace, sin instalar nada.
- ⚠️ En iOS hay restricciones conocidas de las PWA (audio en segundo plano, notificaciones push con limitaciones). Para el MVP la conversación ocurre con la app en primer plano, lo cual es aceptable.
- ⚠️ No hay presencia en las tiendas de apps. Si H1 se valida, el [plan de transición](README.md) contempla un envoltorio nativo (por ejemplo Capacitor) o React Native en la fase 2, reutilizando la misma API.
