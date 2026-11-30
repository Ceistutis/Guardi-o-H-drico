// Página de supervisão servida pelo ESP32 em GET / (http://guardiao.local).
// Lê GET /api/telemetria a cada 1 s e envia comandos por POST. Mesmo visual do painel Python e do app.
#pragma once
#include <Arduino.h>

const char DASHBOARD_HTML[] PROGMEM = R"rawliteral(<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guardião Hídrico</title>
<style>
:root{--bg:#F4F6F8;--pn:#fff;--ln:#DCE1E7;--ink:#0F172A;--mut:#64748B;--pri:#0E7490;--ok:#15803D;--info:#1D4ED8;--warn:#B45309;--bad:#B91C1C;--off:#94A3B8;
--warnbg:#FFFBF2;--warnln:#FDE68A;--badbg:#FFF6F6;--track:#EEF1F4;--row:#EEF1F4;--grid:#E3E7EC}
:root[data-tema=escuro]{--pri:#0891B2;--bg:#0D1117;--pn:#151B23;--ln:#2A3441;--ink:#E5E7EB;--mut:#94A3B8;--ok:#22C55E;--info:#60A5FA;--warn:#F59E0B;--bad:#F87171;--off:#64748B;
--warnbg:#221B0F;--warnln:#5B4614;--badbg:#231313;--track:#222B36;--row:#1E2630;--grid:#232C37}
:root{color-scheme:light}:root[data-tema=escuro]{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.mono{font-family:ui-monospace,"SF Mono",Consolas,monospace;font-variant-numeric:tabular-nums}
main{max-width:1120px;margin:0 auto;padding:28px 16px 48px}
.top{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;padding-bottom:14px;border-bottom:1px solid var(--ln)}
.brand{font-size:24px;font-weight:700;letter-spacing:-.02em}
.meta{color:var(--mut);font-size:12px;margin-top:2px}
.link{font:600 11px/1 ui-monospace,Consolas,monospace;letter-spacing:.08em;padding:6px 10px;border:1px solid var(--ln);border-radius:6px;display:flex;gap:7px;align-items:center;background:var(--pn)}
.link i{width:8px;height:8px;border-radius:50%;background:var(--bad)}.link{color:var(--bad)}
.right{display:flex;gap:8px;align-items:center}
.tema{font:600 11px/1 ui-monospace,Consolas,monospace;letter-spacing:.06em;padding:6px 10px}
.link.on{color:var(--ok)}.link.on i{background:var(--ok);box-shadow:0 0 0 3px #15803D22}
.state{margin:16px 0 18px;padding:14px 18px;background:var(--pn);border:1px solid var(--ln);border-left:5px solid var(--off);border-radius:8px}
.code{font:700 11px/1 ui-monospace,Consolas,monospace;letter-spacing:.1em;color:var(--mut)}
.say{font-size:16px;margin-top:7px}
.state.ok{border-left-color:var(--ok)}.state.ok .code{color:var(--ok)}
.state.info{border-left-color:var(--info)}.state.info .code{color:var(--info)}
.state.warn{border-left-color:var(--warn);background:var(--warnbg)}.state.warn .code{color:var(--warn)}
.state.bad{border-left-color:var(--bad);background:var(--badbg)}.state.bad .code{color:var(--bad)}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--ln);border:1px solid var(--ln);border-radius:8px;overflow:hidden;margin-bottom:18px}
@media(max-width:760px){.grid{grid-template-columns:repeat(2,1fr)}}
.inst{background:var(--pn);padding:12px 14px 11px}
.lbl,.sec{color:var(--mut);font-size:11px;font-weight:700;letter-spacing:.09em}
.sec{margin:10px 0 8px}
.val{font-size:21px;font-weight:600;margin-top:5px;display:flex;align-items:center;white-space:nowrap}
.val small{color:var(--mut);font-size:12px;font-weight:500;margin-left:4px}
.det{color:var(--mut);font-size:12px;margin-top:4px}
.bar{height:4px;background:var(--track);border-radius:2px;margin-top:8px;overflow:hidden}.bar div{height:100%;width:0;background:var(--ok)}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block;margin-right:8px;flex:none;background:var(--off)}
.ok-bg{background:var(--ok)!important}.info-bg{background:var(--info)!important}.warn-bg{background:var(--warn)!important}.bad-bg{background:var(--bad)!important}
.acts{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
@media(max-width:760px){.acts{grid-template-columns:1fr 1fr}}
button{font:inherit;font-weight:600;border:1px solid var(--ln);border-radius:6px;padding:10px;cursor:pointer;background:var(--pn);color:var(--ink)}
button.pri{background:var(--pri);border-color:var(--pri);color:#fff}
button:disabled{opacity:.4;cursor:not-allowed}
.arm{display:flex;align-items:center;justify-content:space-between;gap:16px;background:var(--pn);border:1px solid var(--ln);border-radius:8px;padding:14px 16px;margin-bottom:18px}
.arm .lbl{margin-bottom:4px}.arm b{font-size:17px}
.arm button{min-width:200px;padding:14px 18px;font-size:16px}
.arm.off{border-color:var(--warnln);background:var(--warnbg)}
@media(max-width:760px){.arm{flex-direction:column;align-items:stretch}.arm button{min-width:0}}
.hint{color:var(--mut);font-size:13px;margin-top:8px;min-height:18px}
canvas{width:100%;height:220px;display:block;background:var(--pn);border:1px solid var(--ln);border-radius:8px}
.tabs{display:flex;gap:22px;border-bottom:1px solid var(--ln);margin-top:24px}
.tabs button{border:0;border-bottom:2px solid transparent;border-radius:0;background:none;padding:10px 0;color:var(--mut)}
.tabs button.on{color:var(--pri);border-color:var(--pri)}
.tab{display:none;padding-top:12px}.tab.on{display:block}
table{width:100%;border-collapse:collapse;font-size:14px;background:var(--pn);border:1px solid var(--ln);border-radius:8px}
th{text-align:left;color:var(--mut);font-size:11px;letter-spacing:.09em;border-bottom:1px solid var(--ln);padding:8px 10px}
td{border-bottom:1px solid var(--row);padding:8px 10px;vertical-align:top}
td:nth-child(2){white-space:nowrap;font-size:11px;font-weight:700;letter-spacing:.05em;color:var(--mut)}
.form{display:grid;grid-template-columns:1fr 1fr;gap:10px 24px;background:var(--pn);border:1px solid var(--ln);border-radius:8px;padding:14px}
@media(max-width:760px){.form{grid-template-columns:1fr}}
label{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:14px}
input[type=number],input[type=text]{background:var(--pn);color:var(--ink);width:100px;padding:7px 8px;border:1px solid var(--ln);border-radius:6px;font:14px ui-monospace,Consolas,monospace;text-align:right}
input[type=text]{width:100%;text-align:left}
#connect{display:none;margin-top:14px;background:var(--pn);border:1px solid var(--ln);border-radius:8px;padding:14px}
#connect .row{display:flex;gap:8px;margin-top:10px}
#toast{position:fixed;left:50%;bottom:20px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 16px;border-radius:8px;opacity:0;transition:.3s;pointer-events:none;max-width:90vw}
#toast.show{opacity:1}
</style>
</head>
<body>
<main>
 <div class="top">
  <div><div class="brand">Guardião Hídrico</div><div class="meta mono" id="meta">ID bancada-principal</div></div>
  <div class="right"><button class="tema" id="btTema" onclick="trocarTema()">MODO ESCURO</button>
  <div class="link" id="link"><i></i><span>OFFLINE</span></div></div>
 </div>

 <section id="connect">
  <b>Não encontrei o ESP32 neste endereço.</b>
  <div class="meta">Informe o IP mostrado no Monitor Serial (ex.: 192.168.0.50) ou abra a demonstração.</div>
  <div class="row"><input id="ip" type="text" placeholder="192.168.4.1"><button class="pri" onclick="conectarIP()">Conectar</button><button onclick="iniciarDemo()">Demonstração</button></div>
 </section>

 <div id="state" class="state"><div class="code">SEM COMUNICAÇÃO</div><div class="say">Aguardando a primeira leitura.</div></div>

 <div class="arm off" id="armBox">
  <div><div class="lbl">CHAVE GERAL</div><b id="armTxt">Sistema desarmado</b><div class="det" id="armDet">Válvula fechada e bomba desligada. Nada é acionado até você armar.</div></div>
  <button class="pri" id="btArmar" onclick="acao(this.dataset.p)" data-p="armar?acao=armar">Armar sistema</button>
 </div>

 <div class="grid">
  <div class="inst"><div class="lbl">VAZÃO</div><div class="val mono"><span id="vVaz">—</span><small>L/min</small></div><div class="bar"><div id="bVaz"></div></div><div class="det" id="dVaz">sensor YF-S201</div></div>
  <div class="inst"><div class="lbl">VOLUME DA SESSÃO</div><div class="val mono"><span id="vLit">—</span><small>L</small></div><div class="bar"><div id="bLit"></div></div><div class="det" id="dLit">desde a inicialização</div></div>
  <div class="inst"><div class="lbl">FLUXO CONTÍNUO</div><div class="val mono"><span id="vFlu">—</span><small>s</small></div><div class="bar"><div id="bFlu"></div></div><div class="det" id="dFlu">tempo com água correndo</div></div>
  <div class="inst"><div class="lbl">VÁLVULA</div><div class="val"><i class="dot" id="pVal"></i><span id="vVal">—</span></div><div class="det">solenoide NF · relé 1</div></div>
  <div class="inst"><div class="lbl">BOMBA</div><div class="val"><i class="dot" id="pBom"></i><span id="vBom">—</span></div><div class="det">relé 2</div></div>
  <div class="inst"><div class="lbl">RESERVATÓRIO</div><div class="val"><i class="dot" id="pNiv"></i><span id="vNiv">—</span></div><div class="det">sensor de boia</div></div>
  <div class="inst"><div class="lbl">SENSOR DE PISO</div><div class="val"><i class="dot" id="pAgu"></i><span id="vAgu">—</span></div><div class="det">FC-37</div></div>
  <div class="inst"><div class="lbl">BUZZER</div><div class="val"><i class="dot" id="pBuz"></i><span id="vBuz">—</span></div><div class="det">sinal sonoro</div></div>
 </div>

 <div class="sec">COMANDOS</div>
 <div class="acts">
  <button class="pri" id="btAbrir" onclick="acao('valvula?acao=abrir')">Abrir válvula</button>
  <button id="btFechar" onclick="acao('valvula?acao=fechar')">Fechar válvula</button>
  <button id="btReset" onclick="acao('reset')">Rearmar sistema</button>
  <button id="btSil" onclick="acao('silenciar')">Silenciar buzzer</button>
 </div>
 <div class="hint" id="hint"></div>

 <div class="sec">VAZÃO · JANELA DE 120 s · AMOSTRAGEM 1 s</div>
 <canvas id="ch" width="1088" height="220"></canvas>

 <div class="tabs">
  <button class="on" onclick="aba(0)">Registro de eventos</button>
  <button onclick="aba(1)">Parâmetros</button>
 </div>
 <div class="tab on">
  <table><thead><tr><th>HORA</th><th>TIPO</th><th>DESCRIÇÃO</th></tr></thead><tbody id="log"><tr><td colspan="3" class="meta">Nenhum evento registrado.</td></tr></tbody></table>
 </div>
 <div class="tab">
  <div class="sec">PARÂMETROS DE PROTEÇÃO · SALVOS NA FLASH</div>
  <div class="form">
   <label>Vazão máxima do circuito (L/min)<input id="cMax" type="number" step="0.5" min="0.5"></label>
   <label>Limiar de fluxo (L/min)<input id="cLim" type="number" step="0.1" min="0.1"></label>
   <label>Tempo máximo de fluxo contínuo (s)<input id="cTem" type="number" min="5"></label>
   <label>Alerta de consumo da sessão (L)<input id="cCon" type="number" min="1"></label>
   <label>Fechar a válvula por fluxo contínuo<input id="cAut" type="checkbox"></label>
   <button class="pri" onclick="salvarCfg()">Salvar parâmetros</button>
  </div>
  <div class="sec" style="margin-top:18px">MANUTENÇÃO</div>
  <div class="acts">
   <button id="btBomba" onclick="acao(this.dataset.p)">Ligar bomba</button>
   <button id="btZerar" onclick="acao('zerar')">Zerar volume da sessão</button>
  </div>
  <div id="simBox" style="display:none">
   <div class="sec" style="margin-top:18px">SIMULAÇÃO DE SENSORES · MODO_SIMULACAO 1</div>
   <div class="acts">
    <button id="sTor" onclick="acao('sim?acao=torneira')">Abrir torneira</button>
    <button id="sVaz" onclick="acao('sim?acao=vazamento')">Simular vazamento</button>
    <button id="sSec" onclick="acao('sim?acao=secar')">Secar sensor de piso</button>
    <button id="sNiv" onclick="acao('sim?acao=nivel')">Esvaziar reservatório</button>
    <button id="sMax" onclick="acao('sim?acao=sobrevazao')">Simular sobrevazão</button>
   </div>
  </div>
 </div>
</main>
<div id="toast"></div>

<script>
// Tema: usa a escolha salva; se não houver, segue o aparelho (claro/escuro)
var ultimoCfg = null;
function aplicarTema(t){ document.documentElement.dataset.tema = t; const b = document.getElementById('btTema'); if (b) b.textContent = t === 'escuro' ? 'MODO CLARO' : 'MODO ESCURO'; if (ultimoCfg) desenhar(ultimoCfg); }
function trocarTema(){ const t = document.documentElement.dataset.tema === 'escuro' ? 'claro' : 'escuro'; try { localStorage.setItem('tema', t); } catch(e){} aplicarTema(t); }
let temaSalvo = null; try { temaSalvo = localStorage.getItem('tema'); } catch(e){}
aplicarTema(temaSalvo || (matchMedia('(prefers-color-scheme: dark)').matches ? 'escuro' : 'claro'));
let BASE = '', demo = null, falhas = 0, cfgCarregada = false, visto = null;
const hist = [];
const $ = id => document.getElementById(id);
const num = (v, c=2) => v.toFixed(c).replace('.', ',');
const relogio = d => d.toLocaleTimeString('pt-BR', {hour:'2-digit', minute:'2-digit', second:'2-digit'});
const hm = d => d.toLocaleTimeString('pt-BR', {hour:'2-digit', minute:'2-digit'});

function toast(t){ const e=$('toast'); e.textContent=t; e.classList.add('show'); clearTimeout(e._t); e._t=setTimeout(()=>e.classList.remove('show'),2600); }
function aba(i){ document.querySelectorAll('.tabs button').forEach((b,j)=>b.classList.toggle('on',i===j)); document.querySelectorAll('.tab').forEach((t,j)=>t.classList.toggle('on',i===j)); }

// Converte a leitura de GET /api/telemetria (contrato v1) para o formato interno desta página
function daTelemetria(t){
  return { modoSim:t.simulated, versao:t.firmware_version, uptime:Math.floor(t.uptime_ms/1000),
    vazao:t.flow_l_min, litros:t.session_volume_l, valvula:t.valve_reported_state === 'aberta',
    bomba:t.pump_on, alarme:t.alarm, causa:t.alarm_cause, molhado:t.water_detected,
    nivelBaixo:t.low_level, alertaConsumo:t.consumption_alert, erroVazao:t.flow_error,
    aguardaRearme:t.needs_rearm, armado:t.armed, buzzer:t.buzzer, fluxoContinuoSeg:t.continuous_flow_s,
    cfg:t.cfg, sim:t.sim, eventos:t.events };
}

// Leitura por GET; comandos por POST (o ESP32 recusa comandos enviados por GET)
async function api(path){
  if (demo) return demo.api(path);
  if (path === 'status'){
    const r = await fetch(BASE + 'api/telemetria', {cache:'no-store'});
    return daTelemetria(await r.json());
  }
  const r = await fetch(BASE + 'api/' + path, {method:'POST', cache:'no-store'});
  return r.json();
}
async function acao(path){
  try { const r = await api(path); if (r.msg) toast(humano(r.msg)); atualizar(); }
  catch(e){ toast('Sem resposta do ESP32; o comando não foi confirmado.'); }
}

// Mensagens do firmware → frases em primeira pessoa (mesma lista do painel Python)
const FRASES = [
 ['Sistema iniciado - desarmado','Fui ligado. Estou desarmado, aguardando você armar o sistema.'],
 ['Sistema armado','Sistema armado. Válvula aberta e proteções ativas.'],
 ['Sistema desarmado','Sistema desarmado. Fechei a válvula e desliguei a bomba.'],
 ['Arme o sistema primeiro','O sistema está desarmado. Arme antes de enviar comandos.'],
 ['Sistema iniciado - nivel baixo','Fui ligado com o reservatório em nível baixo; a bomba ficou desligada.'],
 ['Sistema iniciado','Fui ligado. Válvula aberta e bomba em funcionamento.'],
 ['VAZAMENTO: Agua detectada','Detectei água no sensor de piso. Fechei a válvula e desliguei a bomba.'],
 ['VAZAMENTO: Fluxo continuo','O fluxo ficou contínuo além do tempo limite. Fechei a válvula por segurança.'],
 ['ERRO: Vazao','A vazão passou do máximo do circuito. Desliguei tudo.'],
 ['Valvula aberta','Válvula aberta por comando do painel.'], ['Valvula fechada','Válvula fechada por comando do painel.'],
 ['Bomba ligada','Bomba ligada por comando do painel.'], ['Bomba desligada','Bomba desligada por comando do painel.'],
 ['Nivel baixo','O reservatório chegou ao nível baixo. Desliguei a bomba.'],
 ['Reservatorio normalizado','O reservatório voltou ao nível normal. Aguardo o rearme para religar a bomba.'],
 ['Reservatorio ainda baixo','O reservatório ainda está baixo; aguarde encher para rearmar.'],
 ['Consumo passou','O consumo da sessão passou do limite configurado.'],
 ['Consumo zerado','Contador de volume zerado.'],
 ['Sistema rearmado','Sistema rearmado. Válvula reaberta.'],
 ['Configuracao salva','Parâmetros salvos.'], ['Configuracao alterada','Parâmetros de proteção atualizados.'],
 ['Rearme o sistema primeiro','A abertura está bloqueada até o sistema ser rearmado.'],
 ['Seque o sensor','O sensor de piso ainda está molhado; seque antes de rearmar.'],
];
function humano(m){ for (const [a,b] of FRASES) if (m.startsWith(a)) return b; return m; }
function tipo(m){ if (m.startsWith('ERRO')) return ['bad','PROTEÇÃO']; if (m.startsWith('VAZAMENTO')) return ['bad','VAZAMENTO'];
  if (m.startsWith('Nivel baixo')) return ['warn','PROTEÇÃO']; if (m.startsWith('Consumo passou')) return ['warn','CONSUMO']; return ['', 'COMANDO']; }
function horaEvento(s, t){ return new Date(Date.now() - (s.uptime - t) * 1000); }
function inicio(s, prefixo){ for (let i = s.eventos.length - 1; i >= 0; i--) if (s.eventos[i].msg.startsWith(prefixo)) return hm(horaEvento(s, s.eventos[i].t)); return 'há pouco'; }

function estado(s){
  if (!s.armado) return ['','DESARMADO','Estou desarmado: válvula fechada e bomba desligada. Arme o sistema para eu começar a monitorar e proteger a instalação.'];
  if (s.erroVazao) return ['bad','FALHA · SOBREVAZÃO',`Às ${inicio(s,'ERRO')} a vazão passou do máximo do circuito (${num(s.cfg.vazaoMax,1)} L/min). Desliguei válvula e bomba e bloqueei os comandos. Rearme quando a instalação estiver segura.`];
  if (s.alarme){ const c = humano('VAZAMENTO: '+s.causa).replace(/\.$/,''); return ['bad','ALERTA · VAZAMENTO',`Às ${inicio(s,'VAZAMENTO')}: ${c[0].toLowerCase()+c.slice(1)}. Verifique o local e rearme depois de secar o sensor.`]; }
  if (s.nivelBaixo) return ['warn','ATENÇÃO · NÍVEL BAIXO','O reservatório está em nível baixo. Mantenho a bomba desligada até ele normalizar.'];
  if (s.aguardaRearme) return ['warn','AGUARDANDO REARME',`O reservatório voltou ao nível normal às ${inicio(s,'Reservatorio normalizado')}. A bomba continua desligada até você rearmar o sistema.`];
  if (s.alertaConsumo) return ['warn','ATENÇÃO · CONSUMO',`A sessão já soma ${num(s.litros,1)} L, acima do limite. Vale conferir se há algum ponto de uso aberto.`];
  if (!s.valvula) return ['info','VÁLVULA FECHADA','A válvula está fechada e não há fluxo. Abra quando quiser liberar.'];
  if (s.vazao > 0.1) return ['ok','OPERAÇÃO NORMAL',`Há fluxo de ${num(s.vazao)} L/min. Todos os sensores dentro do esperado.`];
  return ['ok','OPERAÇÃO NORMAL','Sem fluxo no momento. Todos os sensores dentro do esperado.'];
}
function setState(tom, cod, txt){ const e=$('state'); e.className='state '+tom; e.innerHTML=`<div class="code">${cod}</div><div class="say">${txt}</div>`; }
function setDot(id, tom){ $(id).className = 'dot' + (tom ? ' '+tom+'-bg' : ''); }
function setBar(id, f){ const p = Math.max(0, Math.min(1, f)) * 100; const b=$(id); b.style.width=p+'%'; b.className = p>=90?'bad-bg':p>=70?'warn-bg':'ok-bg'; }

function render(s){
  visto = new Date();
  $('link').className = 'link on'; $('link').querySelector('span').textContent = demo ? 'DEMO' : 'ONLINE';
  $('meta').textContent = `ID bancada-principal · última leitura ${relogio(visto)} · ligado há ${Math.floor(s.uptime/60)} min`
    + (s.versao ? ` · firmware ${s.versao}` : '') + (s.modoSim ? ' · modo simulação' : '');
  setState(...estado(s));
  $('vVaz').textContent = num(s.vazao); setBar('bVaz', s.vazao / s.cfg.vazaoMax); $('dVaz').textContent = `máx. do circuito ${num(s.cfg.vazaoMax,1)} L/min`;
  $('vLit').textContent = num(s.litros); setBar('bLit', s.litros / s.cfg.limiteConsumo); $('dLit').textContent = `alerta em ${num(s.cfg.limiteConsumo,0)} L`;
  $('vFlu').textContent = s.fluxoContinuoSeg; setBar('bFlu', s.fluxoContinuoSeg / s.cfg.tempoMax); $('dFlu').textContent = s.cfg.autoFechar ? `fecha em ${s.cfg.tempoMax} s` : 'fechamento automático desligado';
  $('vVal').textContent = s.valvula ? 'Aberta' : 'Fechada'; setDot('pVal', s.valvula ? 'ok' : 'info');
  $('vBom').textContent = s.bomba ? 'Ligada' : 'Desligada'; setDot('pBom', s.bomba ? 'ok' : '');
  $('vNiv').textContent = s.nivelBaixo ? 'Nível baixo' : 'Normal'; setDot('pNiv', s.nivelBaixo ? 'warn' : 'ok');
  $('vAgu').textContent = s.molhado ? 'Molhado' : 'Seco'; setDot('pAgu', s.molhado ? 'bad' : 'ok');
  $('vBuz').textContent = s.buzzer ? 'Tocando' : 'Em silêncio'; setDot('pBuz', s.buzzer ? 'bad' : '');

  const e = !!s.erroVazao, off = !s.armado;
  const ab = $('armBox'), ba = $('btArmar');
  ab.className = 'arm' + (off ? ' off' : '');
  $('armTxt').textContent = off ? 'Sistema desarmado' : 'Sistema armado';
  $('armDet').textContent = off ? 'Válvula fechada e bomba desligada. Nada é acionado até você armar.'
    : 'Proteções ativas: vazamento, fluxo contínuo, sobrevazão e nível do reservatório.';
  ba.textContent = off ? 'Armar sistema' : 'Desarmar';
  ba.className = off ? 'pri' : '';
  ba.dataset.p = off ? 'armar?acao=armar' : 'armar?acao=desarmar';
  $('btAbrir').disabled = off || s.valvula || s.alarme;
  $('btFechar').disabled = off || !s.valvula || e;
  $('btReset').disabled = off || !(s.alarme || s.aguardaRearme);
  $('btSil').disabled = off || !s.buzzer;
  $('hint').textContent = off ? 'Comandos indisponíveis com o sistema desarmado.' : e ? 'Comandos bloqueados pela falha de sobrevazão. Só o rearme e o silenciar estão liberados.'
    : s.alarme ? 'A abertura fica bloqueada até o vazamento ser resolvido e o sistema rearmado.'
    : s.aguardaRearme ? 'O sistema parou e precisa ser rearmado para voltar a operar.' : '';
  const b = $('btBomba');
  b.textContent = s.bomba ? 'Desligar bomba' : 'Ligar bomba';
  b.dataset.p = s.bomba ? 'bomba?acao=desligar' : 'bomba?acao=ligar';
  b.disabled = off || e || (!s.bomba && (s.alarme || s.nivelBaixo || s.aguardaRearme));
  $('btZerar').disabled = e;
  $('simBox').style.display = s.modoSim ? '' : 'none';
  if (s.sim){
    $('sTor').textContent = s.sim.torneira ? 'Fechar torneira' : 'Abrir torneira';
    $('sVaz').textContent = s.sim.vazamento ? 'Parar vazamento' : 'Simular vazamento';
    $('sNiv').textContent = s.nivelBaixo ? 'Encher reservatório' : 'Esvaziar reservatório';
    ['sTor','sVaz','sNiv','sMax'].forEach(id => $(id).disabled = e);
  }
  if (!cfgCarregada){
    $('cLim').value = s.cfg.limiteVazao; $('cTem').value = s.cfg.tempoMax; $('cCon').value = s.cfg.limiteConsumo;
    $('cAut').checked = s.cfg.autoFechar; $('cMax').value = s.cfg.vazaoMax; cfgCarregada = true;
  }
  if (s.eventos.length)
    $('log').innerHTML = s.eventos.slice().reverse().map(ev => { const [t, nome] = tipo(ev.msg);
      return `<tr><td class="mono">${relogio(horaEvento(s, ev.t))}</td><td><i class="dot ${t ? t+'-bg' : ''}"></i>${nome}</td><td>${humano(ev.msg)}</td></tr>`; }).join('');
  hist.push(s.vazao); if (hist.length > 120) hist.shift();
  desenhar(s.cfg);
}

function desenhar(cfg){
  // Ajusta o canvas à largura real da tela (nítido no celular e no computador)
  const c = $('ch'), dpr = window.devicePixelRatio || 1, W = c.clientWidth, H = 220, L = 44, R = 12, T = 14, B = 26;
  if (c.width !== Math.round(W * dpr)) { c.width = Math.round(W * dpr); c.height = H * dpr; }
  const g = c.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0,0,W,H);
  ultimoCfg = cfg;
  const css = getComputedStyle(document.documentElement), v = n => css.getPropertyValue(n).trim();
  const cGrid = v('--grid'), cMut = v('--mut'), cRow = v('--row'), cPri = v('--pri'), cBad = v('--bad');
  const topo = Math.max(...hist, 0);
  const mostraMax = cfg && topo >= cfg.vazaoMax * 0.4;
  const bruto = Math.max(2, topo * 1.25, mostraMax ? cfg.vazaoMax * 1.1 : 0);
  const max = Math.ceil(bruto / 4 * 2) / 2 * 4;   // passos redondos de 0,5
  const x = i => L + (W-L-R) * (i / 119), y = v => T + (H-T-B) * (1 - v/max);
  g.font = '11px ui-monospace,Consolas,monospace'; g.lineWidth = 1;
  for (let i = 0; i <= 4; i++){ const v = max * i / 4, yy = y(v);
    g.strokeStyle = cGrid; g.beginPath(); g.moveTo(L, yy); g.lineTo(W-R, yy); g.stroke();
    g.fillStyle = cMut; g.fillText(num(v, v < 10 ? 1 : 0), 6, yy + 4); }
  for (let s = 0; s <= 120; s += (W < 500 ? 60 : 30)){ const xx = x(119 - s * 119/120);
    g.strokeStyle = cRow; g.beginPath(); g.moveTo(xx, T); g.lineTo(xx, H-B); g.stroke();
    g.fillStyle = cMut; const r = s ? '-'+s+' s' : 'agora'; g.fillText(r, s ? xx - 14 : xx - g.measureText(r).width, H - 8); }
  const linha = (v, cor, traco, rot) => { g.strokeStyle = cor; g.setLineDash(traco); g.beginPath(); g.moveTo(L, y(v)); g.lineTo(W-R, y(v)); g.stroke(); g.setLineDash([]); g.fillStyle = cor; g.fillText(rot, W - R - g.measureText(rot).width, y(v) - 4); };
  if (cfg) linha(cfg.limiteVazao, cMut, [2,3], 'limiar de fluxo');
  if (mostraMax) linha(cfg.vazaoMax, cBad, [6,4], 'máx. circuito ' + num(cfg.vazaoMax, 1));
  if (hist.length < 2) return;
  const off = 120 - hist.length;
  g.beginPath(); hist.forEach((v,i)=> i ? g.lineTo(x(i+off), y(v)) : g.moveTo(x(i+off), y(v)));
  g.strokeStyle = cPri; g.lineWidth = 2; g.stroke();
  g.lineTo(x(119), y(0)); g.lineTo(x(off), y(0)); g.closePath(); g.fillStyle = 'rgba(14,116,144,.08)'; g.fill();
}

async function salvarCfg(){
  await acao(`config?limiteVazao=${$('cLim').value}&tempoMax=${$('cTem').value}&limiteConsumo=${$('cCon').value}&autoFechar=${$('cAut').checked?1:0}&vazaoMax=${$('cMax').value}`);
}

async function atualizar(){
  try { const s = await api('status'); falhas = 0; render(s); $('connect').style.display = 'none'; }
  catch(e){
    falhas++;
    $('link').className = 'link'; $('link').querySelector('span').textContent = 'OFFLINE';
    setState('', 'SEM COMUNICAÇÃO', `Não recebo leituras${visto ? ' desde ' + hm(visto) : ''}. Verifique a alimentação do ESP32 e a conexão Wi-Fi.`);
    if (falhas >= 2) $('connect').style.display = 'block';
  }
}

function conectarIP(){
  let ip = $('ip').value.trim(); if (!ip) return;
  if (!/^https?:\/\//.test(ip)) ip = 'http://' + ip;
  BASE = ip.replace(/\/?$/, '/'); demo = null; falhas = 0; cfgCarregada = false;
  try { localStorage.setItem('espIp', $('ip').value.trim()); } catch(e){}
  atualizar();
}

// ---------- Demonstração local (mesma lógica do firmware, para ver a página sem placa) ----------
function iniciarDemo(){
  const t0 = Date.now();
  const S = { armado:false, valvula:false, bomba:false, alarme:false, aguardaRearme:false, erroVazao:false, causa:'', molhado:false, nivelBaixo:false, alertaConsumo:false,
    buzzer:false, litros:0, vazao:0, fluxoDesde:0, molharEm:0, sobre:false,
    cfg:{limiteVazao:0.3, tempoMax:30, limiteConsumo:50, autoFechar:true, vazaoMax:30}, sim:{torneira:false, vazamento:false}, eventos:[] };
  const up = () => Math.floor((Date.now()-t0)/1000);
  const ev = m => { S.eventos.push({t:up(), msg:m}); if (S.eventos.length > 10) S.eventos.shift(); };
  const dispara = c => { if (S.alarme) return; S.alarme=true; S.causa=c; S.valvula=false; S.bomba=false; S.buzzer=true; ev('VAZAMENTO: '+c); };
  ev('Sistema iniciado - desarmado');
  setInterval(() => {
    const agora = Date.now(); let q = 0;
    if (S.valvula && S.bomba){ if (S.sim.torneira) q += 4.0; if (S.sim.vazamento) q += 0.8; if (S.sobre) q += S.cfg.vazaoMax + 5; if (q) q += (Math.random()-.5)*0.3; }
    S.vazao = Math.max(0, q); S.litros += S.vazao/60;
    if (!S.armado){ S.fluxoDesde = 0; if (S.molharEm && agora >= S.molharEm){ S.molhado = true; S.molharEm = 0; } return; }
    if (S.vazao > S.cfg.vazaoMax && !S.erroVazao){ S.erroVazao=true; S.alarme=true; S.causa='Vazao acima do maximo'; S.valvula=false; S.bomba=false; S.buzzer=true; ev('ERRO: Vazao acima do maximo'); }
    if (S.molharEm && agora >= S.molharEm){ S.molhado = true; S.molharEm = 0; }
    if (S.molhado) dispara('Agua detectada no sensor de piso');
    if (S.vazao > S.cfg.limiteVazao){ if (!S.fluxoDesde) S.fluxoDesde = agora;
      if (S.cfg.autoFechar && agora - S.fluxoDesde > S.cfg.tempoMax*1000) dispara('Fluxo continuo por mais de '+S.cfg.tempoMax+'s'); }
    else S.fluxoDesde = 0;
    if (!S.alertaConsumo && S.litros > S.cfg.limiteConsumo){ S.alertaConsumo = true; ev('Consumo passou do limite'); }
  }, 1000);
  demo = { api: async path => {
    const [p, qs] = path.split('?'); const a = new URLSearchParams(qs||''); const ac = a.get('acao');
    const R = m => ({ok:true, msg:m});
    if (p==='armar'){
      if (ac==='desarmar'){ Object.assign(S,{armado:false,alarme:false,erroVazao:false,aguardaRearme:false,sobre:false,causa:'',buzzer:false,valvula:false,bomba:false,fluxoDesde:0}); ev('Sistema desarmado'); return R('Sistema desarmado'); }
      if (S.molhado) return R('Seque o sensor de piso antes de rearmar'); if (S.nivelBaixo) return R('Reservatorio ainda baixo');
      Object.assign(S,{armado:true,valvula:true,bomba:true}); ev('Sistema armado'); return R('Sistema armado');
    }
    if (!S.armado && ['valvula','bomba','reset'].includes(p)) return {ok:false, msg:'Arme o sistema primeiro'};
    if (p==='status') return {...S, modoSim:true, uptime:up(), fluxoContinuoSeg: S.fluxoDesde ? Math.floor((Date.now()-S.fluxoDesde)/1000) : 0, eventos:[...S.eventos]};
    if (p==='valvula'){ if (ac==='abrir'){ if (S.alarme) return R('Rearme o sistema primeiro'); S.valvula=true; ev('Valvula aberta pelo painel'); return R('Valvula aberta'); } S.valvula=false; ev('Valvula fechada pelo painel'); return R('Valvula fechada'); }
    if (p==='bomba'){ if (ac==='ligar'){ if (S.alarme||S.nivelBaixo||S.aguardaRearme) return R('A bomba não pode ser ligada agora'); S.bomba=true; ev('Bomba ligada pelo painel'); return R('Bomba ligada'); } S.bomba=false; ev('Bomba desligada pelo painel'); return R('Bomba desligada'); }
    if (p==='reset'){ if (S.molhado) return R('Seque o sensor de piso antes de rearmar'); if (S.nivelBaixo) return R('Reservatorio ainda baixo'); Object.assign(S,{aguardaRearme:false,alarme:false,erroVazao:false,sobre:false,causa:'',buzzer:false,valvula:true,bomba:true,fluxoDesde:0}); ev('Sistema rearmado'); return R('Sistema rearmado'); }
    if (p==='silenciar'){ S.buzzer=false; return R('Buzzer silenciado'); }
    if (p==='zerar'){ S.litros=0; S.alertaConsumo=false; ev('Consumo zerado'); return R('Consumo zerado'); }
    if (p==='config'){ S.cfg = {limiteVazao:+a.get('limiteVazao'), tempoMax:+a.get('tempoMax'), limiteConsumo:+a.get('limiteConsumo'), autoFechar:a.get('autoFechar')==='1', vazaoMax:+a.get('vazaoMax')}; ev('Configuracao alterada'); return R('Configuracao salva'); }
    if (p==='sim'){
      if (ac==='torneira'){ S.sim.torneira=!S.sim.torneira; return R(S.sim.torneira?'Torneira aberta':'Torneira fechada'); }
      if (ac==='vazamento'){ S.sim.vazamento=!S.sim.vazamento; S.molharEm = S.sim.vazamento ? Date.now()+4000 : 0; return R(S.sim.vazamento?'Vazamento iniciado; a água chega ao sensor em 4 s':'Vazamento interrompido'); }
      if (ac==='secar'){ S.molhado=false; S.molharEm=0; S.sim.vazamento=false; S.sobre=false; return R('Sensor de piso seco'); }
      if (ac==='nivel'){ S.nivelBaixo=!S.nivelBaixo; if (S.nivelBaixo){ S.bomba=false; S.aguardaRearme=true; ev('Nivel baixo'); } else { ev('Reservatorio normalizado'); } return R(S.nivelBaixo?'Reservatório em nível baixo':'Reservatório normalizado'); }
      if (ac==='sobrevazao'){ S.sobre=true; return R('Sobrevazão simulada'); }
    }
    return {ok:false, msg:'Comando desconhecido'};
  }};
  falhas = 0; cfgCarregada = false; atualizar();
}

try { const ip = localStorage.getItem('espIp'); if (ip) $('ip').value = ip; } catch(e){}
if (location.search.includes('demo')) iniciarDemo();
atualizar();
setInterval(atualizar, 1000);
</script>
</body>
</html>
)rawliteral";
