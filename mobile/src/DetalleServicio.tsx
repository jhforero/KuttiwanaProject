/**
 * Detalle de un hotel o plan: todas sus fotos, descripción, precio de referencia y el botón para
 * marcarlo como favorito. Los favoritos se los pasa la app a Kutti al empezar la conversación.
 */
import { Modal, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { fechaCorta, FichaVitrina, pesos, porUnidad } from './api';
import { Galeria } from './Galeria';
import { colores } from './tema';

const POLITICAS: Record<string, string> = {
  flexible: 'Cancelación flexible',
  moderada: 'Cancelación moderada',
  estricta: 'Cancelación estricta',
};

type Props = {
  ficha: FichaVitrina | null;
  elegido: boolean;
  onAlternar?: (id: string) => void;
  onCerrar: () => void;
};

export function DetalleServicio({ ficha, elegido, onAlternar, onCerrar }: Props) {
  const { width } = useWindowDimensions();
  if (!ficha) return null;
  const duracion = ficha.duracion_horas ? ` · ${ficha.duracion_horas} h` : '';

  return (
    <Modal visible animationType="slide" onRequestClose={onCerrar}>
      <SafeAreaView style={estilos.pantalla} edges={['top', 'bottom']}>
        <ScrollView>
          <Galeria fotos={ficha.fotos} ancho={width} alto={300} />
          <View style={estilos.cuerpo}>
            <Text style={estilos.zona}>
              {ficha.zona} · {ficha.subtipo.replace('_', ' ')}
              {duracion}
            </Text>
            <Text style={estilos.nombre}>{ficha.nombre}</Text>
            <Text style={estilos.precio}>
              Desde {pesos(ficha.precio_desde_cop)}
              <Text style={estilos.unidad}> / {porUnidad(ficha.unidad_precio)}</Text>
            </Text>
            {ficha.proxima_fecha && (
              <Text style={estilos.proxima}>📅 Próxima fecha disponible: {fechaCorta(ficha.proxima_fecha)}</Text>
            )}
            <Text style={estilos.descripcion}>{ficha.descripcion}</Text>
            <Text style={estilos.dato}>
              {POLITICAS[ficha.politica_cancelacion] ?? ficha.politica_cancelacion} · hasta {ficha.capacidad}{' '}
              {ficha.capacidad === 1 ? 'persona' : 'personas'}
            </Text>
            {ficha.etiquetas.length > 0 && (
              <View style={estilos.etiquetas}>
                {ficha.etiquetas.slice(0, 6).map((e) => (
                  <Text key={e} style={estilos.etiqueta}>
                    {e}
                  </Text>
                ))}
              </View>
            )}
            <Text style={estilos.nota}>
              Precio de referencia. El total exacto te lo da Kutti al cotizar tus fechas.
            </Text>
          </View>
        </ScrollView>
        <View style={estilos.barra}>
          <Pressable accessibilityRole="button" onPress={onCerrar} style={[estilos.boton, estilos.secundario]}>
            <Text style={estilos.textoSecundario}>Volver</Text>
          </Pressable>
          {onAlternar && (
            <Pressable
              accessibilityRole="button"
              onPress={() => onAlternar(ficha.servicio_id)}
              style={[estilos.boton, estilos.botonCorazon, elegido && estilos.elegido]}
            >
              <Text style={[estilos.textoCorazon, elegido && { color: '#fff' }]}>
                {elegido ? '♥ Me interesa' : '♡ Me interesa'}
              </Text>
            </Pressable>
          )}
        </View>
      </SafeAreaView>
    </Modal>
  );
}

const estilos = StyleSheet.create({
  pantalla: { flex: 1, backgroundColor: colores.fondo },
  cuerpo: { padding: 16, gap: 8 },
  zona: { color: colores.primario, fontWeight: '700', textTransform: 'capitalize' },
  nombre: { fontSize: 24, fontWeight: '800', color: colores.texto },
  precio: { fontSize: 18, fontWeight: '800', color: colores.texto },
  unidad: { fontSize: 14, fontWeight: '400', color: colores.suave },
  descripcion: { color: colores.texto, fontSize: 15, lineHeight: 22 },
  dato: { color: colores.suave },
  etiquetas: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  etiqueta: {
    backgroundColor: colores.primarioClaro,
    color: colores.primario,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
    fontSize: 12,
    fontWeight: '600',
  },
  nota: { color: colores.suave, fontSize: 12, marginTop: 4 },
  barra: { flexDirection: 'row', gap: 10, padding: 12, borderTopWidth: 1, borderTopColor: colores.borde },
  boton: { flex: 1, borderRadius: 12, paddingVertical: 14, alignItems: 'center' },
  secundario: { backgroundColor: '#fff', borderWidth: 1, borderColor: colores.borde, flex: 0.6 },
  primario: { backgroundColor: colores.primario },
  botonCorazon: { backgroundColor: '#fff', borderWidth: 2, borderColor: colores.corazon },
  elegido: { backgroundColor: colores.corazon },
  textoCorazon: { fontWeight: '800', color: colores.corazon, fontSize: 16 },
  proxima: { color: colores.primario, fontWeight: '700' },
  textoSecundario: { fontWeight: '700', color: colores.texto },
  textoPrimario: { fontWeight: '700', color: '#fff', fontSize: 16 },
});
