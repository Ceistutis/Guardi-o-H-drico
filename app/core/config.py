"""Configuração do painel.

Parâmetros fixos ficam aqui; o que muda entre máquinas vem de variáveis de ambiente:

    GUARDIAO_FONTE    mock | esp        fonte de dados (padrão: mock, demonstração)
    GUARDIAO_ESP_URL  http://...        endereço do ESP32 (padrão: http://guardiao.local)
    GUARDIAO_DB       caminho.sqlite    histórico persistente (padrão: data/guardiao.sqlite)
"""
import os
from pathlib import Path

# ---------------------------------------------------------------- identidade e leitura
DEVICE_ID = "bancada-principal"   # mesmo valor informado pelo firmware
STALE_SECONDS = 10.0              # leitura mais antiga que isso é tratada como "sem comunicação"
MAX_EVENTS = 200                  # eventos mantidos em memória por sessão

# ---------------------------------------------------------------- integração com o ESP32
SOURCE_MODE = os.environ.get("GUARDIAO_FONTE", "mock").strip().lower()
ESP_URL = os.environ.get("GUARDIAO_ESP_URL", "http://guardiao.local").rstrip("/")
DB_PATH = Path(os.environ.get("GUARDIAO_DB",
                              Path(__file__).resolve().parents[2] / "data" / "guardiao.sqlite"))
POLL_SECONDS = 2.0                # intervalo entre leituras de GET /api/telemetria
HTTP_TIMEOUT_SECONDS = 3.0        # tempo máximo de espera por uma resposta do ESP32
ESP_CHART_SECONDS = 120           # janela do gráfico de vazão no modo ESP32

# ---------------------------------------------------------------- modo demonstração (simulação)
SAMPLE_SECONDS = 2.0              # intervalo entre leituras simuladas
COMMAND_DELAY_SECONDS = 3.0       # tempo simulado para a válvula responder
COMMAND_TIMEOUT_SECONDS = 8.0     # sem resposta nesse tempo, o comando expira
HISTORY_SECONDS = 300             # janela do gráfico na demonstração
SEED = 42                         # semente do ruído simulado (resultados reproduzíveis)
