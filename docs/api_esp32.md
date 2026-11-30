# API do ESP32 — contrato v1

O ESP32 expõe um servidor HTTP na porta 80. Todas as interfaces (página embarcada, painel Python e app
mobile) usam esta mesma API.

- **Transporte:** HTTP/1.1 sobre Wi-Fi, na rede local. Corpo e respostas em JSON (UTF-8).
- **Endereço:** o IP mostrado no Monitor Serial, `http://guardiao.local` (mDNS) ou `http://192.168.4.1`
  quando o ESP32 cria a própria rede.
- **Leitura por `GET`, comandos por `POST`.** Comandos enviados por `GET` são recusados (404), para que
  um link aberto por engano não acione a válvula.
- **CORS liberado** (`Access-Control-Allow-Origin: *`), para páginas abertas fora do ESP32.
- **Sem autenticação:** qualquer dispositivo na mesma rede pode enviar comandos (ver limitações).

## Rotas

| Método | Rota | Parâmetros | Efeito |
| --- | --- | --- | --- |
| GET | `/` | — | Página de supervisão embarcada (`dashboard.h`) |
| GET | `/api/telemetria` | — | Leitura completa (abaixo) |
| POST | `/api/armar` | `acao=armar` ou `acao=desarmar` | Chave geral |
| POST | `/api/valvula` | `acao=abrir` ou `acao=fechar` | Válvula solenoide |
| POST | `/api/bomba` | `acao=ligar` ou `acao=desligar` | Bomba |
| POST | `/api/reset` | — | Rearme depois de qualquer parada |
| POST | `/api/silenciar` | — | Silencia o buzzer até o próximo alarme |
| POST | `/api/zerar` | — | Zera o volume da sessão e o alerta de consumo |
| POST | `/api/config` | `limiteVazao`, `tempoMax`, `limiteConsumo`, `autoFechar`, `vazaoMax` | Parâmetros de proteção, gravados na flash |
| POST | `/api/sim` | `acao=torneira`, `vazamento`, `secar`, `nivel` ou `sobrevazao` | Só com `MODO_SIMULACAO 1` |

Os parâmetros vão na URL (`/api/valvula?acao=fechar`). Toda rota de comando responde HTTP 200 com:

```json
{ "ok": false, "msg": "Arme o sistema primeiro" }
```

`ok: false` significa que o comando foi recusado; `msg` explica o motivo. Recusas previstas:

| Situação | Mensagem |
| --- | --- |
| Sistema desarmado (válvula, bomba, rearme) | `Arme o sistema primeiro` |
| Abrir válvula ou ligar bomba com alarme ativo | `Rearme o sistema primeiro` |
| Rearmar/armar com o piso molhado | `Seque o sensor de piso antes de rearmar` |
| Rearmar/armar com o reservatório baixo | `Reservatorio ainda baixo - aguarde encher para rearmar` |
| Valor de `acao` desconhecido | `Acao invalida` |

### Limites aceitos em `/api/config`

| Parâmetro | Unidade | Faixa | Padrão | Significado |
| --- | --- | --- | --- | --- |
| `vazaoMax` | L/min | 0,5–100 | 30 | Acima disso por 2 s: falha de sobrevazão |
| `limiteVazao` | L/min | 0,1–30 | 0,3 | Abaixo disso, considera que não há fluxo |
| `tempoMax` | s | 5–3600 | 30 | Fluxo contínuo máximo antes de fechar |
| `limiteConsumo` | L | 1–100000 | 50 | Volume da sessão que gera alerta |
| `autoFechar` | `1`/`0` | — | `1` | Fechar por fluxo contínuo |

Valores fora da faixa são ajustados ao limite mais próximo.

## `GET /api/telemetria`

