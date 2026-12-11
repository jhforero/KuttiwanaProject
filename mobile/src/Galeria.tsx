/**
 * Galería de fotos deslizable con indicador de posición y crédito del autor.
 */
import { useState } from 'react';
import { Image, NativeScrollEvent, NativeSyntheticEvent, ScrollView, StyleSheet, Text, View } from 'react-native';

import { Foto } from './api';
import { colores } from './tema';

type Props = { fotos: Foto[]; ancho: number; alto: number; redondeo?: number };

export function Galeria({ fotos, ancho, alto, redondeo = 0 }: Props) {
  const [actual, setActual] = useState(0);
  const alDeslizar = (e: NativeSyntheticEvent<NativeScrollEvent>) =>
    setActual(Math.round(e.nativeEvent.contentOffset.x / ancho));

  if (fotos.length === 0) {
    return (
      <View style={[estilos.vacia, { width: ancho, height: alto, borderRadius: redondeo }]}>
        <Text style={estilos.textoVacio}>Sin fotos todavía</Text>
      </View>
    );
  }

  return (
    <View style={{ width: ancho, height: alto, borderRadius: redondeo, overflow: 'hidden' }}>
      <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} onMomentumScrollEnd={alDeslizar}>
        {fotos.map((f) => (
          <Image key={f.url} source={{ uri: f.url }} style={{ width: ancho, height: alto }} resizeMode="cover" />
        ))}
      </ScrollView>
      {fotos.length > 1 && (
        <View style={estilos.puntos}>
          {fotos.map((f, i) => (
            <View key={f.url} style={[estilos.punto, i === actual && estilos.puntoActual]} />
          ))}
        </View>
      )}
      {!!fotos[actual]?.credito && <Text style={estilos.credito}>{fotos[actual].credito}</Text>}
    </View>
  );
}

const estilos = StyleSheet.create({
  vacia: { backgroundColor: colores.borde, alignItems: 'center', justifyContent: 'center' },
  textoVacio: { color: colores.suave },
  puntos: { position: 'absolute', bottom: 10, alignSelf: 'center', flexDirection: 'row', gap: 6 },
  punto: { width: 7, height: 7, borderRadius: 4, backgroundColor: 'rgba(255,255,255,0.55)' },
  puntoActual: { backgroundColor: '#fff', width: 18 },
  credito: { position: 'absolute', top: 8, right: 10, color: 'rgba(255,255,255,0.85)', fontSize: 10 },
});
