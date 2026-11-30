// Peças visuais do Guardião: painel de instrumentação, igual ao painel Python e à página do ESP32.
import { ReactNode } from 'react';
import { Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Colors } from '@/constants/theme';
import { Device } from '@/hooks/use-telemetry';
import { definirTema, useTema } from '@/hooks/use-tema';

export function useColors() {
  return Colors[useTema() === 'escuro' ? 'dark' : 'light'];
}

export const MONO = Platform.select({ ios: 'Menlo', android: 'monospace', default: 'ui-monospace, Consolas, monospace' });
export const num = (v: number, casas = 2) => v.toFixed(casas).replace('.', ',');
export const hora = (ms: number, seg = true) =>
  new Date(ms).toLocaleTimeString('pt-BR', seg ? { hour: '2-digit', minute: '2-digit', second: '2-digit' }
    : { hour: '2-digit', minute: '2-digit' });

export type Tom = 'ok' | 'info' | 'warn' | 'bad' | 'off';
const COR_CLARO: Record<Tom, string> = {
  ok: '#15803D', info: '#1D4ED8', warn: '#B45309', bad: '#B91C1C', off: '#94A3B8',
};
const COR_ESCURO: Record<Tom, string> = {
  ok: '#22C55E', info: '#60A5FA', warn: '#F59E0B', bad: '#F87171', off: '#64748B',
};
/** Cores de estado (verde/azul/âmbar/vermelho) ajustadas ao tema atual. */
export function useCor() {
  return useTema() === 'escuro' ? COR_ESCURO : COR_CLARO;
}

// ---------------------------------------------------------------- textos

// Mensagens do firmware (curtas, sem acento) → frases em primeira pessoa.
const FRASES: [string, string][] = [
  ['Sistema iniciado - desarmado', 'Fui ligado. Estou desarmado, aguardando você armar o sistema.'],
  ['Sistema armado', 'Sistema armado. Válvula aberta e proteções ativas.'],
  ['Sistema desarmado', 'Sistema desarmado. Fechei a válvula e desliguei a bomba.'],
  ['Arme o sistema primeiro', 'O sistema está desarmado. Arme antes de enviar comandos.'],
  ['Sistema iniciado - nivel baixo', 'Fui ligado com o reservatório em nível baixo; a bomba ficou desligada.'],
  ['Sistema iniciado', 'Fui ligado. Válvula aberta e bomba em funcionamento.'],
  ['VAZAMENTO: Agua detectada', 'Detectei água no sensor de piso. Fechei a válvula e desliguei a bomba.'],
  ['VAZAMENTO: Fluxo continuo', 'O fluxo ficou contínuo além do tempo limite. Fechei a válvula por segurança.'],
  ['ERRO: Vazao', 'A vazão passou do máximo do circuito. Desliguei tudo.'],
  ['Valvula aberta', 'Válvula aberta por comando do painel.'],
  ['Valvula fechada', 'Válvula fechada por comando do painel.'],
  ['Bomba ligada', 'Bomba ligada por comando do painel.'],
  ['Bomba desligada', 'Bomba desligada por comando do painel.'],
  ['Nivel baixo', 'O reservatório chegou ao nível baixo. Desliguei a bomba.'],
  ['Reservatorio normalizado', 'O reservatório voltou ao nível normal. Aguardo o rearme para religar a bomba.'],
  ['Reservatorio ainda baixo', 'O reservatório ainda está baixo; aguarde encher para rearmar.'],
  ['Consumo passou', 'O consumo da sessão passou do limite configurado.'],
  ['Consumo zerado', 'Contador de volume zerado.'],
  ['Sistema rearmado', 'Sistema rearmado. Válvula reaberta.'],
  ['Configuracao salva', 'Parâmetros salvos.'],
  ['Configuracao alterada', 'Parâmetros de proteção atualizados.'],
  ['Rearme o sistema primeiro', 'A abertura está bloqueada até o sistema ser rearmado.'],
  ['Seque o sensor', 'O sensor de piso ainda está molhado; seque antes de rearmar.'],
  ['Sem resposta', 'Sem resposta do ESP32; o comando não foi confirmado.'],
];

export function humano(msg: string) {
  return FRASES.find(([inicio]) => msg.startsWith(inicio))?.[1] ?? msg;
}

export function tipoEvento(msg: string): [Tom, string] {
  if (msg.startsWith('ERRO')) return ['bad', 'PROTEÇÃO'];
  if (msg.startsWith('VAZAMENTO')) return ['bad', 'VAZAMENTO'];
  if (msg.startsWith('Nivel baixo')) return ['warn', 'PROTEÇÃO'];
  if (msg.startsWith('Consumo passou')) return ['warn', 'CONSUMO'];
  return ['off', 'COMANDO'];
}