```json
{
  "schema_version": "1.0",
  "firmware_version": "1.0.0",
  "device_id": "bancada-principal",
  "session_id": "3f9a1c0b7d2e4a51",
  "sequence": 1287,
  "uptime_ms": 1287043,
  "flow_l_min": 4.120,
  "session_volume_l": 12.348,
  "water_detected": false,
  "valve_reported_state": "aberta",
  "pump_on": true,
  "alarm": false,
  "alarm_cause": "",
  "low_level": false,
  "consumption_alert": false,
  "flow_error": false,
  "needs_rearm": false,
  "armed": true,
  "buzzer": false,
  "continuous_flow_s": 12,
  "quality": "good",
  "simulated": false,
  "cfg": { "limiteVazao": 0.3, "tempoMax": 30, "limiteConsumo": 50, "autoFechar": true, "vazaoMax": 30.0 },
  "sim": { "torneira": false, "vazamento": false },
  "events": [ { "id": 7, "t": 1203, "msg": "Valvula fechada pelo painel" } ]
}
```

| Campo | Tipo | Significado |
| --- | --- | --- |
| `schema_version` | texto | Versão deste contrato (`1.0`) |
| `firmware_version` | texto | Versão do firmware gravado |
| `device_id` | texto | Identidade lógica do ponto de medição |
| `session_id` | texto | Muda a cada boot do ESP32 (16 dígitos hexadecimais aleatórios) |
| `sequence` | inteiro | Cresce a cada ciclo de controle (1 s) dentro da sessão |
| `uptime_ms` | inteiro | Tempo desde o boot, em milissegundos |
| `flow_l_min` | número | Vazão do último ciclo, em L/min |
| `session_volume_l` | número | Volume desde o boot ou desde o último "zerar", em litros |
| `water_detected` | bool | Sensor de piso molhado (já filtrado: 3 s seguidos) |
| `valve_reported_state` | texto | `aberta` ou `fechada` |
| `pump_on` | bool | Bomba ligada |
| `alarm` | bool | Vazamento ou falha ativa; exige rearme |
| `alarm_cause` | texto | Motivo do alarme (sem acentos) |
| `low_level` | bool | Reservatório em nível baixo agora |
| `consumption_alert` | bool | Volume da sessão acima de `limiteConsumo` |
| `flow_error` | bool | Falha de sobrevazão (vazão acima de `vazaoMax`) |
| `needs_rearm` | bool | Parou por nível baixo e aguarda rearme |
| `armed` | bool | Chave geral |
| `buzzer` | bool | Buzzer tocando (alarme ativo e não silenciado) |
| `continuous_flow_s` | inteiro | Há quantos segundos o fluxo está contínuo |
| `quality` | texto | Qualidade da leitura (`good`) |
| `simulated` | bool | Firmware compilado com `MODO_SIMULACAO 1` |
| `cfg` | objeto | Parâmetros de proteção em uso |
| `sim` | objeto | Estado da simulação (torneira e vazamento) |
| `events` | lista | Últimos 10 eventos: `id` crescente na sessão, `t` em segundos desde o boot, `msg` |

O ESP32 não tem relógio de tempo real: o horário de cada leitura é marcado por quem a recebe.

## Regras para quem consome a API

- **Identidade de uma leitura:** `(device_id, session_id, sequence)`. Leituras repetidas ou fora de ordem
  são descartadas; um `session_id` novo indica que o ESP32 reiniciou.
- **Eventos:** o ESP32 guarda só os 10 últimos. Para um histórico maior, acumule pelo `id`, que cresce
  dentro da sessão.
- **Leitura antiga:** sem resposta por 10 s, trate os valores como desatualizados e a válvula como
  desconhecida.
- **Comando confirmado:** `ok: true` significa que o ESP32 aceitou o comando. A posição real da válvula
  é confirmada pela leitura seguinte (`valve_reported_state`).

## Limitações conhecidas

- Sem autenticação nem criptografia (HTTP simples na rede local). Para uso fora de bancada, seria
  necessário um token por requisição e HTTPS ou uma rede isolada.
- Os nomes de `cfg` estão em português e os demais campos em inglês, por compatibilidade com as versões
  anteriores do contrato.
