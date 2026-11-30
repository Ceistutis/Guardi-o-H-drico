"""Painel de instrumentação do Guardião Hídrico: técnico nos números, humano nas frases."""
from datetime import datetime
from html import escape
from uuid import uuid4

import streamlit as st

from app.core.config import DEVICE_ID
from app.core.contracts import BenchControl
from app.core.example_history import example_history, history_csv
from app.core.models import CommandStatus, EventState, Scenario, ValveCommand, ValveState
from app.core.presentation import confirmed_valve, is_stale
from app.ui.charts import LOCAL_TZ, daily_chart, flow_chart


# ---------------------------------------------------------------- utilidades

def fmt(value: float | None, casas: int = 2) -> str:
    return "—" if value is None else f"{value:.{casas}f}".replace(".", ",")


def hora(moment: datetime) -> str:
    return moment.astimezone(LOCAL_TZ).strftime("%H:%M")


def hora_seg(moment: datetime) -> str:
    return moment.astimezone(LOCAL_TZ).strftime("%H:%M:%S")


def extras(source) -> dict:
    """Dados que só o ESP32 real informa (bomba, nível, limites, simulação)."""
    return source.extra() if isinstance(source, BenchControl) else {}


def armado(source) -> bool:
    """Chave geral do ESP32. Fontes sem esse conceito (demonstração) contam como armadas."""
    return extras(source).get("armed", True) is not False


def ativos(source, categoria: str) -> bool:
    return any(e.category == categoria and e.state != EventState.RESOLVED for e in source.get_events())


def inicio_do_alerta(source, categorias: tuple[str, ...]) -> str:
    """Horário do alerta ativo mais recente, para frases como 'Fechei às 14:32'."""
    for e in reversed(source.get_events()):
        if e.category in categorias and e.state != EventState.RESOLVED:
            return hora(e.timestamp_utc)
    return "há pouco"


# Mensagens do firmware (curtas, sem acento) → frases em primeira pessoa.
FRASES = [
    ("Sistema iniciado - desarmado", "Fui ligado. Estou desarmado, aguardando você armar o sistema."),
    ("Sistema armado", "Sistema armado. Válvula aberta e proteções ativas."),
    ("Sistema desarmado", "Sistema desarmado. Fechei a válvula e desliguei a bomba."),
    ("Arme o sistema primeiro", "O sistema está desarmado. Arme antes de enviar comandos."),
    ("Sistema iniciado - nivel baixo", "Fui ligado com o reservatório em nível baixo; a bomba ficou desligada."),
    ("Sistema iniciado", "Fui ligado. Válvula aberta e bomba em funcionamento."),
    ("VAZAMENTO: Agua detectada", "Detectei água no sensor de piso. Fechei a válvula e desliguei a bomba."),
    ("VAZAMENTO: Fluxo continuo", "O fluxo ficou contínuo além do tempo limite. Fechei a válvula por segurança."),
    ("ERRO: Vazao", "A vazão passou do máximo do circuito. Desliguei tudo."),
    ("Valvula aberta", "Válvula aberta por comando do painel."),
    ("Valvula fechada", "Válvula fechada por comando do painel."),
    ("Bomba ligada", "Bomba ligada por comando do painel."),
    ("Bomba desligada", "Bomba desligada por comando do painel."),
    ("Nivel baixo", "O reservatório chegou ao nível baixo. Desliguei a bomba."),
    ("Reservatorio normalizado", "O reservatório voltou ao nível normal. Aguardo o rearme para religar a bomba."),
    ("Reservatorio ainda baixo", "O reservatório ainda está baixo; aguarde encher para rearmar."),
    ("Consumo passou", "O consumo da sessão passou do limite configurado."),
    ("Consumo zerado", "Contador de volume zerado."),
    ("Sistema rearmado", "Sistema rearmado. Válvula reaberta."),
    ("Configuracao alterada", "Parâmetros de proteção atualizados."),
]