/** Hora de relógio de um evento, a partir do tempo de ligado do ESP32. */
export function horaEvento(d: Device, uptimeEvento: number) {
  const base = d.lastSeen ?? Date.now();
  return base - (d.uptimeS - uptimeEvento) * 1000;
}

function inicioDo(d: Device, prefixo: string) {
  const e = d.events.find((ev) => ev.message.startsWith(prefixo)); // lista vem do mais novo para o mais antigo
  return e ? hora(horaEvento(d, e.uptimeS), false) : 'há pouco';
}

export function estado(d: Device): [Tom, string, string] {
  if (!d.online) return ['off', 'SEM COMUNICAÇÃO',
    `Não recebo leituras${d.lastSeen ? ' desde ' + hora(d.lastSeen, false) : ''}. Verifique a alimentação do ESP32 e o Wi-Fi.`];
  if (!d.armed) return ['off', 'DESARMADO',
    'Estou desarmado: válvula fechada e bomba desligada. Arme o sistema para eu começar a monitorar e proteger a instalação.'];
  if (d.flowError) return ['bad', 'FALHA · SOBREVAZÃO',
    `Às ${inicioDo(d, 'ERRO')} a vazão passou do máximo do circuito (${num(d.flowMax, 1)} L/min). Desliguei válvula e bomba e bloqueei os comandos. Rearme quando a instalação estiver segura.`];
  if (d.alarm) {
    const c = humano('VAZAMENTO: ' + d.alarmCause).replace(/\.$/, '');
    return ['bad', 'ALERTA · VAZAMENTO',
      `Às ${inicioDo(d, 'VAZAMENTO')}: ${c[0].toLowerCase() + c.slice(1)}. Verifique o local e rearme depois de secar o sensor.`];
  }
  if (d.lowLevel) return ['warn', 'ATENÇÃO · NÍVEL BAIXO',
    'O reservatório está em nível baixo. Mantenho a bomba desligada até ele normalizar.'];
  if (d.needsRearm) return ['warn', 'AGUARDANDO REARME',
    `O reservatório voltou ao nível normal às ${inicioDo(d, 'Reservatorio normalizado')}. A bomba continua desligada até você rearmar o sistema.`];
  if (d.consumptionAlert) return ['warn', 'ATENÇÃO · CONSUMO',
    `A sessão já soma ${num(d.sessionVolume, 1)} L, acima do limite. Vale conferir se há algum ponto de uso aberto.`];
  if (d.valveState === 'Fechada') return ['info', 'VÁLVULA FECHADA',
    'A válvula está fechada e não há fluxo. Abra quando quiser liberar.'];
  if (d.flowRate > 0.1) return ['ok', 'OPERAÇÃO NORMAL',
    `Há fluxo de ${num(d.flowRate)} L/min. Todos os sensores dentro do esperado.`];
  return ['ok', 'OPERAÇÃO NORMAL', 'Sem fluxo no momento. Todos os sensores dentro do esperado.'];
}

// ---------------------------------------------------------------- componentes

export function Tela({ children }: { children: ReactNode }) {
  const c = useColors();
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: c.background }} edges={['top']}>
      <ScrollView contentContainerStyle={styles.tela}>{children}</ScrollView>
    </SafeAreaView>
  );
}

export function Cabecalho({ device, titulo }: { device: Device; titulo: string }) {
  const c = useColors();
  const COR = useCor();
  const escuro = useTema() === 'escuro';
  const tom: Tom = device.online ? 'ok' : 'bad';
  const meta = [`ID ${device.id}`];
  if (device.lastSeen) meta.push(`leitura ${hora(device.lastSeen)}`);
  if (device.simulated) meta.push('simulação');
  return (
    <View style={[styles.topo, { borderColor: c.border }]}>
      <View style={{ flex: 1 }}>
        <Text style={[styles.marca, { color: c.text }]}>{titulo}</Text>
        <Text style={[styles.meta, { color: c.textSecondary }]}>{meta.join(' · ')}</Text>
      </View>
      <Pressable onPress={() => definirTema(escuro ? 'claro' : 'escuro')}
        style={[styles.link, { borderColor: c.border, backgroundColor: c.backgroundElement, marginRight: 6 }]}>
        <Text style={[styles.linkTexto, { color: c.text }]}>{escuro ? 'CLARO' : 'ESCURO'}</Text>
      </Pressable>
      <View style={[styles.link, { borderColor: c.border, backgroundColor: c.backgroundElement }]}>
        <View style={[styles.ponto, { backgroundColor: COR[tom], marginRight: 6 }]} />
        <Text style={[styles.linkTexto, { color: COR[tom] }]}>{device.online ? 'ONLINE' : 'OFFLINE'}</Text>
      </View>
    </View>
  );
}

