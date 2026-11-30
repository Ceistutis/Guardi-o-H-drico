# Guardião Hídrico Inteligente

Projeto acadêmico A3 de Sistemas Automatizados — Universidade São Judas Tadeu.

Sistema de monitoramento e proteção de uma instalação hidráulica: um ESP32 mede a vazão, detecta
vazamentos e sobrevazão, comanda uma válvula solenoide e uma bomba, e pode ser supervisionado por três
interfaces — a página embarcada no próprio ESP32, um painel em Python/Streamlit e um app mobile.

A documentação técnica completa (arquitetura, firmware, comunicação, painéis, ferramentas e auditoria)
está em [docs/Guardiao_Hidrico_Documentacao_Tecnica.pdf](docs/Guardiao_Hidrico_Documentacao_Tecnica.pdf).

## Como funciona

```
 Sensores (vazão, piso, boia)                           Painel Python (Streamlit + SQLite)
            |                                                  ^
            v                                                  |  GET /api/telemetria a cada 2 s
   +------------------+      Wi-Fi · HTTP/JSON (porta 80)      |  POST /api/<comando>
   |      ESP32       | <--------------------------------------+
   |  proteção local  | <--------------------------------------+  App mobile (Expo / React Native)
   |  servidor HTTP   | <--------------------------------------+  Página embarcada (navegador)
   +------------------+
            |
            v
 Atuadores (válvula, bomba, LEDs, buzzer)
```

- **Proteção no ESP32.** As decisões de segurança (fechar a válvula, desligar a bomba) são tomadas no
  próprio microcontrolador e funcionam sem nenhum painel aberto.
- **Chave geral.** O sistema liga desarmado; nada é acionado até alguém armar. Toda parada exige rearme.
- **Uma API para todos.** As três interfaces leem o mesmo `GET /api/telemetria` e enviam os mesmos
  comandos por `POST`. Contrato completo em [docs/api_esp32.md](docs/api_esp32.md).

## Organização

| Pasta | Conteúdo |
| --- | --- |
| [`firmware/`](firmware/) | Firmware do ESP32 (Arduino/C++) e página embarcada |
| [`app/`](app/) | Painel de supervisão em Python/Streamlit, com histórico em SQLite |
| [`mobile/`](mobile/) | App mobile em Expo/React Native (Android, iOS e web) |
| [`docs/`](docs/) | Documentação técnica, contrato da API, roteiro de apresentação e validação |

## Início rápido

1. **ESP32** — abra `firmware/GuardiaoHidrico/GuardiaoHidrico.ino` na Arduino IDE (placa *ESP32 Dev
   Module*), copie `secrets.example.h` para `secrets.h` com a sua rede Wi-Fi e grave. O IP aparece no
   Monitor Serial (115200). Detalhes em [firmware/README.md](firmware/README.md).
2. **Painel Python** — na raiz, Windows PowerShell:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r app/requirements.txt
   $env:GUARDIAO_FONTE = "esp"; $env:GUARDIAO_ESP_URL = "http://IP_DO_ESP"
   .\.venv\Scripts\python.exe -m streamlit run app/main.py
   ```

   Sem `GUARDIAO_FONTE`, o painel abre em modo demonstração, com dados simulados. Veja [app/README.md](app/README.md).
3. **App mobile** — em `mobile/`: `npm install`, depois `$env:EXPO_PUBLIC_ESP_URL="http://IP_DO_ESP"; npx expo start`.
   Veja [mobile/README.md](mobile/README.md).

## Verificação

Veja a [revisão de integração e conexão à bancada](docs/integracao_bancada.md), incluindo
os limites do dashboard na nuvem e os testes compartilhados com o aplicativo.

```powershell
.\.venv\Scripts\python.exe -m unittest          # testes do painel (22)
cd mobile; npx tsc --noEmit                     # checagem de tipos do app
```

O firmware é compilado pela Arduino IDE (ou `arduino-cli compile --fqbn esp32:esp32:esp32`).
O que foi testado e o que depende da bancada física está em [docs/validacao.md](docs/validacao.md).

## Documentação e acompanhamento

- [Wiki do projeto no Notion](https://app.notion.com/p/3f7bcc86442281189691c3e6aad3bfdc): escopo, decisões, compras, fotos e evidências.
- [Backlog no ClickUp](https://app.clickup.com/90171594670/v/l/li/901717763972): tarefas, responsáveis e sprints.

O acesso a essas páginas depende das permissões concedidas pela equipe.

## Equipe

Guilherme Ceistutis: gestão de projeto e desenvolvimento de software/aplicação. As funções dos demais
integrantes estão registradas na wiki.

## Licença

Distribuído sob a [licença MIT](LICENSE).
