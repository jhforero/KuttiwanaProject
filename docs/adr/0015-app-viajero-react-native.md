# ADR-0015: App del viajero en React Native (Expo) y panel web separado para proveedores

- **Estado:** Aceptada
- **Fecha:** 2026-12-01
- **Reemplaza a:** [ADR-0004](0004-cliente-pwa.md)

## Contexto

El [ADR-0004](0004-cliente-pwa.md) eligió una PWA para tener una sola base de código y una demo que se comparte con un enlace. Al revisar esa decisión contra la propuesta de valor aparece un problema: **la voz es el gancho del producto** ("un Jarvis en el celular"), y la experiencia de voz es justo donde una PWA es más débil:

- En iOS, las PWA tienen restricciones de audio, de micrófono y de ejecución en segundo plano. Las notificaciones push también son más limitadas.
- Una conversación de voz se interrumpe si el usuario bloquea la pantalla o cambia de app.
- No hay presencia en las tiendas de apps, que es donde el viajero espera encontrar una app de viajes.

Además, como pieza de portafolio, una app móvil nativa demuestra una capacidad distinta (desarrollo móvil) a la de una web.

## Opciones consideradas

1. **Mantener la PWA** ([ADR-0004](0004-cliente-pwa.md)): más simple, pero con una experiencia de voz débil en el canal principal.
2. **Apps nativas** (Swift + Kotlin): la mejor experiencia, pero dos bases de código; inviable para una persona.
3. **Flutter:** una sola base de código móvil y buen rendimiento, pero con Dart como lenguaje adicional y menos ejemplos de agentes de voz que en el ecosistema React.
4. **React Native con Expo:** una base de código para iOS y Android, ecosistema React y SDK de LiveKit disponible para React Native.

## Decisión

**React Native con Expo para la app del viajero** y una **web separada y sencilla para los proveedores**.

```
apps/
  mobile/          → React Native (Expo): voz, chat, tarjeta de plan, checkout
  provider-web/    → Web sencilla (React + Vite): publicar servicios, documentos, reservas
```

- **Audio:** WebRTC mediante el SDK de LiveKit para React Native. La arquitectura de voz del [ADR-0006](0006-arquitectura-de-voz-en-cascada.md) no cambia; solo cambia el cliente.
- **Expo con *development builds*:** WebRTC requiere módulos nativos, así que no se usa Expo Go. Se compila con EAS Build.
- **La interfaz multimodal** del [ADR-0007](0007-voz-para-conversar-pantalla-para-confirmar.md) se mantiene. La sincronización del plan en pantalla usa el canal de datos de LiveKit.
- **El panel de proveedores sigue siendo web**, porque los proveedores trabajan desde el computador (subir documentos, gestionar disponibilidad). Una app móvil para ellos no aporta valor en el MVP.
- **Distribución de la demo:** TestFlight (iOS) y APK interno o pruebas internas de Google Play (Android), más un **video de la demo** en el README del repositorio para los revisores que no instalen la app.
- **Tipos del cliente:** se generan desde el contrato OpenAPI del backend (ver [ADR-0016](0016-backend-y-agente-en-python.md)).

## Consecuencias

- ✅ La experiencia de voz es estable en iOS y Android, sin las restricciones de las PWA.
- ✅ Habilita notificaciones push reales (confirmación de reserva, recordatorios, upselling durante el viaje).
- ✅ El portafolio suma desarrollo móvil multiplataforma.
- ⚠️ Son dos superficies de frontend (móvil + web de proveedores) en lugar de una.
- ⚠️ La demo ya no se comparte con un solo enlace; se compensa con el video y las builds de prueba.
- ⚠️ Hay un ciclo de compilación y publicación más lento que en la web. Las actualizaciones de JavaScript se pueden enviar *over-the-air* con EAS Update cuando no cambian módulos nativos.

## Lección registrada

El ADR-0004 optimizó la **velocidad de desarrollo** cuando la propuesta de valor exigía optimizar la **calidad de la experiencia de voz**. Las decisiones de cliente deben evaluarse primero contra el canal principal de la propuesta de valor.