export function Estado({ device }: { device: Device }) {
  const c = useColors();
  const COR = useCor();
  const [tom, codigo, frase] = estado(device);
  const fundo = tom === 'bad' ? c.badBg : tom === 'warn' ? c.warnBg : c.backgroundElement;
  return (
    <View style={[styles.estado, { borderColor: c.border, borderLeftColor: COR[tom], backgroundColor: fundo }]}>
      <Text style={[styles.codigo, { color: COR[tom] }]}>{codigo}</Text>
      <Text style={[styles.frase, { color: c.ink }]}>{frase}</Text>
    </View>
  );
}

/** Grade de instrumentos com divisórias finas, 2 colunas. */
export function Grade({ children }: { children: ReactNode }) {
  const c = useColors();
  return <View style={[styles.grade, { backgroundColor: c.border, borderColor: c.border }]}>{children}</View>;
}

export function Instrumento({ rotulo, valor, unidade, detalhe, tom, barra }: {
  rotulo: string; valor: string; unidade?: string; detalhe?: string; tom?: Tom; barra?: number;
}) {
  const c = useColors();
  const COR = useCor();
  const numerico = /^[\d—-]/.test(valor);
  const pct = barra === undefined ? null : Math.max(0, Math.min(1, barra));
  const corBarra = pct === null ? '' : pct >= 0.9 ? COR.bad : pct >= 0.7 ? COR.warn : COR.ok;
  return (
    <View style={[styles.inst, { backgroundColor: c.backgroundElement }]}>
      <Text style={[styles.rotulo, { color: c.textSecondary }]}>{rotulo}</Text>
      <View style={styles.linhaValor}>
        {tom && <View style={[styles.ponto, { backgroundColor: COR[tom], marginRight: 7 }]} />}
        <Text style={[styles.valor, { color: c.text }, numerico && { fontFamily: MONO }]}>{valor}</Text>
        {unidade && <Text style={[styles.unidade, { color: c.textSecondary }]}>{unidade}</Text>}
      </View>
      {pct !== null && (
        <View style={[styles.barra, { backgroundColor: c.track }]}><View style={{ width: `${pct * 100}%`, height: '100%', backgroundColor: corBarra }} /></View>
      )}
      {detalhe && <Text style={[styles.detalhe, { color: c.textSecondary }]}>{detalhe}</Text>}
    </View>
  );
}

/** Chave geral: o botão principal do sistema. */
export function ChaveGeral({ device, onPress }: { device: Device; onPress: () => void }) {
  const c = useColors();
  const on = device.armed;
  return (
    <View style={[styles.chave, { borderColor: on ? c.border : c.warnLine, backgroundColor: on ? c.backgroundElement : c.warnBg }]}>
      <Text style={[styles.rotulo, { color: c.textSecondary }]}>CHAVE GERAL</Text>
      <Text style={[styles.chaveTitulo, { color: c.ink }]}>{on ? 'Sistema armado' : 'Sistema desarmado'}</Text>
      <Text style={[styles.detalhe, { color: c.textSecondary, marginBottom: 10 }]}>
        {on ? 'Proteções ativas: vazamento, fluxo contínuo, sobrevazão e nível do reservatório.'
          : 'Válvula fechada e bomba desligada. Nada é acionado até você armar.'}
      </Text>
      <Botao principal={!on} texto={on ? 'Desarmar' : 'Armar sistema'} onPress={onPress} desativado={!device.online} />
    </View>
  );
}

export function Botao({ texto, onPress, principal, desativado }: {
  texto: string; onPress: () => void; principal?: boolean; desativado?: boolean;
}) {
  const c = useColors();
  return (
    <Pressable
      disabled={desativado}
      onPress={onPress}
      style={({ pressed }) => [styles.botao, {
        backgroundColor: principal ? c.primary : c.backgroundElement,
        borderColor: principal ? c.primary : c.border,
        opacity: desativado ? 0.4 : pressed ? 0.75 : 1,
      }]}
    >
      <Text style={[styles.botaoTexto, { color: principal ? '#FFFFFF' : c.text }]}>{texto}</Text>
    </Pressable>
  );
}

export function Linha({ children }: { children: ReactNode }) {
  return <View style={styles.linha}>{children}</View>;
}

export function Secao({ children }: { children: ReactNode }) {
  const c = useColors();
  return <Text style={[styles.secao, { color: c.textSecondary }]}>{children}</Text>;
}

export function Nota({ children }: { children: ReactNode }) {
  const c = useColors();
  return <Text style={[styles.nota, { color: c.textSecondary }]}>{children}</Text>;
}

