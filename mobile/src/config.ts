/**
 * Direcciones de los servicios que corren en la Mac.
 *
 * El teléfono no puede usar "localhost" (sería el propio teléfono): hay que poner la IP local
 * de la Mac en mobile/.env (ver .env.example). Expo inyecta las variables EXPO_PUBLIC_* al iniciar.
 */
export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? '';
export const AGENTE_URL = process.env.EXPO_PUBLIC_AGENTE_URL ?? '';

export function configuracionFaltante(): string | null {
  if (!API_URL || !AGENTE_URL) {
    return 'Falta configurar EXPO_PUBLIC_API_URL y EXPO_PUBLIC_AGENTE_URL en mobile/.env con la IP de tu Mac.';
  }
  return null;
}

/** Viajero del MVP sin login (ADR-0018): un identificador por instalación de la app. */
export const VIAJERO_ID = `app-${Math.random().toString(36).slice(2, 10)}`;
