/**
 * Inicio: tarjetas de destinos con foto. El destino activo abre a Kutti; los "Próximamente"
 * registran interés (validar demanda antes de abrir un destino nuevo).
 */
import { useState } from 'react';
import { ImageBackground, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { agente } from './api';
import { DESTINOS, Destino } from './destinos';
import { colores } from './tema';

type Props = { onElegir: (destino: Destino) => void };

export function Inicio({ onElegir }: Props) {
  const [anotados, setAnotados] = useState<Set<string>>(new Set());

  const tocar = (d: Destino) => {
    if (d.activo) return onElegir(d);
    if (anotados.has(d.id)) return;
    setAnotados((s) => new Set(s).add(d.id));
    agente.interes(d.id).catch(() => {
      /* el interés es una señal, no algo que el viajero deba ver fallar */
    });
  };

  return (
    <ScrollView contentContainerStyle={estilos.contenido}>
      <Text style={estilos.saludo}>¿A dónde quieres ir?</Text>
      <Text style={estilos.ayuda}>Elige un destino y arma tu viaje con Kutti, por chat o por voz.</Text>

      {DESTINOS.filter((d) => d.activo).map((d) => (
        <Pressable
          key={d.id}
          accessibilityRole="button"
          accessibilityLabel={d.activo ? `Ver hoteles y planes en ${d.nombre}` : `${d.nombre}, próximamente`}
          onPress={() => tocar(d)}
          style={({ pressed }) => [estilos.tarjeta, pressed && { opacity: 0.9 }]}
        >
          <ImageBackground source={{ uri: d.foto }} style={estilos.foto} imageStyle={estilos.imagen}>
            <View style={estilos.velo} />
            {!d.activo && (
              <View style={estilos.etiqueta}>
                <Text style={estilos.textoEtiqueta}>{anotados.has(d.id) ? '¡Te avisaremos!' : 'Próximamente'}</Text>
              </View>
            )}
            <View style={estilos.pie}>
              <Text style={estilos.region}>{d.region}</Text>
              <Text style={estilos.nombre}>{d.nombre}</Text>
              <Text style={estilos.lema}>{d.lema}</Text>
              {d.activo && <Text style={estilos.accion}>Ver hoteles y planes →</Text>}
            </View>
            <Text style={estilos.credito}>{d.credito}</Text>
          </ImageBackground>
        </Pressable>
      ))}

      <Text style={estilos.seccion}>Próximamente en Colombia</Text>
      <Text style={estilos.ayuda}>Toca los que te gustaría visitar y te avisamos cuando abran.</Text>
      <View style={estilos.rejilla}>
        {DESTINOS.filter((d) => !d.activo).map((d) => (
          <Pressable
            key={d.id}
            accessibilityRole="button"
            accessibilityLabel={`${d.nombre}, próximamente`}
            onPress={() => tocar(d)}
            style={({ pressed }) => [estilos.mini, pressed && { opacity: 0.9 }]}
          >
            <ImageBackground source={{ uri: d.foto }} style={estilos.fotoMini} imageStyle={estilos.imagen}>
              <View style={estilos.velo} />
              <View style={estilos.pieMini}>
                <Text style={estilos.nombreMini}>{d.nombre}</Text>
                <Text style={estilos.lemaMini} numberOfLines={1}>
                  {anotados.has(d.id) ? '♥ ¡Te avisaremos!' : d.region}
                </Text>
              </View>
            </ImageBackground>
          </Pressable>
        ))}
      </View>
    </ScrollView>
  );
}

const estilos = StyleSheet.create({
  contenido: { padding: 16, gap: 14 },
  saludo: { fontSize: 24, fontWeight: '800', color: colores.texto },
  ayuda: { color: colores.suave, marginTop: -8, marginBottom: 4 },
  tarjeta: { borderRadius: 20, overflow: 'hidden', backgroundColor: colores.primario },
  foto: { height: 210, justifyContent: 'flex-end' },
  imagen: { borderRadius: 20 },
  velo: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: 'rgba(0,0,0,0.32)' },
  pie: { padding: 16, gap: 2 },
  region: { color: '#E6F4F1', fontSize: 12, fontWeight: '600', letterSpacing: 0.5 },
  nombre: { color: '#fff', fontSize: 26, fontWeight: '800' },
  lema: { color: '#F1F5F4' },
  accion: { color: '#fff', fontWeight: '700', marginTop: 8 },
  etiqueta: {
    position: 'absolute',
    top: 12,
    right: 12,
    backgroundColor: 'rgba(255,255,255,0.92)',
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
  },
  textoEtiqueta: { color: colores.texto, fontWeight: '700', fontSize: 12 },
  credito: { position: 'absolute', bottom: 6, right: 10, color: 'rgba(255,255,255,0.7)', fontSize: 10 },
  seccion: { fontSize: 18, fontWeight: '800', color: colores.texto, marginTop: 8 },
  rejilla: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 12 },
  mini: { width: '48.5%', borderRadius: 16, overflow: 'hidden', backgroundColor: colores.primario },
  fotoMini: { height: 130, justifyContent: 'flex-end' },
  pieMini: { padding: 10 },
  nombreMini: { color: '#fff', fontSize: 17, fontWeight: '800' },
  lemaMini: { color: '#F1F5F4', fontSize: 12 },
});
