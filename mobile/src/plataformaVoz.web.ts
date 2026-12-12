/**
 * Voz en el navegador: el navegador ya trae WebRTC, así que basta con livekit-client.
 * Metro usa este archivo en la web en lugar de plataformaVoz.ts.
 */
import { RoomEvent, Track, type Room } from 'livekit-client';

export const vozDisponible = typeof window !== 'undefined' && typeof window.RTCPeerConnection !== 'undefined';

export const MENSAJE_SIN_VOZ = 'Este navegador no permite llamadas de voz. Aquí puedes escribirle a Kutti.';

export async function prepararAudio(): Promise<void> {}

/** En la web el audio de Kutti hay que conectarlo a un elemento <audio> de la página. */
export function reproducirAudioRemoto(sala: Room): void {
  sala.on(RoomEvent.TrackSubscribed, (pista) => {
    if (pista.kind === Track.Kind.Audio) {
      const elemento = pista.attach();
      elemento.dataset.kutti = 'voz';
      document.body.appendChild(elemento);
    }
  });
  sala.on(RoomEvent.TrackUnsubscribed, (pista) => {
    pista.detach().forEach((e) => e.remove());
  });
}

export function terminarAudio(): void {
  document.querySelectorAll('audio[data-kutti="voz"]').forEach((e) => e.remove());
}