TIPOS = {"vazamento": "VAZAMENTO", "consumo": "CONSUMO", "comunicacao": "COMUNICAÇÃO",
         "protecao": "PROTEÇÃO", "comando": "COMANDO"}


def humano(mensagem: str) -> str:
    texto = mensagem.removeprefix("ESP32: ")
    for inicio, frase in FRASES:
        if texto.startswith(inicio):
            return frase
    return texto


# ---------------------------------------------------------------- estado

def estado(source, now: datetime) -> tuple[str, str, str]:
    """(tom, código do estado, frase em primeira pessoa)."""
    x = extras(source)
    leitura = source.get_latest()
    if not source.is_available() or is_stale(source, now):
        visto = f" desde {hora(leitura.received_at_utc)}" if leitura else ""
        return ("off", "SEM COMUNICAÇÃO",
                f"Não recebo leituras{visto}. Verifique a alimentação do ESP32 e a conexão Wi-Fi.")
    if not armado(source):
        return ("off", "DESARMADO",
                "Estou desarmado: válvula fechada e bomba desligada. Arme o sistema para eu começar "
                "a monitorar e proteger a instalação.")
    if x.get("flow_error"):
        return ("bad", "FALHA · SOBREVAZÃO",
                f"Às {inicio_do_alerta(source, ('protecao',))} a vazão passou do máximo do circuito "
                f"({fmt((x.get('cfg') or {}).get('vazaoMax'), 1)} L/min). Desliguei válvula e bomba e "
                "bloqueei os comandos. Rearme quando a instalação estiver segura.")
    if x.get("alarm") or ativos(source, "vazamento"):
        causa = humano("VAZAMENTO: " + (x.get("alarm_cause") or "Agua detectada")).rstrip(".")
        return ("bad", "ALERTA · VAZAMENTO",
                f"Às {inicio_do_alerta(source, ('vazamento',))}: {causa[0].lower() + causa[1:]}. "
                "Verifique o local e rearme depois de secar o sensor.")
    if x.get("low_level"):
        return ("warn", "ATENÇÃO · NÍVEL BAIXO",
                "O reservatório está em nível baixo. Mantenho a bomba desligada até ele normalizar.")
    if x.get("needs_rearm"):
        return ("warn", "AGUARDANDO REARME",
                "O reservatório voltou ao nível normal. A bomba continua desligada até você rearmar o sistema.")
    if x.get("consumption_alert") or ativos(source, "consumo"):
        return ("warn", "ATENÇÃO · CONSUMO",
                f"A sessão já soma {fmt(leitura.session_volume_l, 1)} L, acima do limite. "
                "Vale conferir se há algum ponto de uso aberto.")
    if leitura.valve_reported_state == ValveState.CLOSED:
        return ("info", "VÁLVULA FECHADA", "A válvula está fechada e não há fluxo. Abra quando quiser liberar.")
    if (leitura.flow_l_min or 0) > 0.1:
        return ("ok", "OPERAÇÃO NORMAL",
                f"Há fluxo de {fmt(leitura.flow_l_min)} L/min. Todos os sensores dentro do esperado.")
    return ("ok", "OPERAÇÃO NORMAL", "Sem fluxo no momento. Todos os sensores dentro do esperado.")


