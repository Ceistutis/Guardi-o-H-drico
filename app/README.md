# Painel de supervisão (Python/Streamlit)

Painel web local para acompanhar e comandar o Guardião Hídrico. Funciona em dois modos:

| Modo | Como ativar | Fonte dos dados |
| --- | --- | --- |
| Demonstração | padrão | Simulação em memória (`adapters/mock_source.py`) |
| ESP32 | `GUARDIAO_FONTE=esp` | `GET /api/telemetria` do ESP32 (`adapters/esp_http_source.py`), com histórico em SQLite |

## Instalar e executar

Ambiente validado: Windows, Python 3.14, Streamlit 1.50.0, Plotly 6.3.1, tzdata 2025.2
(dependências fixadas em `app/requirements.txt`). Na raiz do repositório:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r app/requirements.txt

# demonstração
.\.venv\Scripts\python.exe -m streamlit run app/main.py

# conectado ao ESP32 (mesma rede Wi-Fi)
$env:GUARDIAO_FONTE = "esp"
$env:GUARDIAO_ESP_URL = "http://192.168.0.50"   # IP do Monitor Serial, ou http://guardiao.local
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Linux/macOS: `GUARDIAO_FONTE=esp GUARDIAO_ESP_URL=http://192.168.0.50 python -m streamlit run app/main.py`.
O painel abre em http://localhost:8501. Para abrir já no modo escuro, acrescente `?tema=escuro` ao endereço.

| Variável | Padrão | Uso |
| --- | --- | --- |
| `GUARDIAO_FONTE` | `mock` | `esp` para usar o ESP32 |
| `GUARDIAO_ESP_URL` | `http://guardiao.local` | Endereço do ESP32 |
| `GUARDIAO_DB` | `data/guardiao.sqlite` | Arquivo do histórico |

## Organização

```
app/
  main.py                    composição da página, tema e escolha da fonte
  core/
    config.py                parâmetros e variáveis de ambiente
    models.py                modelos imutáveis (leitura, comando, evento)
    contracts.py             interfaces TelemetrySource e BenchControl
    presentation.py          leitura desatualizada e estado confirmado da válvula
    storage.py               SQLite: leituras, eventos e consumo diário
    demo_controller.py       relógio, cenário e pausa da demonstração
    example_history.py       série ilustrativa de 7 dias (demonstração) e CSV
  adapters/
    esp_http_source.py       cliente HTTP do ESP32, thread de leitura e validações
    mock_source.py           simulação da bancada
  ui/
    screens.py               estado, instrumentos, comandos, eventos e parâmetros
    charts.py                gráficos Plotly
    styles.css, dark.css     visual claro e escuro
  tests/                     testes unitários e de interface (unittest + AppTest)
```

A interface só conhece os contratos de `core/contracts.py`. A fonte real implementa também
`BenchControl` (chave geral, rearme, bomba e parâmetros); a demonstração não.

## Como os dados chegam à tela (modo ESP32)

1. Uma thread de fundo chama `GET /api/telemetria` a cada 2 s (tempo limite de 3 s), mesmo sem página aberta.
2. Cada leitura é validada: `device_id` correto, vazão e volume não negativos, e `sequence` maior que a
   anterior na mesma `session_id` (repetidas e fora de ordem são descartadas).
3. A leitura é guardada em memória (gráfico) e no SQLite (histórico). Condições ativas (vazamento, falha,
   nível baixo, consumo, aguardando rearme, sem comunicação) viram alertas; os eventos do ESP32 entram
   no registro sem duplicar, pelo `id`.
4. A página redesenha o painel ao vivo a cada 2 s (`st.fragment`). Comandos vão por `POST` e a posição
   da válvula só é dada como confirmada quando a leitura seguinte a mostra (limite de 8 s).

**Consumo diário:** soma, por dia (fuso de São Paulo), os aumentos do volume de cada sessão do ESP32. Se
o volume diminui (reinício ou "zerar"), o novo valor conta a partir de zero, sem perder o que já foi medido.

## Testes

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

| Arquivo | O que cobre |
| --- | --- |
| `test_esp_source.py` | Adaptador do ESP32 com um ESP falso: duplicatas, queda de comunicação, alarme, confirmação de comando, falha de vazão e consumo diário após reinício |
| `test_screens.py` | Prioridade dos estados, frases e capacidades da fonte |
| `test_simulation.py` | Regras da simulação: volume, cenários, comandos, pausa e CSV |
| `test_app.py` | Fluxo completo da página no modo demonstração (Streamlit AppTest) |
