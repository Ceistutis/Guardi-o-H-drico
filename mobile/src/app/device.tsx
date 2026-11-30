import { useEffect, useState } from 'react';
import { StyleSheet, Switch, Text, TextInput, View } from 'react-native';

import { Botao, Cabecalho, Linha, MONO, Nota, Secao, Tela, hora, humano, useColors } from '@/components/gh';
import { ESP_URL, sendCommand, useTelemetry } from '@/hooks/use-telemetry';

function Campo({ rotulo, valor, onChange }: { rotulo: string; valor: string; onChange: (v: string) => void }) {
  const c = useColors();
  return (
    <View style={[styles.campo, { borderColor: c.border }]}>
      <Text style={[styles.rotulo, { color: c.text }]}>{rotulo}</Text>
      <TextInput value={valor} onChangeText={onChange} keyboardType="decimal-pad"
        style={[styles.input, { color: c.text, borderColor: c.border, backgroundColor: c.background }]} />
    </View>
  );
}

export default function ParametrosScreen() {
  const d = useTelemetry();
  const c = useColors();
  const [aviso, setAviso] = useState('');
  const [form, setForm] = useState<Record<string, string> | null>(null);
  const [auto, setAuto] = useState(true);
  const fora = !d.online;
  const err = d.flowError;

  // Preenche o formulário uma vez, com os valores salvos no ESP32.
  useEffect(() => {
    if (form || !d.online) return;
    setForm({
      vazaoMax: String(d.cfg.vazaoMax), limiteVazao: String(d.cfg.limiteVazao),
      tempoMax: String(d.cfg.tempoMax), limiteConsumo: String(d.cfg.limiteConsumo),
    });
    setAuto(d.cfg.autoFechar);
  }, [d.online, d.cfg, form]);

  const enviar = async (path: string, params?: Record<string, string>) => {
    const r = await sendCommand(path, params);
    setAviso(humano(r.msg));
  };
  const f = form ?? { vazaoMax: '', limiteVazao: '', tempoMax: '', limiteConsumo: '' };
  const muda = (k: string) => (v: string) => setForm({ ...f, [k]: v.replace(',', '.') });
  const invalido = Object.values(f).some((v) => v.trim() === '' || !Number.isFinite(Number(v)));
  const painel = { borderColor: c.border, backgroundColor: c.backgroundElement };

  return (
    <Tela>
      <Cabecalho device={d} titulo="Parâmetros" />

      <Secao>PROTEÇÃO · SALVOS NA FLASH DO ESP32</Secao>
      <View style={[styles.painel, painel]}>
        <Campo rotulo="Vazão máxima do circuito (L/min)" valor={f.vazaoMax} onChange={muda('vazaoMax')} />
        <Campo rotulo="Limiar de fluxo (L/min)" valor={f.limiteVazao} onChange={muda('limiteVazao')} />
        <Campo rotulo="Tempo máximo de fluxo contínuo (s)" valor={f.tempoMax} onChange={muda('tempoMax')} />
        <Campo rotulo="Alerta de consumo da sessão (L)" valor={f.limiteConsumo} onChange={muda('limiteConsumo')} />
        <View style={[styles.campo, { borderColor: c.border, borderBottomWidth: 0 }]}>
          <Text style={[styles.rotulo, { color: c.text }]}>Fechar a válvula por fluxo contínuo</Text>
          <Switch value={auto} onValueChange={setAuto} />
        </View>
      </View>
      <Botao principal texto="Salvar parâmetros" desativado={fora || !form || invalido}
        onPress={() => enviar('config', { ...f, autoFechar: auto ? '1' : '0' })} />
      {!!form && invalido && <Nota>Preencha todos os campos com números (use ponto ou vírgula).</Nota>}

      <Secao>MANUTENÇÃO</Secao>
      <Linha>
        <Botao texto={d.pumpOn ? 'Desligar bomba' : 'Ligar bomba'}
          onPress={() => enviar('bomba', { acao: d.pumpOn ? 'desligar' : 'ligar' })}
          desativado={fora || !d.armed || err || (!d.pumpOn && (d.alarm || d.lowLevel || d.needsRearm))} />
        <Botao texto="Zerar volume da sessão" onPress={() => enviar('zerar')} desativado={fora || err} />
      </Linha>

      {d.simulated && (
        <>
          <Secao>SIMULAÇÃO DE SENSORES · MODO_SIMULACAO 1</Secao>
          <Linha>
            <Botao texto={d.sim.torneira ? 'Fechar torneira' : 'Abrir torneira'}
              onPress={() => enviar('sim', { acao: 'torneira' })} desativado={fora || err} />
            <Botao texto={d.sim.vazamento ? 'Parar vazamento' : 'Simular vazamento'}
              onPress={() => enviar('sim', { acao: 'vazamento' })} desativado={fora || err} />
            <Botao texto="Secar sensor de piso" onPress={() => enviar('sim', { acao: 'secar' })} desativado={fora} />
            <Botao texto={d.lowLevel ? 'Encher reservatório' : 'Esvaziar reservatório'}
              onPress={() => enviar('sim', { acao: 'nivel' })} desativado={fora || err} />
            <Botao texto="Simular sobrevazão" onPress={() => enviar('sim', { acao: 'sobrevazao' })} desativado={fora || err} />
          </Linha>
        </>
      )}
      {!!aviso && <Nota>{aviso}</Nota>}

      <Secao>DISPOSITIVO</Secao>
      <View style={[styles.painel, painel]}>
        {[
          ['Endereço', ESP_URL],
          ['Identificação', d.id],
          ['Firmware', `${d.firmware || '—'} · ${d.simulated ? 'modo simulação' : 'sensores reais'}`],
          ['Ligado há', d.online ? `${Math.floor(d.uptimeS / 60)} min` : '—'],
          ['Última leitura', d.lastSeen ? hora(d.lastSeen) : 'nenhuma'],
        ].map(([k, v], i, a) => (
          <View key={k} style={[styles.campo, { borderColor: c.border, borderBottomWidth: i === a.length - 1 ? 0 : 1 }]}>
            <Text style={[styles.rotulo, { color: c.textSecondary }]}>{k}</Text>
            <Text style={[styles.mono, { color: c.text }]}>{v}</Text>
          </View>
        ))}
      </View>
    </Tela>
  );
}

const styles = StyleSheet.create({
  painel: { borderWidth: 1, borderRadius: 8, paddingHorizontal: 12 },
  campo: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12, paddingVertical: 10, borderBottomWidth: 1 },
  rotulo: { flex: 1, fontSize: 14, lineHeight: 20 },
  input: { width: 84, borderWidth: 1, borderRadius: 6, paddingHorizontal: 8, paddingVertical: 6, fontSize: 14, fontFamily: MONO, textAlign: 'right' },
  mono: { fontFamily: MONO, fontSize: 13 },
});
