/**
 * Kuttiwana · app del viajero: Kutti por texto y por voz, la tarjeta del plan y la confirmación.
 * La voz solo funciona en la development build (LiveKit necesita WebRTC, que Expo Go no trae);
 * en Expo Go la app sigue funcionando por texto.
 */
import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ActivityIndicator,
  BackHandler,
  FlatList,
  KeyboardAvoidingView,
  Image,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { agente, FichaVitrina, kuttiwana, Plan, Vitrina } from './src/api';
import { configuracionFaltante } from './src/config';
import { DetalleServicio } from './src/DetalleServicio';
import { Destino } from './src/destinos';
import { Inicio } from './src/Inicio';
import { PantallaDestino } from './src/PantallaDestino';
import { TarjetaPlan } from './src/TarjetaPlan';
import { EstadoKutti, LlamadaVoz, llamarAKutti, vozDisponible } from './src/voz';
import { colores } from './src/tema';

type Mensaje = { id: string; de: 'kutti' | 'viajero' | 'sistema'; texto: string };

let contador = 0;
const nuevo = (de: Mensaje['de'], texto: string): Mensaje => ({ id: String(contador++), de, texto });

type PropsConversacion = {
  destino: Destino;
  favoritos: string[];
  vitrina: Vitrina | null;
  conVoz: boolean;
  onVolver: () => void;
};

