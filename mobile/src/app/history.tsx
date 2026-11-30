import { StyleSheet, Text, View } from 'react-native';

import { Cabecalho, Grade, Grafico, Instrumento, MONO, Nota, Secao, Tela, hora, num, useColors } from '@/components/gh';
import { useTelemetry } from '@/hooks/use-telemetry';

export default function ConsumoScreen() {
  const d = useTelemetry();
  const c = useColors();
  const leituras = d.history;
  const media = leituras.length ? leituras.reduce((s, r) => s + r.flow, 0) / leituras.length : 0;
  const pico = Math.max(0, ...leituras.map((r) => r.flow));

  return (
    <Tela>
      <Cabecalho device={d} titulo="Consumo" />
      <Grade>
        <Instrumento rotulo="VOLUME DA SESSÃO" valor={num(d.sessionVolume)} unidade="L"
          detalhe={`alerta em ${num(d.cfg.limiteConsumo, 0)} L`} barra={d.sessionVolume / d.cfg.limiteConsumo} />
        <Instrumento rotulo="VAZÃO ATUAL" valor={num(d.flowRate)} unidade="L/min" />
        <Instrumento rotulo="MÉDIA · 10 min" valor={num(media)} unidade="L/min" detalhe={`${leituras.length} amostras`} />
        <Instrumento rotulo="PICO · 10 min" valor={num(pico)} unidade="L/min"
          detalhe={`máx. do circuito ${num(d.cfg.vazaoMax, 1)} L/min`} barra={pico / d.cfg.vazaoMax} />
      </Grade>

      <Secao>VAZÃO · ÚLTIMOS 10 min · AMOSTRA A CADA 10 s</Secao>
      <Grafico valores={leituras.map((r) => r.flow).reverse()} limiar={d.cfg.limiteVazao} />

      <Secao>AMOSTRAS</Secao>
      {leituras.length === 0 ? <Nota>As amostras aparecem a cada 10 segundos.</Nota> : (
        <View style={[styles.tabela, { borderColor: c.border, backgroundColor: c.backgroundElement }]}>
          <View style={[styles.linha, { borderColor: c.border }]}>
            {['HORA', 'VAZÃO L/min', 'VOLUME L'].map((t) => (
              <Text key={t} style={[styles.th, { color: c.textSecondary }]}>{t}</Text>
            ))}
          </View>
          {leituras.slice(0, 20).map((r) => (
            <View key={r.at} style={[styles.linha, { borderColor: c.border }]}>
              <Text style={[styles.td, { color: c.text }]}>{hora(r.at)}</Text>
              <Text style={[styles.td, { color: c.text }]}>{num(r.flow)}</Text>
              <Text style={[styles.td, { color: c.text }]}>{num(r.volume)}</Text>
            </View>
          ))}
        </View>
      )}
      <Nota>O consumo diário fica gravado no painel do computador (SQLite).</Nota>
    </Tela>
  );
}

const styles = StyleSheet.create({
  tabela: { borderWidth: 1, borderRadius: 8, overflow: 'hidden' },
  linha: { flexDirection: 'row', paddingHorizontal: 12, paddingVertical: 8, borderBottomWidth: 1 },
  th: { flex: 1, fontSize: 10, fontWeight: '700', letterSpacing: 0.8 },
  td: { flex: 1, fontFamily: MONO, fontSize: 13 },
});
