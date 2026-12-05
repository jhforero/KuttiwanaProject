# App del viajero (React Native · Expo SDK 58)

Kutti en el celular ([ADR-0015](../docs/adr/0015-app-viajero-react-native.md)). **Paso 1:** chat de texto con Kutti, la tarjeta del plan que se actualiza mientras conversan y el botón **Confirmar plan** (el toque del viajero en pantalla, [ADR-0007](../docs/adr/0007-voz-para-conversar-pantalla-para-confirmar.md)). Corre en **Expo Go**, en iPhone y Android, escaneando un QR.

**Paso 2 (siguiente):** la voz. LiveKit necesita WebRTC, que Expo Go no trae, así que requiere una *development build*.

## Arquitectura

```
Teléfono (Expo Go)
 ├─▶ Servidor del agente  :8001  (voice-agent, en la Mac)  → Claude + herramientas → API
 └─▶ API de Kuttiwana     :8000  (Docker, en la Mac)       → ver el plan y CONFIRMARLO
```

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

## Estructura

```
App.tsx              Pantalla: conversación, tarjeta del plan y barra de escritura
src/api.ts           Clientes del servidor del agente y del API (tipos de Plan, Cotización…)
src/TarjetaPlan.tsx  Tarjeta del plan con el botón Confirmar
src/config.ts        Direcciones (EXPO_PUBLIC_*) y viajero del MVP
src/tema.ts          Colores
```

## Verificación

```bash
npm run typecheck
```