## Nota de implementación (2026-12-04)

- **Expo SDK 58**, en dos pasos. **Paso 1:** chat de texto, tarjeta del plan y botón Confirmar, corriendo en **Expo Go** (sin compilar, con QR en iPhone y Android). **Paso 2:** voz con LiveKit en una *development build* (WebRTC no está en Expo Go); Android primero, porque instalar en iPhone exige firma de Apple.
- **Servidor HTTP del agente** (`voice-agent`, puerto 8001): la app no habla con Claude directamente. La llave de Anthropic se queda en el servidor; la app solo conversa con Kutti y, para confirmar, llama al API.
- Cliente HTTP escrito a mano con tipos; la generación desde OpenAPI queda pendiente para cuando la app crezca.
- **Paso 2 · voz en la app (2026-12-07):** SDK de LiveKit para React Native con sus plugins de Expo, cargado solo fuera de Expo Go (en Expo Go la app sigue por texto). El servidor de Kutti emite tokens de LiveKit (una sala, un viajero, 10 minutos) con **despacho explícito** del agente `kutti` y el plan de la conversación en la metadata, así voz y chat comparten el plan. El agente avisa `plan_actualizado` por el canal de datos y las transcripciones llegan por el flujo `lk.transcription`. Compilación de desarrollo para Android con EAS (`eas.json`, perfil `development`, APK). Se bloquea el permiso de cámara, que no se usa.
- **Paso 3 · inicio con destinos (2026-12-11):** pantalla de inicio con tarjetas de destino y foto. Cartagena abre a Kutti con el destino ya guardado en las preferencias del plan (Kutti no vuelve a preguntarlo, ni por chat ni por voz). Los demás destinos aparecen como **"Próximamente"** y tocarlos registra interés en el servidor de Kutti (`/interes-destinos`, en memoria por ahora) para decidir qué destino abrir después. La lista de destinos y las fotos (Unsplash, con crédito del autor) viven en la app mientras haya un solo destino activo; después vendrán del API y del almacenamiento de objetos. La navegación es un estado de dos pantallas, sin librería nueva: agregar Expo Router u otra librería con código nativo obligaría a recompilar la app con EAS.
- **Paso 4 · vitrina del destino (2026-12-11):** al tocar Cartagena se abre una vitrina con galería de fotos, hoteles y planes (lectura pública `GET /catalogo/vitrina` sobre el modelo de lectura). Cada ficha abre su detalle con todas las fotos y se puede marcar como favorita. El botón **Hablar con Kutti** abre la conversación y **arranca la llamada sola**; los favoritos viajan al servidor de Kutti (solo ids, validados contra el catálogo: deben existir y estar publicados) y entran al contexto del agente por chat y por voz (en la metadata del despacho). Durante la conversación, una tira de fotos muestra los favoritos y lo que Kutti agrega al plan, y la tarjeta del plan muestra la foto de cada ítem.
- **Paso 5 · fechas y más destinos (2026-12-11):** el inicio muestra Cartagena en grande y ocho destinos de Colombia "Próximamente" en una rejilla de fotos. La vitrina muestra en cada hotel o plan su **próxima fecha disponible** desde hoy, y Kutti tiene una herramienta nueva, `fechas_disponibles`, para proponer las fechas más próximas cuando el viajero no las tiene (prompt `sistema_v2`). La marca pasa a azul; volver es una flecha arriba a la izquierda y "Me interesa" un corazón con su leyenda.
- **Paso 6 · página web (2026-12-11):** la misma app corre en el navegador con **Expo web** (`react-native-web`), sin un segundo código. La voz en la web usa `livekit-client` directamente, porque el navegador ya trae WebRTC: el código propio de cada plataforma vive en `plataformaVoz.ts` (celular) y `plataformaVoz.web.ts` (navegador), y Metro elige el archivo según la plataforma. El API y el servidor de Kutti aceptan llamadas del navegador solo desde orígenes locales (CORS configurable con `cors_origenes_regex`). El micrófono del navegador exige un contexto seguro: en desarrollo, abrir la página en `http://localhost:8081`.
