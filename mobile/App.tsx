/**
 * Kuttiwana · app del viajero (paso 1: chat de texto con Kutti, plan y confirmación).
 * La voz llega en el paso 2, con una development build (LiveKit necesita WebRTC, que Expo Go no trae).
 */
import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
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
import { TarjetaPlan } from './src/TarjetaPlan';
import { colores } from './src/tema';

type Mensaje = { id: string; de: 'kutti' | 'viajero' | 'sistema'; texto: string };

let contador = 0;
const nuevo = (de: Mensaje['de'], texto: string): Mensaje => ({ id: String(contador++), de, texto });

function Conversacion() {
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [conversacionId, setConversacionId] = useState<string | null>(null);
  const [planId, setPlanId] = useState<string | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [texto, setTexto] = useState('');
  const [pensando, setPensando] = useState(false);
  const [confirmando, setConfirmando] = useState(false);
  const lista = useRef<FlatList<Mensaje>>(null);

  const agregar = (m: Mensaje) => setMensajes((ms) => [...ms, m]);

  const refrescarPlan = useCallback(async (id: string) => {
    try {
      setPlan(await kuttiwana.verPlan(id));
    } catch {
      /* la tarjeta se actualizará en el siguiente turno */
    }
  }, []);

  const iniciar = useCallback(async () => {
    const falta = configuracionFaltante();
    if (falta) return agregar(nuevo('sistema', falta));
    setPensando(true);
    try {
      const c = await agente.iniciar();
      setConversacionId(c.conversacion_id);
      setPlanId(c.plan_id);
      agregar(nuevo('kutti', c.saludo));
      await refrescarPlan(c.plan_id);
    } catch (e) {
      agregar(nuevo('sistema', (e as Error).message));
    } finally {
      setPensando(false);
    }
  }, [refrescarPlan]);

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

  return (
    <SafeAreaView style={estilos.pantalla} edges={['top', 'bottom']}>
      <StatusBar style="dark" />
      <View style={estilos.encabezado}>
        <Text style={estilos.marca}>Kuttiwana</Text>
        <Text style={estilos.subtitulo}>Kutti, tu asesor de viajes</Text>
      </View>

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

        <TarjetaPlan plan={plan} confirmando={confirmando} onConfirmar={confirmar} />

        <View style={estilos.barra}>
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

export default function App() {
  return (
    <SafeAreaProvider>
      <Conversacion />
    </SafeAreaProvider>
  );
}

const estilos = StyleSheet.create({
  pantalla: { flex: 1, backgroundColor: colores.fondo },
  encabezado: { paddingHorizontal: 16, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colores.borde },
  marca: { fontSize: 22, fontWeight: '800', color: colores.primario },
  subtitulo: { color: colores.suave },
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
});
