/**
 * Voz en el celular (Android / iOS): LiveKit para React Native.
 *
 * En la web se usa plataformaVoz.web.ts (Metro elige el archivo según la plataforma), así el
 * navegador nunca intenta cargar los módulos nativos.
 */
import Constants, { ExecutionEnvironment } from 'expo-constants';
import type { Room } from 'livekit-client';
import { NativeModules } from 'react-native';

/**
 * La voz solo está disponible si el módulo nativo de WebRTC de LiveKit está en la app.
 * No basta con detectar Expo Go: una app compilada sin el módulo también fallaría. Por eso se
 * revisa el módulo nativo directamente, con el mismo nombre que usa @livekit/react-native-webrtc.
 */
export const vozDisponible =
  Constants.executionEnvironment !== ExecutionEnvironment.StoreClient && NativeModules.LKRNWebRTCModule != null;

export const MENSAJE_SIN_VOZ =
  'La voz funciona en la app Kuttiwana compilada con EAS, no en Expo Go. Aquí puedes escribirle a Kutti.';

let globalesRegistradas = false;

export async function prepararAudio(): Promise<void> {
  // Carga diferida: en Expo Go estos módulos nativos no existen y romperían la app al importarlos.
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const lkNative = require('@livekit/react-native');
  if (!globalesRegistradas) {
    lkNative.registerGlobals();
    globalesRegistradas = true;
  }
  await lkNative.AudioSession.startAudioSession();
}

/** En el celular el SDK nativo reproduce el audio de Kutti solo. */
export function reproducirAudioRemoto(_sala: Room): void {}

export function terminarAudio(): void {
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  require('@livekit/react-native').AudioSession.stopAudioSession();
}
