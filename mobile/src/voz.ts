/**
 * Voz con Kutti (paso 2 de ADR-0015) usando LiveKit.
 *
 * LiveKit necesita WebRTC, que Expo Go no trae. Por eso el SDK se carga SOLO dentro de una
 * development build: en Expo Go la app sigue funcionando por texto y el botón de voz lo explica.
 *
 * - El token lo emite el servidor de Kutti (la app nunca tiene las llaves de LiveKit).
 * - Cuando Kutti cambia el plan, el agente avisa por el canal de datos y la tarjeta se refresca.
 * - Lo que se dice (viajero y Kutti) llega transcrito por un flujo de texto y se muestra en el chat.
 */
import Constants, { ExecutionEnvironment } from 'expo-constants';
import type { Participant, RemoteParticipant, Room } from 'livekit-client';
import { NativeModules } from 'react-native';

import type { AccesoVoz } from './api';

/**
 * La voz solo está disponible si el módulo nativo de WebRTC de LiveKit está en la app.
 * No basta con detectar Expo Go: una app compilada sin el módulo también fallaría. Por eso se
 * revisa el módulo nativo directamente, con el mismo nombre que usa @livekit/react-native-webrtc.
 */
export const vozDisponible =
  Constants.executionEnvironment !== ExecutionEnvironment.StoreClient && NativeModules.LKRNWebRTCModule != null;

export type EstadoKutti = 'conectando' | 'escuchando' | 'pensando' | 'hablando' | 'desconectado';

export type EventosVoz = {
  alCambiarElPlan: () => void;
  alCambiarEstado: (estado: EstadoKutti) => void;
  alTranscribir: (de: 'viajero' | 'kutti', texto: string) => void;
  alTerminar: () => void;
};

export type LlamadaVoz = {
  silenciar: (silenciado: boolean) => Promise<void>;
  colgar: () => Promise<void>;
};

const TEMA_PLAN = 'kuttiwana.plan';
const TEMA_TRANSCRIPCION = 'lk.transcription';
const ATRIBUTO_ESTADO = 'lk.agent.state';

let globalesRegistradas = false;

function estadoDelAgente(valor: string | undefined): EstadoKutti | null {
  switch (valor) {
    case 'listening':
      return 'escuchando';
    case 'thinking':
      return 'pensando';
    case 'speaking':
      return 'hablando';
    case 'initializing':
      return 'conectando';
    default:
      return null;
  }
}

export async function llamarAKutti(acceso: AccesoVoz, eventos: EventosVoz): Promise<LlamadaVoz> {
  if (!vozDisponible) {
    throw new Error(
      'Esta app no tiene el módulo de voz. Abre la app Kuttiwana compilada con EAS; en Expo Go puedes escribirle a Kutti.',
    );
  }
  // Carga diferida: en Expo Go estos módulos nativos no existen y romperían la app al importarlos.
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const lkNative = require('@livekit/react-native');
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const lk = require('livekit-client') as typeof import('livekit-client');

  if (!globalesRegistradas) {
    lkNative.registerGlobals();
    globalesRegistradas = true;
  }
  await lkNative.AudioSession.startAudioSession();

  const sala: Room = new lk.Room();
  eventos.alCambiarEstado('conectando');

  sala.on(lk.RoomEvent.DataReceived, (_payload: Uint8Array, _p?: RemoteParticipant, _k?: unknown, tema?: string) => {
    if (tema === TEMA_PLAN) eventos.alCambiarElPlan();
  });

  sala.on(lk.RoomEvent.ParticipantAttributesChanged, (_cambios: Record<string, string>, p: Participant) => {
    if (p.isAgent) {
      const estado = estadoDelAgente(p.attributes[ATRIBUTO_ESTADO]);
      if (estado) eventos.alCambiarEstado(estado);
    }
  });

  sala.registerTextStreamHandler(TEMA_TRANSCRIPCION, async (lector, info) => {
    const texto = (await lector.readAll()).trim();
    if (texto) eventos.alTranscribir(info.identity === sala.localParticipant.identity ? 'viajero' : 'kutti', texto);
  });

  sala.on(lk.RoomEvent.Disconnected, () => {
    eventos.alCambiarEstado('desconectado');
    lkNative.AudioSession.stopAudioSession();
    eventos.alTerminar();
  });

  await sala.connect(acceso.url, acceso.token);
  await sala.localParticipant.setMicrophoneEnabled(true);

  return {
    silenciar: async (silenciado) => {
      await sala.localParticipant.setMicrophoneEnabled(!silenciado);
    },
    colgar: async () => {
      await sala.disconnect();
    },
  };
}
