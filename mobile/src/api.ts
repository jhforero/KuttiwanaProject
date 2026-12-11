/**
 * Clientes HTTP de la app.
 *
 * - Servidor del agente (puerto 8001): conversar con Kutti. La llave de Claude vive ahí, nunca en la app.
 * - API de Kuttiwana (puerto 8000): ver el plan y CONFIRMARLO. Confirmar es un toque del viajero en
 *   pantalla; el agente no puede hacerlo (ADR-0005, ADR-0007).
 */
import { AGENTE_URL, API_URL, VIAJERO_ID } from './config';

export type Item = {
  item_id: string;
  servicio_id: string;
  categoria: 'alojamiento' | 'actividad';
  esencial: boolean;
  nombre: string;
  desde: string;
  hasta: string | null;
  hora: string;
  personas: number;
};

export type Cotizacion = {
  cotizacion_id: string;
  vigente: boolean;
  subtotal_cop: number;
  tarifa_servicio_cop: number;
  tarifa_servicio_porcentaje: number;
  total_cop: number;
  vence_en: string;
};

export type Plan = {
  plan_id: string;
  estado: 'BORRADOR' | 'CONFIRMADO';
  viaje: { llegada: string; salida: string } | null;
  items: Item[];
  cotizacion: Cotizacion | null;
};

export type Conversacion = { conversacion_id: string; plan_id: string; saludo: string };
export type AccesoVoz = { url: string; token: string; sala: string; identidad: string };
export type RespuestaKutti = { respuesta: string; plan_id: string; herramientas: string[]; duracion_ms: number };

class ErrorDeServicio extends Error {}

async function pedir<T>(url: string, init: RequestInit = {}): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, {
      ...init,
      headers: { 'Content-Type': 'application/json', 'X-Demo-Actor': `viajero:${VIAJERO_ID}`, ...init.headers },
    });
  } catch {
    throw new ErrorDeServicio(`No hay conexión con ${new URL(url).host}. ¿La Mac y el teléfono están en el mismo Wi-Fi?`);
  }
  const cuerpo = r.status === 204 ? null : await r.json().catch(() => null);
  if (!r.ok) {
    const detalle = cuerpo?.detalle ?? cuerpo?.detail ?? `Error ${r.status}`;
    throw new ErrorDeServicio(typeof detalle === 'string' ? detalle : JSON.stringify(detalle));
  }
  return cuerpo as T;
}

export const agente = {
  /** Inicia la conversación; el destino elegido en el inicio queda en las preferencias del plan. */
  iniciar: (destino?: string) =>
    pedir<Conversacion>(`${AGENTE_URL}/conversaciones`, {
      method: 'POST',
      body: JSON.stringify({ viajero_id: VIAJERO_ID, destino }),
    }),
  /** Interés en un destino "Próximamente". */
  interes: (destino: string) =>
    pedir<Record<string, number>>(`${AGENTE_URL}/interes-destinos`, {
      method: 'POST',
      body: JSON.stringify({ viajero_id: VIAJERO_ID, destino }),
    }),
  enviar: (conversacionId: string, texto: string) =>
    pedir<RespuestaKutti>(`${AGENTE_URL}/conversaciones/${conversacionId}/mensajes`, {
      method: 'POST',
      body: JSON.stringify({ texto }),
    }),
  /** Token temporal de LiveKit para hablar con Kutti sobre el plan de esta conversación. */
  voz: (conversacionId: string) =>
    pedir<AccesoVoz>(`${AGENTE_URL}/conversaciones/${conversacionId}/voz`, { method: 'POST' }),
};

export const kuttiwana = {
  verPlan: (planId: string) => pedir<Plan>(`${API_URL}/planes/${planId}`),
  confirmar: (planId: string) => pedir<Plan>(`${API_URL}/planes/${planId}/confirmacion`, { method: 'POST' }),
};

export function pesos(valor: number): string {
  return '$' + Math.round(valor).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}
