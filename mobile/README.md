# App del viajero (React Native · Expo SDK 58)

Kutti en el celular ([ADR-0015](../docs/adr/0015-app-viajero-react-native.md)): conversación **por texto y por voz**, la tarjeta del plan que se actualiza mientras hablan y el botón **Confirmar plan** (el toque del viajero en pantalla, [ADR-0007](../docs/adr/0007-voz-para-conversar-pantalla-para-confirmar.md)).

| Cómo la abres | Texto | Voz |
|---|---|---|
| **Expo Go** (QR, iPhone y Android) | ✅ | — (Expo Go no trae WebRTC) |
| **Development build** (Android, compilada con EAS) | ✅ | ✅ |

## Arquitectura

```
Teléfono
 ├─▶ Servidor de Kutti   :8001  (Mac)  → chat con Claude + herramientas → API
 │                                     → emite tokens temporales de LiveKit para la voz
 ├─▶ LiveKit Cloud               ◀──▶  Agente de voz (Mac, modo dev) → Claude + herramientas → API
 │      (audio + transcripciones + aviso "plan_actualizado" por el canal de datos)
 └─▶ API de Kuttiwana    :8000  (Docker, Mac) → ver el plan y CONFIRMARLO
```

- **Las llaves de Claude y de LiveKit nunca están en la app.** El servidor de Kutti emite un token de LiveKit que vale para una sala, un viajero y 10 minutos.
- **La voz y el chat comparten el plan:** el token despacha al agente de voz con el plan de la conversación.
- **La tarjeta se actualiza mientras Kutti habla:** cuando una herramienta cambia el plan, el agente avisa por el canal de datos y la app lo vuelve a leer.

- **La llave de Claude nunca está en la app.** Cualquiera podría extraerla del teléfono. La app habla con el servidor del agente, que usa el mismo núcleo de Kutti (mismas herramientas, mismo mínimo privilegio, mismos límites).
- **Confirmar no pasa por el agente:** la app llama directo a `POST /planes/{id}/confirmacion`.
- **MVP sin login** ([ADR-0018](../docs/adr/0018-sin-autenticacion-en-el-mvp.md)): cada instalación genera un `viajero_id`; el agente y la app actúan como ese viajero.

## Cómo probarla en tu teléfono

Necesitas Node.js en la Mac (`brew install node`) y la app **Expo Go** en el teléfono. La Mac y el teléfono deben estar **en el mismo Wi-Fi**.

1. **API** (desde la raíz del repo):
   ```bash
   docker compose up -d
   ```
2. **Servidor del agente** (en otra pestaña de la Terminal):
   ```bash
   cd voice-agent
   uv run kuttiwana-agente-http
   ```
   Si macOS pregunta si permites conexiones entrantes para Python, acepta: es para que el teléfono llegue.
3. **Configura la IP de tu Mac** para la app:
   ```bash
   cd mobile
   ipconfig getifaddr en0          # muestra la IP, p. ej. 192.168.1.50
   cp .env.example .env            # y reemplaza 192.168.1.50 por tu IP en .env
   ```
4. **Instala y arranca la app** (en otra pestaña):
   ```bash
   npm install
   npx expo start
   ```
5. **Escanea el QR:** en **iPhone**, con la cámara; en **Android**, desde la app Expo Go.

Si cambias la IP o el `.env`, reinicia con `npx expo start --clear`.

## Voz: development build para Android

Se hace **una sola vez** (y de nuevo solo si se agregan librerías nativas). Necesitas la cuenta de Expo.

1. **Compilar en la nube de Expo** (desde `mobile/`):
   ```bash
   npm install
   npx eas-cli@latest login
   npx eas-cli@latest init                                       # vincula el proyecto con tu cuenta (la primera vez)
   npx eas-cli@latest build --profile development --platform android
   ```
   Tarda unos minutos. Al final muestra un **enlace y un QR** para descargar el APK.
2. **Instalar en el Android:** abre el enlace en el teléfono, descarga el APK e instálalo. Si Android lo pide, permite instalar apps de esa fuente.
3. **Encender todo en la Mac**, cada uno en su pestaña:
   ```bash
   docker compose up -d                                   # raíz: API
   cd voice-agent && uv run kuttiwana-agente-http         # servidor de Kutti (chat + tokens de voz)
   cd voice-agent && uv run kuttiwana-voz dev             # agente de voz conectado a LiveKit Cloud
   cd mobile && npx expo start --dev-client               # servidor de desarrollo de la app
   ```
4. **Abrir la app Kuttiwana** (no Expo Go) en el Android y escanear el QR o elegir el servidor de la lista.
5. Toca **🎙** y háblale a Kutti. Verás lo que dicen escrito en el chat y la tarjeta del plan actualizándose.

## Estructura

```
App.tsx              Pantalla: conversación, tarjeta del plan y barra de escritura
src/api.ts           Clientes del servidor del agente y del API (tipos de Plan, Cotización…)
src/TarjetaPlan.tsx  Tarjeta del plan con el botón Confirmar
src/voz.ts           Llamada de voz con LiveKit (solo en development build), estado de Kutti y transcripciones
src/config.ts        Direcciones (EXPO_PUBLIC_*) y viajero del MVP
eas.json             Perfil de compilación "development" (APK para Android)
src/tema.ts          Colores
```

## Verificación

```bash
npm run typecheck
```


## Página web

La misma app corre en el navegador:

```bash
cd mobile
npx expo start --web
```

Se abre en `http://localhost:8081`. Usa **localhost** (no la IP de la Mac): el navegador solo deja usar el micrófono en `localhost` o en `https`. El API, el servidor de Kutti y el agente de voz deben estar corriendo igual que para el celular.
