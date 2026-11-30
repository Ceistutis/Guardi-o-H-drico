"""Painel de supervisão do Guardião Hídrico (Streamlit).

Execute a partir da raiz do repositório:
    python -m streamlit run app/main.py                     # modo demonstração (simulado)
    GUARDIAO_FONTE=esp python -m streamlit run app/main.py  # conectado ao ESP32

Composição da página: cabeçalho e estado, chave geral, instrumentos, comandos e gráfico
(atualizados a cada 2 s) e, abaixo, as abas de eventos, consumo diário e parâmetros.
"""
from datetime import datetime, timezone
from pathlib import Path
import sys

# O Streamlit executa este arquivo com app/ no sys.path; a raiz é incluída para os imports "app.*".
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from app.adapters.esp_http_source import EspHttpSource, http_fetch
from app.adapters.mock_source import MockTelemetrySource
from app.core.config import DB_PATH, ESP_URL, SOURCE_MODE
from app.core.demo_controller import DemoController
from app.core.storage import Storage
from app.ui import screens

UI = Path(__file__).parent / "ui"
REAL = SOURCE_MODE == "esp"

st.set_page_config(page_title="Guardião Hídrico", layout="wide")
st.html(UI / "styles.css")

# ---------------------------------------------------------------- tema
# Modo escuro opcional. A escolha fica na URL (?tema=escuro) e sobrevive a recarregar a página.
if "escuro" not in st.session_state:
    st.session_state.escuro = st.query_params.get("tema") == "escuro"
_, canto = st.columns([6, 1])
if canto.toggle("Modo escuro", key="escuro"):
    st.query_params["tema"] = "escuro"
    st.html(UI / "dark.css")
else:
    st.query_params.pop("tema", None)


# ---------------------------------------------------------------- fonte de dados
@st.cache_resource
def storage() -> Storage:
    """Banco SQLite do histórico (um por processo)."""
    return Storage(DB_PATH)


@st.cache_resource
def esp_source() -> EspHttpSource:
    """Uma única leitura contínua do ESP32, compartilhada por todas as abas abertas."""
    return EspHttpSource(http_fetch(ESP_URL), storage()).start()


if "source" not in st.session_state:
    if REAL:
        st.session_state.source, st.session_state.demo = esp_source(), None
    else:
        st.session_state.source = MockTelemetrySource()
        st.session_state.demo = DemoController(st.session_state.source)


# ---------------------------------------------------------------- painel ao vivo
@st.fragment(run_every=2.0)
def ao_vivo() -> None:
    demo = st.session_state.demo
    if demo:
        demo.tick()
    source = st.session_state.source
    now = datetime.now(timezone.utc)
    paused = bool(demo and demo.paused)
    screens.cabecalho(source, now, REAL)
    screens.chave_geral(source, now)
    screens.numeros(source, now)
    screens.acoes(source, now, paused)
    screens.grafico(source, REAL)


@st.fragment(run_every=4.0)
def eventos_ao_vivo() -> None:
    screens.acontecimentos(st.session_state.source, datetime.now(timezone.utc))


ao_vivo()

aba_eventos, aba_consumo, aba_parametros = st.tabs(["Registro de eventos", "Consumo diário", "Parâmetros"])
with aba_eventos:
    eventos_ao_vivo()
with aba_consumo:
    screens.consumo_por_dia(storage().daily_volume() if REAL else None)
with aba_parametros:
    screens.ajustes(st.session_state.source, REAL)

st.caption(f"Fonte: {ESP_URL}/api/telemetria · histórico em {DB_PATH.name}" if REAL
           else "Projeto A3 · Universidade São Judas Tadeu · modo demonstração")