/** Gráfico de linha em barras finas, com escala no eixo Y. */
export function Grafico({ valores, limiar }: { valores: number[]; limiar?: number }) {
  const c = useColors();
  const topo = Math.max(...valores, 0);
  const max = Math.ceil(Math.max(2, topo * 1.25) / 4 * 2) / 2 * 4;
  return (
    <View style={[styles.grafico, { backgroundColor: c.backgroundElement, borderColor: c.border }]}>
      <View style={styles.eixo}>
        {[4, 3, 2, 1, 0].map((i) => (
          <Text key={i} style={[styles.eixoTexto, { color: c.textSecondary }]}>{num(max * i / 4, 1)}</Text>
        ))}
      </View>
      <View style={[styles.area, { borderColor: c.border }]}>
        {[1, 2, 3].map((i) => (
          <View key={i} style={[styles.guia, { bottom: `${i * 25}%`, backgroundColor: c.border }]} />
        ))}
        {limiar !== undefined && (
          <View style={[styles.limiar, { bottom: `${(limiar / max) * 100}%`, borderColor: c.textSecondary }]} />
        )}
        {valores.length === 0
          ? <Text style={[styles.nota, { color: c.textSecondary, alignSelf: 'center', margin: 'auto' }]}>Aguardando leituras.</Text>
          : valores.map((v, i) => (
            <View key={i} style={[styles.barraG, { height: `${Math.max(1, (v / max) * 100)}%`, backgroundColor: c.primary }]} />
          ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  tela: { padding: 18, paddingTop: Platform.OS === 'web' ? 76 : 14, paddingBottom: 48, gap: 12 },
  topo: { flexDirection: 'row', alignItems: 'flex-end', gap: 12, paddingBottom: 12, borderBottomWidth: 1 },
  marca: { fontSize: 22, fontWeight: '700', letterSpacing: -0.3 },
  meta: { fontFamily: MONO, fontSize: 11, marginTop: 2 },
  link: { flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderRadius: 6, paddingHorizontal: 9, paddingVertical: 5 },
  linkTexto: { fontFamily: MONO, fontSize: 11, fontWeight: '700', letterSpacing: 0.8 },
  ponto: { width: 9, height: 9, borderRadius: 5 },
  estado: { borderWidth: 1, borderLeftWidth: 5, borderRadius: 8, padding: 14 },
  codigo: { fontFamily: MONO, fontSize: 11, fontWeight: '700', letterSpacing: 1 },
  frase: { fontSize: 15, lineHeight: 22, marginTop: 6 },
  grade: { flexDirection: 'row', flexWrap: 'wrap', gap: 1, borderWidth: 1, borderRadius: 8, overflow: 'hidden' },
  inst: { width: '49.8%', flexGrow: 1, padding: 12 },
  rotulo: { fontSize: 10, fontWeight: '700', letterSpacing: 0.9 },
  linhaValor: { flexDirection: 'row', alignItems: 'center', marginTop: 5 },
  valor: { fontSize: 20, fontWeight: '600' },
  unidade: { fontSize: 11, marginLeft: 4, marginTop: 4 },
  barra: { height: 4, borderRadius: 2, marginTop: 8, overflow: 'hidden' },
  detalhe: { fontSize: 11, marginTop: 5 },
  chave: { borderWidth: 1, borderRadius: 8, padding: 14 },
  chaveTitulo: { fontSize: 17, fontWeight: '700', marginTop: 3 },
  botao: { flexGrow: 1, minWidth: '45%', borderRadius: 6, borderWidth: 1, paddingVertical: 12, paddingHorizontal: 10, alignItems: 'center' },
  botaoTexto: { fontSize: 14, fontWeight: '600' },
  linha: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  secao: { fontSize: 11, fontWeight: '700', letterSpacing: 1, marginTop: 10 },
  nota: { fontSize: 13, lineHeight: 19 },
  grafico: { height: 170, borderRadius: 8, borderWidth: 1, padding: 10, flexDirection: 'row', gap: 6 },
  eixo: { justifyContent: 'space-between', paddingBottom: 0, marginTop: -6, marginBottom: -6 },
  eixoTexto: { fontFamily: MONO, fontSize: 10, textAlign: 'right' },
  area: { flex: 1, flexDirection: 'row', alignItems: 'flex-end', gap: 2, borderLeftWidth: 1, borderBottomWidth: 1, position: 'relative' },
  guia: { position: 'absolute', left: 0, right: 0, height: 1, opacity: 0.6 },
  limiar: { position: 'absolute', left: 0, right: 0, borderTopWidth: 1, borderStyle: 'dashed' },
  barraG: { flex: 1, maxWidth: 10, opacity: 0.85 },
});
