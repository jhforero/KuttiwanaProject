/**
 * Tarjeta del plan: la "pantalla" de ADR-0007. La voz (o el chat) resume; aquí se ve el detalle
 * y aquí, y solo aquí, el viajero confirma.
 */
import { ActivityIndicator, Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { FichaVitrina, Plan, pesos } from './api';
import { colores } from './tema';

type Props = {
  plan: Plan | null;
  confirmando: boolean;
  onConfirmar: () => void;
  /** Fichas de la vitrina por servicio, para mostrar la foto de cada ítem del plan. */
  catalogo?: Map<string, FichaVitrina>;
};

function cuando(desde: string, hasta: string | null, hora: string): string {
  const f = (iso: string) => iso.slice(8, 10) + '/' + iso.slice(5, 7);
  return hasta ? `${f(desde)} → ${f(hasta)}` : `${f(desde)} · ${hora}`;
}

export function TarjetaPlan({ plan, confirmando, onConfirmar, catalogo }: Props) {
  if (!plan || plan.items.length === 0) {
    return (
      <View style={estilos.tarjeta}>
        <Text style={estilos.titulo}>Tu plan</Text>
        <Text style={estilos.vacio}>Aquí verás tu viaje mientras lo armas con Kutti.</Text>
      </View>
    );
  }

  const c = plan.cotizacion;
  const confirmado = plan.estado === 'CONFIRMADO';
  const puedeConfirmar = !confirmado && !!c?.vigente;

  return (
    <View style={estilos.tarjeta}>
      <Text style={estilos.titulo}>{confirmado ? '✓ Plan confirmado' : 'Tu plan'}</Text>
      {/* Con muchos ítems la lista se desplaza dentro de la tarjeta y no empuja el chat fuera de la pantalla */}
      <ScrollView style={estilos.items} contentContainerStyle={{ gap: 8 }} nestedScrollEnabled>
      {plan.items.map((i) => (
        <View key={i.item_id} style={estilos.item}>
          {catalogo?.get(i.servicio_id)?.fotos[0] ? (
            <Image source={{ uri: catalogo.get(i.servicio_id)!.fotos[0].url }} style={estilos.miniatura} />
          ) : (
            <Text style={estilos.icono}>{i.esencial ? '🏠' : '⛵'}</Text>
          )}
          <View style={{ flex: 1 }}>
            <Text style={estilos.nombre} numberOfLines={2}>{i.nombre}</Text>
            <Text style={estilos.detalle}>
              {cuando(i.desde, i.hasta, i.hora)} · {i.personas} {i.personas === 1 ? 'persona' : 'personas'}
            </Text>
          </View>
        </View>
      ))}
      </ScrollView>

      {c ? (
        <View style={estilos.totales}>
          <Text style={estilos.detalle}>
            {pesos(c.subtotal_cop)} + tarifa de servicio {pesos(c.tarifa_servicio_cop)}
          </Text>
          <Text style={estilos.total}>Total {pesos(c.total_cop)}</Text>
          {!c.vigente && !confirmado && (
            <Text style={estilos.aviso}>La cotización venció. Pídele a Kutti que cotice de nuevo.</Text>
          )}
        </View>
      ) : (
        <Text style={estilos.aviso}>Sin cotizar todavía. Pídele a Kutti el total.</Text>
      )}

      {!confirmado && (
        <Pressable
          accessibilityRole="button"
          disabled={!puedeConfirmar || confirmando}
          onPress={onConfirmar}
          style={[estilos.boton, (!puedeConfirmar || confirmando) && estilos.botonInactivo]}
        >
          {confirmando ? <ActivityIndicator color="#fff" /> : <Text style={estilos.textoBoton}>Confirmar plan</Text>}
        </Pressable>
      )}
    </View>
  );
}

const estilos = StyleSheet.create({
  tarjeta: {
    margin: 12,
    padding: 14,
    borderRadius: 16,
    backgroundColor: colores.tarjeta,
    borderWidth: 1,
    borderColor: colores.borde,
    gap: 8,
  },
  titulo: { fontSize: 16, fontWeight: '700', color: colores.texto },
  vacio: { color: colores.suave },
  items: { maxHeight: 150 },
  item: { flexDirection: 'row', gap: 10, alignItems: 'center' },
  icono: { fontSize: 20 },
  miniatura: { width: 44, height: 44, borderRadius: 8 },
  nombre: { fontWeight: '600', color: colores.texto },
  detalle: { color: colores.suave, fontSize: 13 },
  totales: { marginTop: 4, gap: 2 },
  total: { fontSize: 18, fontWeight: '800', color: colores.texto },
  aviso: { color: colores.aviso, fontSize: 13 },
  boton: { marginTop: 6, backgroundColor: colores.primario, borderRadius: 12, paddingVertical: 12, alignItems: 'center' },
  botonInactivo: { opacity: 0.4 },
  textoBoton: { color: '#fff', fontWeight: '700', fontSize: 16 },
});