function Conversacion({ destino, favoritos, vitrina, conVoz, onVolver }: PropsConversacion) {
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [conversacionId, setConversacionId] = useState<string | null>(null);
  const [planId, setPlanId] = useState<string | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [texto, setTexto] = useState('');
  const [pensando, setPensando] = useState(false);
  const [confirmando, setConfirmando] = useState(false);
  const [llamada, setLlamada] = useState<LlamadaVoz | null>(null);
  const [estadoKutti, setEstadoKutti] = useState<EstadoKutti>('desconectado');
  const [silenciado, setSilenciado] = useState(false);
  const lista = useRef<FlatList<Mensaje>>(null);
  const planIdActual = useRef<string | null>(null);
  const [detalle, setDetalle] = useState<FichaVitrina | null>(null);

  // Fichas del catálogo por id, para mostrar fotos de lo que el viajero marcó y de lo que Kutti agrega
  const catalogo = useMemo(() => {
    const m = new Map<string, FichaVitrina>();
    for (const f of [...(vitrina?.alojamientos ?? []), ...(vitrina?.actividades ?? [])]) m.set(f.servicio_id, f);
    return m;
  }, [vitrina]);
  const enPantalla = useMemo(() => {
    const ids = [...(plan?.items.map((i) => i.servicio_id) ?? []), ...favoritos];
    return [...new Set(ids)].map((id) => catalogo.get(id)).filter((f): f is FichaVitrina => !!f?.fotos.length);
  }, [plan, favoritos, catalogo]);

  const agregar = (m: Mensaje) => setMensajes((ms) => [...ms, m]);

  // Un segmento de voz se actualiza en su lugar: así "sí" no aparece tres veces y la frase no se corta
  const ponerTranscripcion = (de: Mensaje['de'], texto: string, clave: string) =>
    setMensajes((ms) => {
      const id = `voz-${clave}`;
      const i = ms.findIndex((m) => m.id === id);
      if (i === -1) return [...ms, { id, de, texto }];
      const copia = ms.slice();
      copia[i] = { ...copia[i], texto };
      return copia;
    });

  // Si la tarjeta no se puede leer, se avisa una sola vez (antes el error se tragaba en silencio)
  const avisoPlanMostrado = useRef(false);

  const refrescarPlan = useCallback(async (id: string) => {
    try {
      setPlan(await kuttiwana.verPlan(id));
      avisoPlanMostrado.current = false;
    } catch (e) {
      if (!avisoPlanMostrado.current) {
        avisoPlanMostrado.current = true;
        agregar(nuevo('sistema', `No pude actualizar tu plan: ${(e as Error).message}`));
      }
    }
  }, []);

  const iniciar = useCallback(async () => {
    const falta = configuracionFaltante();
    if (falta) return agregar(nuevo('sistema', falta));
    setPensando(true);
    try {
      const c = await agente.iniciar(destino.id, favoritos);
      setConversacionId(c.conversacion_id);
      setPlanId(c.plan_id);
      planIdActual.current = c.plan_id;
      agregar(nuevo('kutti', c.saludo));
      await refrescarPlan(c.plan_id);
    } catch (e) {
      agregar(nuevo('sistema', (e as Error).message));
    } finally {
      setPensando(false);
    }
  }, [refrescarPlan, destino.id, favoritos]);

  useEffect(() => {
    iniciar();
  }, [iniciar]);

  const enviar = async () => {
    const t = texto.trim();
    if (!t || !conversacionId || pensando) return;
    setTexto('');
    agregar(nuevo('viajero', t));
    setPensando(true);
    try {
      const r = await agente.enviar(conversacionId, t);
      agregar(nuevo('kutti', r.respuesta));
      await refrescarPlan(r.plan_id);
    } catch (e) {
      agregar(nuevo('sistema', (e as Error).message));
    } finally {
      setPensando(false);
    }
  };

  const hablar = async () => {
    if (!conversacionId || llamada) return;
    if (!vozDisponible) {
      return agregar(
        nuevo(
          'sistema',
          'La voz funciona en la app Kuttiwana compilada con EAS, no en Expo Go. Aquí puedes escribirle a Kutti.',
        ),
      );
    }
    try {
      const acceso = await agente.voz(conversacionId);
      const l = await llamarAKutti(acceso, {
        alCambiarElPlan: () => planIdActual.current && refrescarPlan(planIdActual.current),
        alCambiarEstado: (estado) => {
          setEstadoKutti(estado);
          // Red de seguridad: cada vez que Kutti termina de hablar se relee el plan, por si se
          // perdió el aviso del canal de datos.
          if (estado === 'escuchando' && planIdActual.current) refrescarPlan(planIdActual.current);
        },
        alTranscribir: (de, t, clave) => ponerTranscripcion(de, t, clave),
        alTerminar: () => {
          setLlamada(null);
          setSilenciado(false);
          if (planIdActual.current) refrescarPlan(planIdActual.current);
        },
      });
      setLlamada(l);
    } catch (e) {
      setEstadoKutti('desconectado');
      agregar(nuevo('sistema', (e as Error).message));
    }
  };

  // Si el viajero eligió "Hablar con Kutti", la llamada arranca sola apenas existe la conversación
  const vozIniciada = useRef(false);
  useEffect(() => {
    if (conVoz && conversacionId && !vozIniciada.current) {
      vozIniciada.current = true;
      hablar();
    }
  }, [conVoz, conversacionId]);

  const alternarSilencio = async () => {
    if (!llamada) return;
    await llamada.silenciar(!silenciado);
    setSilenciado(!silenciado);
  };

  const confirmar = async () => {
    if (!planId) return;
    setConfirmando(true);
    try {
      setPlan(await kuttiwana.confirmar(planId));
      agregar(nuevo('sistema', '✓ Confirmaste tu plan. ¡Buen viaje!'));
    } catch (e) {
      agregar(nuevo('sistema', (e as Error).message));
      await refrescarPlan(planId);
    } finally {
      setConfirmando(false);
    }
  };

  // Al salir de la conversación se cuelga la llamada para no dejar a Kutti escuchando
  const volver = useCallback(async () => {
    if (llamada) await llamada.colgar().catch(() => undefined);
    onVolver();
  }, [llamada, onVolver]);

  // Botón "atrás" de Android: vuelve a los destinos en lugar de cerrar la app
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      volver();
      return true;
    });
    return () => sub.remove();
  }, [volver]);

  return (
    <SafeAreaView style={estilos.pantalla} edges={['bottom']}>
      <StatusBar style="light" />
      <SafeAreaView edges={['top']} style={estilos.franja}>
      <View style={[estilos.encabezado, { flexDirection: 'row', alignItems: 'center', gap: 12 }]}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Volver a destinos"
          onPress={volver}
          hitSlop={12}
        >
          <View style={estilos.botonVolver}>
            <Text style={estilos.volver}>←</Text>
          </View>
        </Pressable>
        <View>
          <Text style={estilos.marca}>{destino.nombre}</Text>
          <Text style={estilos.subtituloMarca}>Kutti, tu asesor de viajes</Text>
        </View>
      </View>
      </SafeAreaView>

      {enPantalla.length > 0 && (
        <View style={estilos.tira}>
          <FlatList
            horizontal
            data={enPantalla}
            keyExtractor={(f) => f.servicio_id}
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={{ paddingHorizontal: 12, gap: 8 }}
            renderItem={({ item }) => {
              const enPlan = plan?.items.some((i) => i.servicio_id === item.servicio_id);
              return (
                <Pressable accessibilityRole="button" onPress={() => setDetalle(item)} style={estilos.miniatura}>
                  <Image source={{ uri: item.fotos[0].url }} style={estilos.fotoMiniatura} />
                  <Text style={estilos.nombreMiniatura} numberOfLines={1}>
                    {enPlan ? '✓ ' : '♥ '}
                    {item.nombre}
                  </Text>
                </Pressable>
              );
            }}
          />
        </View>
      )}

      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <FlatList
          ref={lista}
          data={mensajes}
          keyExtractor={(m) => m.id}
          contentContainerStyle={estilos.lista}
          onContentSizeChange={() => lista.current?.scrollToEnd({ animated: true })}
          ListFooterComponent={pensando ? <ActivityIndicator style={{ margin: 12 }} color={colores.primario} /> : undefined}
          renderItem={({ item }) => (
            <View
              style={[
                estilos.burbuja,
                item.de === 'viajero' && estilos.burbujaViajero,
                item.de === 'sistema' && estilos.burbujaSistema,
              ]}
            >
              <Text style={[estilos.textoBurbuja, item.de === 'viajero' && { color: '#fff' }]}>{item.texto}</Text>
            </View>
          )}
        />

        {llamada && (
          <View style={estilos.llamada}>
            <Text style={estilos.textoLlamada}>
              🎙 Kutti está {estadoKutti === 'desconectado' ? 'conectando' : estadoKutti}
              {silenciado ? ' · micrófono silenciado' : ''}
            </Text>
            <View style={{ flexDirection: 'row', gap: 8 }}>
              <Pressable accessibilityRole="button" onPress={alternarSilencio} style={estilos.botonLlamada}>
                <Text style={estilos.textoBotonLlamada}>{silenciado ? 'Activar mic' : 'Silenciar'}</Text>
              </Pressable>
              <Pressable accessibilityRole="button" onPress={() => llamada.colgar()} style={[estilos.botonLlamada, estilos.colgar]}>
                <Text style={[estilos.textoBotonLlamada, { color: '#fff' }]}>Colgar</Text>
              </Pressable>
            </View>
          </View>
        )}

        <TarjetaPlan plan={plan} confirmando={confirmando} onConfirmar={confirmar} catalogo={catalogo} />

        <View style={estilos.barra}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Hablar con Kutti"
            onPress={hablar}
            disabled={!conversacionId || !!llamada}
            style={[estilos.microfono, (!conversacionId || !!llamada) && { opacity: 0.4 }]}
          >
            <Text style={{ fontSize: 20 }}>🎙</Text>
          </Pressable>
          <TextInput
            style={estilos.entrada}
            value={texto}
            onChangeText={setTexto}
            placeholder="Escríbele a Kutti…"
            placeholderTextColor={colores.suave}
            onSubmitEditing={enviar}
            returnKeyType="send"
            editable={!!conversacionId}
            maxLength={2000}
          />
          <Pressable
            accessibilityRole="button"
            onPress={enviar}
            disabled={!texto.trim() || pensando || !conversacionId}
            style={[estilos.enviar, (!texto.trim() || pensando) && { opacity: 0.4 }]}
          >
            <Text style={estilos.textoEnviar}>Enviar</Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
      <DetalleServicio ficha={detalle} elegido={false} onCerrar={() => setDetalle(null)} />
    </SafeAreaView>
  );
}

