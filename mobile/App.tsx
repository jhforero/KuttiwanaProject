/**
 * Kuttiwana · app del viajero: Kutti por texto y por voz, la tarjeta del plan y la confirmación.
 * La voz solo funciona en la development build (LiveKit necesita WebRTC, que Expo Go no trae);
 * en Expo Go la app sigue funcionando por texto.
 */
import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  BackHandler,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { agente, kuttiwana, Plan } from './src/api';
import { configuracionFaltante } from './src/config';
import { Destino } from './src/destinos';
import { Inicio } from './src/Inicio';
import { TarjetaPlan } from './src/TarjetaPlan';
import { EstadoKutti, LlamadaVoz, llamarAKutti, vozDisponible } from './src/voz';
import { colores } from './src/tema';

type Mensaje = { id: string; de: 'kutti' | 'viajero' | 'sistema'; texto: string };

let contador = 0;
const nuevo = (de: Mensaje['de'], texto: string): Mensaje => ({ id: String(contador++), de, texto });

function Conversacion({ destino, onVolver }: { destino: Destino; onVolver: () => void }) {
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
      const c = await agente.iniciar(destino.id);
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
  }, [refrescarPlan, destino.id]);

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
          <Text style={estilos.volver}>‹</Text>
        </Pressable>
        <View>
          <Text style={estilos.marca}>{destino.nombre}</Text>
          <Text style={estilos.subtituloMarca}>Kutti, tu asesor de viajes</Text>
        </View>
      </View>
      </SafeAreaView>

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

        <TarjetaPlan plan={plan} confirmando={confirmando} onConfirmar={confirmar} />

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

export default function App() {
  // Navegación mínima con estado: dos pantallas no justifican una librería nativa nueva,
  // que además obligaría a recompilar la app con EAS.
  const [destino, setDestino] = useState<Destino | null>(null);
  return (
    <SafeAreaProvider>
      {destino ? (
        <Conversacion key={destino.id} destino={destino} onVolver={() => setDestino(null)} />
      ) : (
        <Bienvenida onElegir={setDestino} />
      )}
    </SafeAreaProvider>
  );
}

const estilos = StyleSheet.create({
  pantalla: { flex: 1, backgroundColor: colores.fondo },
  franja: { backgroundColor: colores.primario },
  encabezado: { paddingHorizontal: 16, paddingVertical: 12, backgroundColor: colores.primario },
  marca: { fontSize: 26, fontWeight: '900', color: '#fff', letterSpacing: 0.3 },
  marcaAcento: { color: colores.sol },
  subtituloMarca: { color: '#D7F0EE' },
  subtitulo: { color: colores.suave },
  volver: { fontSize: 34, lineHeight: 36, color: '#fff', fontWeight: '600' },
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
    backgroundColor: '#E0F2F1',
    gap: 8,
  },
  textoLlamada: { color: colores.texto, fontWeight: '600' },
  botonLlamada: { paddingHorizontal: 14, paddingVertical: 8, borderRadius: 10, backgroundColor: '#fff' },
  colgar: { backgroundColor: colores.error },
  textoBotonLlamada: { fontWeight: '700', color: colores.texto },
});
