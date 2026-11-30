import { useState } from 'react';
import { StatusBar } from 'expo-status-bar';

import {
  Botao, Cabecalho, ChaveGeral, Estado, Grade, Grafico, Instrumento, Linha, Nota, Secao, Tela, humano, num,
} from '@/components/gh';
import { sendCommand, useTelemetry } from '@/hooks/use-telemetry';

export default function InicioScreen() {
  const d = useTelemetry();
  const [aviso, setAviso] = useState('');
  const fora = !d.online || !d.armed;
  const valvula = { Aberta: 'Aberta', Fechada: 'Fechada', Desconhecido: 'Indefinida' }[d.valveState];

  const enviar = async (path: string, params?: Record<string, string>) => {
    const r = await sendCommand(path, params);
    setAviso(humano(r.msg));
  };

  return (
    <Tela>
      <StatusBar style="auto" />
      <Cabecalho device={d} titulo="Guardião Hídrico" />
      <Estado device={d} />
      <ChaveGeral device={d} onPress={() => enviar('armar', { acao: d.armed ? 'desarmar' : 'armar' })} />

      <Grade>
        <Instrumento rotulo="VAZÃO" valor={num(d.flowRate)} unidade="L/min"
          detalhe={`máx. do circuito ${num(d.cfg.vazaoMax, 1)} L/min`} barra={d.flowRate / d.cfg.vazaoMax} />
        <Instrumento rotulo="VOLUME DA SESSÃO" valor={num(d.sessionVolume)} unidade="L"
          detalhe={`alerta em ${num(d.cfg.limiteConsumo, 0)} L`} barra={d.sessionVolume / d.cfg.limiteConsumo} />
        <Instrumento rotulo="FLUXO CONTÍNUO" valor={String(d.continuousFlowS)} unidade="s"
          detalhe={d.cfg.autoFechar ? `fecha em ${d.cfg.tempoMax} s` : 'fechamento automático desligado'}
          barra={d.continuousFlowS / d.cfg.tempoMax} />
        <Instrumento rotulo="VÁLVULA" valor={valvula} detalhe="solenoide NF · relé 1"
          tom={d.valveState === 'Aberta' ? 'ok' : d.valveState === 'Fechada' ? 'info' : 'off'} />
        <Instrumento rotulo="BOMBA" valor={d.pumpOn ? 'Ligada' : 'Desligada'} detalhe="relé 2" tom={d.pumpOn ? 'ok' : 'off'} />
        <Instrumento rotulo="RESERVATÓRIO" valor={d.lowLevel ? 'Nível baixo' : 'Normal'} detalhe="sensor de boia"
          tom={d.lowLevel ? 'warn' : 'ok'} />
        <Instrumento rotulo="SENSOR DE PISO" valor={d.waterDetected ? 'Molhado' : 'Seco'} detalhe="FC-37"
          tom={d.waterDetected ? 'bad' : 'ok'} />
        <Instrumento rotulo="BUZZER" valor={d.buzzer ? 'Tocando' : 'Em silêncio'} detalhe="sinal sonoro"
          tom={d.buzzer ? 'bad' : 'off'} />
      </Grade>

      <Secao>COMANDOS</Secao>
      <Linha>
        <Botao principal texto="Abrir válvula" onPress={() => enviar('valvula', { acao: 'abrir' })}
          desativado={fora || d.valveState === 'Aberta' || d.alarm} />
        <Botao texto="Fechar válvula" onPress={() => enviar('valvula', { acao: 'fechar' })}
          desativado={fora || d.valveState === 'Fechada' || d.flowError} />
        <Botao texto="Rearmar sistema" onPress={() => enviar('reset')} desativado={fora || !(d.alarm || d.needsRearm)} />
        <Botao texto="Silenciar buzzer" onPress={() => enviar('silenciar')} desativado={fora || !d.buzzer} />
      </Linha>
      {!d.armed ? (
        <Nota>Comandos indisponíveis com o sistema desarmado.</Nota>
      ) : d.flowError ? (
        <Nota>Comandos bloqueados pela falha de sobrevazão. Só o rearme e o silenciar estão liberados.</Nota>
      ) : d.alarm ? (
        <Nota>A abertura fica bloqueada até o vazamento ser resolvido e o sistema rearmado.</Nota>
      ) : d.needsRearm ? (
        <Nota>O sistema parou e precisa ser rearmado para voltar a operar.</Nota>
      ) : null}
      {!!aviso && <Nota>{aviso}</Nota>}

      <Secao>VAZÃO · ÚLTIMOS 5 min · AMOSTRA A CADA 10 s</Secao>
      <Grafico valores={d.history.slice(0, 30).map((r) => r.flow).reverse()} limiar={d.cfg.limiteVazao} />
    </Tela>
  );
}