function Bienvenida({ onElegir }: { onElegir: (d: Destino) => void }) {
  return (
    <SafeAreaView style={estilos.pantalla} edges={['bottom']}>
      <StatusBar style="light" />
      <SafeAreaView edges={['top']} style={estilos.franja}>
      <View style={estilos.encabezado}>
        <Text style={estilos.marca}>
          Kutti<Text style={estilos.marcaAcento}>wana</Text>
        </Text>
        <Text style={estilos.subtituloMarca}>Planes por Colombia con tu asesor Kutti</Text>
      </View>
      </SafeAreaView>
      <Inicio onElegir={onElegir} />
    </SafeAreaView>
  );
}

function Encabezado({ titulo, subtitulo, onVolver }: { titulo: string; subtitulo: string; onVolver: () => void }) {
  return (
    <SafeAreaView edges={['top']} style={estilos.franja}>
      <View style={[estilos.encabezado, { flexDirection: 'row', alignItems: 'center', gap: 12 }]}>
        <Pressable accessibilityRole="button" accessibilityLabel="Volver" onPress={onVolver} hitSlop={12}>
          <View style={estilos.botonVolver}>
            <Text style={estilos.volver}>←</Text>
          </View>
        </Pressable>
        <View>
          <Text style={estilos.marca}>{titulo}</Text>
          <Text style={estilos.subtituloMarca}>{subtitulo}</Text>
        </View>
      </View>
    </SafeAreaView>
  );
}

function VitrinaDelDestino({
  destino,
  favoritos,
  onVolver,
  onHablar,
}: {
  destino: Destino;
  favoritos: string[];
  onVolver: () => void;
  onHablar: (favoritos: string[], vitrina: Vitrina | null, conVoz: boolean) => void;
}) {
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      onVolver();
      return true;
    });
    return () => sub.remove();
  }, [onVolver]);
  return (
    <SafeAreaView style={estilos.pantalla} edges={['bottom']}>
      <StatusBar style="light" />
      <Encabezado titulo={destino.nombre} subtitulo={destino.region} onVolver={onVolver} />
      <PantallaDestino destino={destino} favoritosIniciales={favoritos} onHablar={onHablar} />
    </SafeAreaView>
  );
}