def cabecalho(source, now: datetime, real: bool) -> None:
    leitura = source.get_latest()
    online = source.is_available() and not is_stale(source, now)
    x = extras(source)
    meta = [f"ID {escape(leitura.device_id) if leitura else DEVICE_ID}"]
    if leitura:
        meta.append(f"última leitura {hora_seg(leitura.received_at_utc)}")
    if x.get("uptime_ms"):
        meta.append(f"ligado há {int(x['uptime_ms']) // 60000} min")
    if x.get("firmware_version"):
        meta.append(f"firmware {escape(str(x['firmware_version']))}")
    if not real:
        meta.append("dados simulados")
    elif x.get("simulated"):
        meta.append("modo simulação")
    st.markdown(
        f'<div class="gh-top"><div><div class="gh-brand">Guardião Hídrico</div>'
        f'<div class="gh-meta">{" · ".join(meta)}</div></div>'
        f'<div class="gh-link {"on" if online else "off"}"><span></span>{"ONLINE" if online else "OFFLINE"}</div></div>',
        unsafe_allow_html=True)
    tom, codigo, frase = estado(source, now)
    st.markdown(f'<div class="gh-state gh-{tom}"><div class="gh-code">{codigo}</div>'
                f'<div class="gh-say">{escape(frase)}</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- instrumentos

def _instrumento(rotulo: str, valor: str, unidade: str = "", detalhe: str = "",
                 tom: str = "", barra: float | None = None) -> str:
    ponto = f'<span class="gh-dot gh-{tom}"></span>' if tom else ""
    medidor = ""
    numerico = valor[:1].isdigit() or valor == "—"
    if barra is not None:
        pct = max(0.0, min(1.0, barra)) * 100
        cor = "bad" if pct >= 90 else "warn" if pct >= 70 else "ok"
        medidor = f'<div class="gh-bar"><div class="gh-{cor}" style="width:{pct:.0f}%"></div></div>'
    return (f'<div class="gh-inst"><div class="gh-label">{rotulo}</div>'
            f'<div class="gh-val{" gh-num" if numerico else ""}">{ponto}{valor}<small>{unidade}</small></div>{medidor}'
            f'<div class="gh-det">{detalhe}</div></div>')


def numeros(source, now: datetime) -> None:
    leitura = source.get_latest()
    x = extras(source)
    cfg = x.get("cfg") or {}
    valvula = confirmed_valve(source, now)
    vazao = leitura.flow_l_min if leitura else None
    vmax = cfg.get("vazaoMax")
    fluxo_s = x.get("continuous_flow_s") or 0
    tempo_max = cfg.get("tempoMax")
    volume = leitura.session_volume_l if leitura else None
    lim_cons = cfg.get("limiteConsumo")

    blocos = [
        _instrumento("VAZÃO", fmt(vazao), " L/min",
                     f"máx. do circuito {fmt(vmax, 1)} L/min" if vmax else "sensor YF-S201",
                     barra=(vazao or 0) / vmax if vmax else None),
        _instrumento("VOLUME DA SESSÃO", fmt(volume), " L",
                     f"alerta em {fmt(lim_cons, 0)} L" if lim_cons else "desde a inicialização",
                     barra=(volume or 0) / lim_cons if lim_cons else None),
        _instrumento("FLUXO CONTÍNUO", str(fluxo_s) if x else "—", " s",
                     (f"fecha em {tempo_max} s" if cfg.get("autoFechar") else "fechamento automático desligado")
                     if tempo_max else "tempo com água correndo",
                     barra=fluxo_s / tempo_max if tempo_max else None),
        _instrumento("VÁLVULA", {"aberta": "Aberta", "fechada": "Fechada"}.get(valvula.value, "Indefinida"),
                     detalhe="solenoide NF · relé 1",
                     tom={"aberta": "ok", "fechada": "info"}.get(valvula.value, "off")),
        _instrumento("BOMBA", ("Ligada" if x.get("pump_on") else "Desligada") if x else "—",
                     detalhe="relé 2", tom=("ok" if x.get("pump_on") else "off") if x else ""),
        _instrumento("RESERVATÓRIO", ("Nível baixo" if x.get("low_level") else "Normal") if x else "—",
                     detalhe="sensor de boia", tom=("warn" if x.get("low_level") else "ok") if x else ""),
    ]
    piso = leitura.water_detected if leitura else None
    blocos.append(_instrumento("SENSOR DE PISO", "—" if piso is None else ("Molhado" if piso else "Seco"),
                               detalhe="FC-37", tom="" if piso is None else ("bad" if piso else "ok")))
    blocos.append(_instrumento("BUZZER", ("Tocando" if x.get("buzzer") else "Em silêncio") if x else "—",
                                   detalhe="sinal sonoro", tom=("bad" if x.get("buzzer") else "off") if x else ""))
    st.markdown(f'<div class="gh-grid">{"".join(blocos)}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- comandos

def _enviar(source, caminho: str, params: dict | None = None) -> None:
    ok, msg = source.action(caminho, params)
    (st.toast if ok else st.error)(humano(msg))


def chave_geral(source, now: datetime) -> None:
    """Botão principal: sem armar, o ESP32 não aciona nada."""
    if not isinstance(source, BenchControl):
        return
    ligado = armado(source)
    fora = not source.is_available() or is_stale(source, now)
    texto, botao = st.columns([3, 1], vertical_alignment="center")
    texto.markdown(
        f'<div class="gh-arm {"on" if ligado else "off"}"><div class="gh-label">CHAVE GERAL</div>'
        f'<div class="gh-arm-t">{"Sistema armado" if ligado else "Sistema desarmado"}</div>'
        f'<div class="gh-det">{"Proteções ativas: vazamento, fluxo contínuo, sobrevazão e nível do reservatório." if ligado else "Válvula fechada e bomba desligada. Nada é acionado até você armar."}</div></div>',
        unsafe_allow_html=True)
    if ligado:
        if botao.button("Desarmar", width="stretch", disabled=fora, key="arm_off"):
            _enviar(source, "/api/armar", {"acao": "desarmar"})
    elif botao.button("Armar sistema", width="stretch", type="primary", disabled=fora, key="arm_on"):
        _enviar(source, "/api/armar", {"acao": "armar"})


def acoes(source, now: datetime, paused: bool) -> None:
    x = extras(source)
    fora = paused or not source.is_available() or is_stale(source, now) or not armado(source)
    valvula = confirmed_valve(source, now)
    erro = bool(x.get("flow_error"))
    alarme = bool(x.get("alarm")) or ativos(source, "vazamento")
    resultado = source.get_command_result()
    esperando = resultado is not None and resultado.status == CommandStatus.PENDING

    st.markdown('<div class="gh-section">COMANDOS</div>', unsafe_allow_html=True)
    a, b, c, d = st.columns(4)
    abrir = a.button("Abrir válvula", width="stretch", type="primary",
                     disabled=fora or esperando or alarme or erro or valvula == ValveState.OPEN)
    fechar = b.button("Fechar válvula", width="stretch",
                      disabled=fora or esperando or erro or valvula == ValveState.CLOSED)
    if isinstance(source, BenchControl):
        if c.button("Rearmar sistema", width="stretch", disabled=fora or not (x.get("alarm") or x.get("needs_rearm"))):
            _enviar(source, "/api/reset")
        if d.button("Silenciar buzzer", width="stretch", disabled=fora or not x.get("buzzer")):
            _enviar(source, "/api/silenciar")
    if abrir or fechar:
        resposta = source.send_valve_command(ValveCommand(
            str(uuid4()), DEVICE_ID, ValveState.OPEN if abrir else ValveState.CLOSED, now,
            confirm_alerts=True))
        if resposta.status == CommandStatus.FAILED:
            st.error(resposta.message)
        else:
            st.toast("Comando enviado. Aguardando a leitura confirmar a posição da válvula.")
    if not armado(source):
        st.caption("Comandos indisponíveis com o sistema desarmado.")
    elif esperando:
        st.caption("Comando enviado · aguardando confirmação pela próxima leitura.")
    elif erro:
        st.caption("Comandos bloqueados pela falha de sobrevazão. Só o rearme e o silenciar estão liberados.")
    elif alarme:
        st.caption("A abertura fica bloqueada enquanto o vazamento não for resolvido e o sistema rearmado.")
    elif x.get("needs_rearm"):
        st.caption("O sistema parou e precisa ser rearmado para voltar a operar.")


# ---------------------------------------------------------------- gráfico

def grafico(source, real: bool) -> None:
    leituras = source.get_recent_history()
    cfg = extras(source).get("cfg") or {}
    janela = "120 s" if real else "300 s"
    st.markdown(f'<div class="gh-section">VAZÃO · JANELA DE {janela} · AMOSTRAGEM 2 s</div>',
                unsafe_allow_html=True)
    if leituras:
        st.plotly_chart(flow_chart(leituras, cfg.get("vazaoMax"), cfg.get("limiteVazao")),
                        use_container_width=True, config={"displayModeBar": False})
    else:
        st.caption("Aguardando as primeiras leituras.")


# ---------------------------------------------------------------- abas

def acontecimentos(source, now: datetime) -> None:
    eventos = list(reversed(source.get_events()))
    if not eventos:
        st.caption("Nenhum evento registrado nesta sessão.")
        return
    linhas = []
    for e in eventos[:40]:
        tom = {"crítico": "bad", "atenção": "warn"}.get(e.severity, "off")
        situacao = {"ativo": "ativo", "reconhecido": "visto", "resolvido": ""}[e.state.value]
        linhas.append(
            f'<tr><td class="gh-mono">{hora_seg(e.timestamp_utc)}</td>'
            f'<td><span class="gh-dot gh-{tom}"></span>{TIPOS.get(e.category, e.category.upper())}</td>'
            f'<td>{escape(humano(e.message))}</td><td class="gh-st">{situacao}</td></tr>')
    st.markdown('<table class="gh-log"><thead><tr><th>HORA</th><th>TIPO</th><th>DESCRIÇÃO</th>'
                f'<th></th></tr></thead><tbody>{"".join(linhas)}</tbody></table>', unsafe_allow_html=True)
    pendentes = [e for e in eventos if e.state == EventState.ACTIVE]
    if pendentes and st.button(f"Marcar {len(pendentes)} alerta(s) como visto", key="ack_all"):
        for e in pendentes:
            source.acknowledge_event(e.event_id)
        st.toast("Alertas marcados como vistos.")


def consumo_por_dia(daily_rows: list[dict] | None) -> None:
    linhas = example_history() if daily_rows is None else daily_rows
    if daily_rows is None:
        st.caption("Série ilustrativa de 7 dias (modo demonstração).")
    if not linhas:
        st.caption("Ainda não há dias registrados. O consumo diário é calculado a partir das leituras gravadas.")
        return
    total = sum(r["Volume (L)"] for r in linhas)
    pico = max(linhas, key=lambda r: r["Volume (L)"])
    st.markdown('<div class="gh-grid gh-3">' + "".join([
        _instrumento("TOTAL NO PERÍODO", fmt(total, 1), " L", f"{len(linhas)} dia(s) com leitura"),
        _instrumento("MÉDIA DIÁRIA", fmt(total / len(linhas), 1), " L/dia"),
        _instrumento("MAIOR CONSUMO", fmt(pico["Volume (L)"], 1), " L", pico["Data"].strftime("%d/%m/%Y")),
    ]) + "</div>", unsafe_allow_html=True)
    st.plotly_chart(daily_chart(linhas[-14:]), use_container_width=True, config={"displayModeBar": False})
    st.download_button("Exportar CSV", data=history_csv(linhas),
                       file_name="guardiao_consumo.csv", mime="text/csv")


def ajustes(source, real: bool) -> None:
    if not real:
        demonstracao()
        return
    x = extras(source)
    cfg = x.get("cfg") or {}
    fora = not source.is_available()
    desarmado = not armado(source)
    with st.form("ajustes"):
        st.markdown('<div class="gh-section">PARÂMETROS DE PROTEÇÃO · SALVOS NA FLASH DO ESP32</div>',
                    unsafe_allow_html=True)
        a, b = st.columns(2)
        vmax = a.number_input("Vazão máxima do circuito (L/min)", 0.5, 100.0,
                              float(cfg.get("vazaoMax", 30.0)), 0.5,
                              help="Acima deste valor eu entro em falha: desligo válvula e bomba.")
        limite = b.number_input("Limiar de fluxo (L/min)", 0.1, 30.0, float(cfg.get("limiteVazao", 0.3)), 0.1,
                                help="Abaixo deste valor considero que não há água correndo.")
        tempo = a.number_input("Tempo máximo de fluxo contínuo (s)", 5, 3600, int(cfg.get("tempoMax", 30)), 5)
        consumo = b.number_input("Alerta de consumo da sessão (L)", 1.0, 100000.0,
                                 float(cfg.get("limiteConsumo", 50)), 5.0)
        auto = st.checkbox("Fechar a válvula automaticamente por fluxo contínuo",
                           value=bool(cfg.get("autoFechar", True)))
        if st.form_submit_button("Salvar parâmetros", type="primary", disabled=fora):
            _enviar(source, "/api/config", {
                "limiteVazao": limite, "tempoMax": int(tempo), "limiteConsumo": consumo,
                "autoFechar": "1" if auto else "0", "vazaoMax": vmax})

    pump, low, erro = bool(x.get("pump_on")), bool(x.get("low_level")), bool(x.get("flow_error"))
    st.markdown('<div class="gh-section">MANUTENÇÃO</div>', unsafe_allow_html=True)
    a, b = st.columns(2)
    if pump:
        if a.button("Desligar bomba", width="stretch", disabled=fora or erro or desarmado):
            _enviar(source, "/api/bomba", {"acao": "desligar"})
    elif a.button("Ligar bomba", width="stretch", disabled=fora or desarmado or erro or low or bool(x.get("alarm")) or bool(x.get("needs_rearm"))):
        _enviar(source, "/api/bomba", {"acao": "ligar"})
    if b.button("Zerar volume da sessão", width="stretch", disabled=fora or erro):
        _enviar(source, "/api/zerar")

    if x.get("simulated"):
        sim = x.get("sim") or {}
        st.markdown('<div class="gh-section">SIMULAÇÃO DE SENSORES · MODO_SIMULACAO 1</div>',
                    unsafe_allow_html=True)
        a, b, c = st.columns(3)
        testes = [
            (a, "Fechar torneira" if sim.get("torneira") else "Abrir torneira", "torneira"),
            (b, "Parar vazamento" if sim.get("vazamento") else "Simular vazamento", "vazamento"),
            (c, "Secar sensor de piso", "secar"),
            (a, "Encher reservatório" if low else "Esvaziar reservatório", "nivel"),
            (b, "Simular sobrevazão", "sobrevazao"),
        ]
        for col, rotulo, acao in testes:
            if col.button(rotulo, width="stretch", key=f"sim_{acao}",
                          disabled=fora or (erro and acao != "secar")):
                _enviar(source, "/api/sim", {"acao": acao})


def demonstracao() -> None:
    demo = st.session_state.demo
    st.markdown('<div class="gh-section">DEMONSTRAÇÃO</div>', unsafe_allow_html=True)
    cenario = st.selectbox("Cenário", list(Scenario), format_func=lambda s: s.value, key="demo_scenario")
    if cenario != demo.scenario:
        demo.set_scenario(cenario)
        st.rerun()  # o painel do topo já foi desenhado nesta rodada
    protecao = st.toggle("Fechar a válvula automaticamente em vazamento", value=True, key="demo_protection")
    if protecao != demo.protection:
        demo.set_protection(protecao)
        st.rerun()
    a, b = st.columns(2)
    if a.button("Continuar" if demo.paused else "Pausar", width="stretch"):
        demo.set_paused(not demo.paused)
        st.rerun()
    if b.button("Reiniciar", width="stretch"):
        st.session_state.clear()
        st.rerun()
