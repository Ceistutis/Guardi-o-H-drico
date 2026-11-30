import { StyleSheet, Text, View } from 'react-native';

import {
  Cabecalho, Estado, MONO, Nota, Secao, Tela, hora, horaEvento, humano, tipoEvento, useColors, useCor,
} from '@/components/gh';
import { useTelemetry } from '@/hooks/use-telemetry';

export default function EventosScreen() {
  const d = useTelemetry();
  const c = useColors();
  const COR = useCor();
  return (
    <Tela>
      <Cabecalho device={d} titulo="Registro de eventos" />
      <Estado device={d} />
      <Secao>HISTÓRICO DESDE QUE O APP ABRIU · MAIS RECENTE PRIMEIRO</Secao>
      {d.events.length === 0 ? (
        <Nota>Nenhum evento registrado.</Nota>
      ) : (
        <View style={[styles.tabela, { borderColor: c.border, backgroundColor: c.backgroundElement }]}>
          {d.events.map((e) => {
            const [tom, tipo] = tipoEvento(e.message);
            return (
              <View key={e.id} style={[styles.linha, { borderColor: c.border }]}>
                <View style={styles.cab}>
                  <Text style={[styles.hora, { color: c.text }]}>{hora(horaEvento(d, e.uptimeS))}</Text>
                  <View style={[styles.ponto, { backgroundColor: COR[tom] }]} />
                  <Text style={[styles.tipo, { color: c.textSecondary }]}>{tipo}</Text>
                </View>
                <Text style={[styles.texto, { color: c.text }]}>{humano(e.message)}</Text>
              </View>
            );
          })}
        </View>
      )}
    </Tela>
  );
}

const styles = StyleSheet.create({
  tabela: { borderWidth: 1, borderRadius: 8, overflow: 'hidden' },
  linha: { paddingHorizontal: 12, paddingVertical: 10, borderBottomWidth: 1 },
  cab: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  hora: { fontFamily: MONO, fontSize: 12 },
  ponto: { width: 8, height: 8, borderRadius: 4, marginLeft: 4 },
  tipo: { fontSize: 10, fontWeight: '700', letterSpacing: 0.8 },
  texto: { fontSize: 14, lineHeight: 20, marginTop: 4 },
});