type Pantalla =
  | { tipo: 'inicio' }
  | { tipo: 'destino'; destino: Destino; favoritos: string[] }
  | { tipo: 'conversacion'; destino: Destino; favoritos: string[]; vitrina: Vitrina | null; conVoz: boolean };

export default function App() {
  // Navegación mínima con estado: tres pantallas no justifican una librería nativa nueva,
  // que además obligaría a recompilar la app con EAS.
  const [pantalla, setPantalla] = useState<Pantalla>({ tipo: 'inicio' });
  const alInicio = useCallback(() => setPantalla({ tipo: 'inicio' }), []);

  return (
    <SafeAreaProvider>
      {pantalla.tipo === 'inicio' && <Bienvenida onElegir={(destino) => setPantalla({ tipo: 'destino', destino, favoritos: [] })} />}
      {pantalla.tipo === 'destino' && (
        <VitrinaDelDestino
          destino={pantalla.destino}
          favoritos={pantalla.favoritos}
          onVolver={alInicio}
          onHablar={(favoritos, vitrina, conVoz) =>
            setPantalla({ tipo: 'conversacion', destino: pantalla.destino, favoritos, vitrina, conVoz })
          }
        />
      )}
      {pantalla.tipo === 'conversacion' && (
        <Conversacion
          destino={pantalla.destino}
          favoritos={pantalla.favoritos}
          vitrina={pantalla.vitrina}
          conVoz={pantalla.conVoz}
          onVolver={() => setPantalla({ tipo: 'destino', destino: pantalla.destino, favoritos: pantalla.favoritos })}
        />
      )}
    </SafeAreaProvider>
  );
}

const estilos = StyleSheet.create({
  pantalla: { flex: 1, backgroundColor: colores.fondo },
  franja: { backgroundColor: colores.primario },
  tira: { paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: colores.borde },
  miniatura: { width: 120, gap: 4 },
  fotoMiniatura: { width: 120, height: 78, borderRadius: 10 },
  nombreMiniatura: { fontSize: 12, color: colores.texto, fontWeight: '600' },
  encabezado: { paddingHorizontal: 16, paddingVertical: 12, backgroundColor: colores.primario },
  marca: { fontSize: 26, fontWeight: '900', color: '#fff', letterSpacing: 0.3 },
  marcaAcento: { color: colores.sol },
  subtituloMarca: { color: colores.textoSobrePrimario },
  subtitulo: { color: colores.suave },
  volver: { fontSize: 22, lineHeight: 24, color: '#fff', fontWeight: '700' },
  botonVolver: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: 'rgba(255,255,255,0.18)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  lista: { padding: 12, gap: 8 },
  burbuja: {
    alignSelf: 'flex-start',
    maxWidth: '85%',
    backgroundColor: colores.burbujaKutti,
    borderRadius: 16,
    padding: 12,
    borderWidth: 1,
    borderColor: colores.borde,
  },
  burbujaViajero: { alignSelf: 'flex-end', backgroundColor: colores.burbujaViajero, borderColor: colores.burbujaViajero },
  burbujaSistema: { alignSelf: 'center', backgroundColor: '#FEF3C7', borderColor: '#FDE68A' },
  textoBurbuja: { color: colores.texto, fontSize: 15, lineHeight: 21 },
  barra: { flexDirection: 'row', gap: 8, padding: 12, borderTopWidth: 1, borderTopColor: colores.borde },
  entrada: {
    flex: 1,
    backgroundColor: '#fff',
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: colores.borde,
    color: colores.texto,
  },
  enviar: { backgroundColor: colores.primario, borderRadius: 12, paddingHorizontal: 16, justifyContent: 'center' },
  textoEnviar: { color: '#fff', fontWeight: '700' },
  microfono: {
    width: 44,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#fff',
    borderWidth: 1,
    borderColor: colores.borde,
  },
  llamada: {
    marginHorizontal: 12,
    marginTop: 8,
    padding: 12,
    borderRadius: 14,
    backgroundColor: colores.primarioClaro,
    gap: 8,
  },
  textoLlamada: { color: colores.texto, fontWeight: '600' },
  botonLlamada: { paddingHorizontal: 14, paddingVertical: 8, borderRadius: 10, backgroundColor: '#fff' },
  colgar: { backgroundColor: colores.error },
  textoBotonLlamada: { fontWeight: '700', color: colores.texto },
});
