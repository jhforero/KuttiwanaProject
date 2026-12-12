/**
 * Vitrina del destino: galería de fotos, hoteles y planes para mirar y marcar como favoritos,
 * y el botón para hablar con Kutti, que arranca la llamada con esos favoritos en su contexto.
 */
import { useEffect, useMemo, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from 'react-native';

import { fechaCorta, FichaVitrina, Foto, kuttiwana, pesos, porUnidad, Vitrina } from './api';
import { DetalleServicio } from './DetalleServicio';
import { Destino } from './destinos';
import { Galeria } from './Galeria';
import { colores } from './tema';

const MAX_FAVORITOS = 6;

type Props = {
  destino: Destino;
  favoritosIniciales?: string[];
  onHablar: (favoritos: string[], vitrina: Vitrina | null, conVoz: boolean) => void;
};

function Tarjeta({
  ficha,
  elegido,
  onVer,
  onAlternar,
}: {
  ficha: FichaVitrina;
  elegido: boolean;
  onVer: () => void;
  onAlternar: () => void;
}) {
  const portada = ficha.fotos[0]?.url;
  // El corazón va AL LADO del área que abre el detalle (no adentro): en la web un botón no puede
  // contener otro botón.
  return (
    <View style={estilos.tarjeta}>
      <Pressable accessibilityRole="button" accessibilityLabel={`Ver ${ficha.nombre}`} onPress={onVer}>
        {portada ? (
          <Image source={{ uri: portada }} style={estilos.portada} />
        ) : (
          <View style={[estilos.portada, { backgroundColor: colores.borde }]} />
        )}
        <View style={estilos.info}>
          <Text style={estilos.nombre} numberOfLines={2}>
            {ficha.nombre}
          </Text>
          <Text style={estilos.zona} numberOfLines={1}>
            {ficha.zona}
          </Text>
          {ficha.proxima_fecha && <Text style={estilos.proxima}>📅 Desde el {fechaCorta(ficha.proxima_fecha)}</Text>}
          <Text style={estilos.precio}>
            desde {pesos(ficha.precio_desde_cop)}
            <Text style={estilos.unidad}> /{porUnidad(ficha.unidad_precio)}</Text>
          </Text>
        </View>
      </Pressable>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={elegido ? `Quitar ${ficha.nombre} de favoritos` : `Marcar ${ficha.nombre} como favorito`}
        onPress={onAlternar}
        hitSlop={8}
        style={[estilos.corazon, elegido && { backgroundColor: colores.corazon }]}
      >
        <Text style={[estilos.textoCorazon, elegido && { color: '#fff' }]}>{elegido ? '♥' : '♡'} Me interesa</Text>
      </Pressable>
    </View>
  );
}

export function PantallaDestino({ destino, favoritosIniciales = [], onHablar }: Props) {
  const { width } = useWindowDimensions();
  const [vitrina, setVitrina] = useState<Vitrina | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [favoritos, setFavoritos] = useState<string[]>(favoritosIniciales);
  const [detalle, setDetalle] = useState<FichaVitrina | null>(null);

  useEffect(() => {
    kuttiwana
      .vitrina()
      .then(setVitrina)
      .catch((e: Error) => setError(e.message));
  }, []);

  // Galería del destino: la foto de la tarjeta y una de cada servicio, sin repetir
  const fotosDestino = useMemo<Foto[]>(() => {
    const vistas = new Set<string>([destino.foto]);
    const fotos: Foto[] = [{ url: destino.foto, credito: destino.credito }];
    for (const f of [...(vitrina?.actividades ?? []), ...(vitrina?.alojamientos ?? [])].flatMap((x) => x.fotos)) {
      if (!vistas.has(f.url)) {
        vistas.add(f.url);
        fotos.push(f);
      }
    }
    return fotos.slice(0, 8);
  }, [vitrina, destino]);

  const alternar = (id: string) =>
    setFavoritos((fs) => (fs.includes(id) ? fs.filter((x) => x !== id) : [...fs, id].slice(-MAX_FAVORITOS)));

  const seccion = (titulo: string, ayuda: string, fichas: FichaVitrina[]) => (
    <View style={{ gap: 8 }}>
      <View style={estilos.encabezadoSeccion}>
        <Text style={estilos.titulo}>{titulo}</Text>
        <Text style={estilos.ayuda}>{ayuda}</Text>
      </View>
      <FlatList
        horizontal
        data={fichas}
        keyExtractor={(f) => f.servicio_id}
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={{ paddingHorizontal: 16, gap: 12 }}
        renderItem={({ item }) => (
          <Tarjeta
            ficha={item}
            elegido={favoritos.includes(item.servicio_id)}
            onVer={() => setDetalle(item)}
            onAlternar={() => alternar(item.servicio_id)}
          />
        )}
      />
    </View>
  );

  return (
    <View style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={{ paddingBottom: 24, gap: 20 }}>
        <View>
          <Galeria fotos={fotosDestino} ancho={width} alto={240} />
          <View style={estilos.lema}>
            <Text style={estilos.textoLema}>{destino.lema}</Text>
          </View>
        </View>

        {!vitrina && !error && <ActivityIndicator color={colores.primario} style={{ marginTop: 20 }} />}
        {error && (
          <Text style={estilos.error}>
            No pude cargar los hoteles y planes: {error}. Igual puedes hablar con Kutti.
          </Text>
        )}
        {vitrina && seccion('Dónde quedarte', 'Toca para ver fotos · ♡ Me interesa para guardarlo', vitrina.alojamientos)}
        {vitrina && seccion('Qué hacer', 'Planes y experiencias', vitrina.actividades)}
      </ScrollView>

      <View style={estilos.barra}>
        <Text style={estilos.resumen}>
          {favoritos.length === 0
            ? 'Marca lo que te guste y Kutti arma el plan contigo.'
            : `${favoritos.length} ${favoritos.length === 1 ? 'favorito' : 'favoritos'} · Kutti empezará por ahí`}
        </Text>
        <View style={{ flexDirection: 'row', gap: 10 }}>
          <Pressable
            accessibilityRole="button"
            onPress={() => onHablar(favoritos, vitrina, false)}
            style={[estilos.boton, estilos.secundario]}
          >
            <Text style={estilos.textoSecundario}>💬 Escribirle</Text>
          </Pressable>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Hablar con Kutti por voz"
            onPress={() => onHablar(favoritos, vitrina, true)}
            style={[estilos.boton, estilos.primario]}
          >
            <Text style={estilos.textoPrimario}>🎙 Hablar con Kutti</Text>
          </Pressable>
        </View>
      </View>

      <DetalleServicio
        ficha={detalle}
        elegido={!!detalle && favoritos.includes(detalle.servicio_id)}
        onAlternar={alternar}
        onCerrar={() => setDetalle(null)}
      />
    </View>
  );
}

const estilos = StyleSheet.create({
  lema: {
    position: 'absolute',
    left: 12,
    bottom: 28,
    backgroundColor: 'rgba(0,0,0,0.45)',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 10,
  },
  textoLema: { color: '#fff', fontWeight: '700' },
  encabezadoSeccion: { paddingHorizontal: 16 },
  titulo: { fontSize: 20, fontWeight: '800', color: colores.texto },
  ayuda: { color: colores.suave, fontSize: 13 },
  tarjeta: {
    width: 200,
    borderRadius: 16,
    overflow: 'hidden',
    backgroundColor: colores.tarjeta,
    borderWidth: 1,
    borderColor: colores.borde,
  },
  portada: { width: 200, height: 130 },
  corazon: {
    position: 'absolute',
    top: 8,
    right: 8,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 999,
    backgroundColor: 'rgba(255,255,255,0.95)',
  },
  textoCorazon: { color: colores.corazon, fontWeight: '800', fontSize: 12 },
  proxima: { color: colores.primario, fontSize: 12, fontWeight: '700', marginTop: 2 },
  info: { padding: 10, gap: 2 },
  nombre: { fontWeight: '700', color: colores.texto },
  zona: { color: colores.suave, fontSize: 12 },
  precio: { fontWeight: '800', color: colores.texto, marginTop: 2 },
  unidad: { fontWeight: '400', color: colores.suave, fontSize: 12 },
  error: { color: colores.aviso, paddingHorizontal: 16 },
  barra: {
    padding: 12,
    gap: 8,
    borderTopWidth: 1,
    borderTopColor: colores.borde,
    backgroundColor: colores.fondo,
  },
  resumen: { color: colores.suave, fontSize: 13 },
  boton: { borderRadius: 14, paddingVertical: 14, alignItems: 'center' },
  secundario: { flex: 0.8, backgroundColor: '#fff', borderWidth: 1, borderColor: colores.borde },
  primario: { flex: 1.2, backgroundColor: colores.primario },
  textoSecundario: { fontWeight: '700', color: colores.texto },
  textoPrimario: { fontWeight: '800', color: '#fff', fontSize: 16 },
});
