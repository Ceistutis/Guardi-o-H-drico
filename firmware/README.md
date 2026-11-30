# Firmware do ESP32

Código em [`GuardiaoHidrico/`](GuardiaoHidrico/):

| Arquivo | Conteúdo |
| --- | --- |
| `GuardiaoHidrico.ino` | Leitura dos sensores, proteções, chave geral, sinalização, Wi-Fi e API HTTP |
| `dashboard.h` | Página de supervisão servida em `GET /` (HTML, CSS e JavaScript na flash) |
| `secrets.example.h` | Modelo das credenciais Wi-Fi. Copie para `secrets.h` (ignorado pelo git) |

## Hardware e pinagem

| Função | Componente | GPIO | Observação |
| --- | --- | --- | --- |
| Vazão | YF-S201 | 34 | Sinal pelo divisor 10 kΩ/20 kΩ (5 V → 3,3 V); interrupção na borda de descida |
| Água no piso | FC-37, saída D0 | 27 | LOW = molhado |
| Nível do reservatório | Boia (contato ao GND) | 25 | `INPUT_PULLUP`; LOW = nível baixo |
| Válvula solenoide NF | Relé 1 | 26 | Energizada = aberta |
| Bomba | Relé 2 | 33 | |
| Buzzer ativo | — | 32 | Liga/desliga (não toca melodias) |
| LED verde / vermelho | — | 14 / 12 | |

Polaridades (`RELE_ATIVO_EM_LOW`, `AGUA_MOLHADO`, `BOIA_NIVEL_BAIXO`) e calibração (`PULSOS_POR_LITRO`,
~450 no YF-S201) ficam no topo do `.ino`.

**Recomendado para reduzir ruído elétrico:** diodo 1N4007 em antiparalelo com a bobina da solenoide (e
da bomba, se for de corrente contínua), capacitor de 100 nF entre o sinal do sensor de vazão e o GND
perto do ESP32, e o fio do sensor afastado dos fios de potência.

## Compilar e gravar

1. Arduino IDE 2 com o pacote **esp32 da Espressif** (testado com 3.3.12), placa **ESP32 Dev Module**.
   Não há bibliotecas extras: `WiFi`, `WebServer`, `ESPmDNS` e `Preferences` acompanham o pacote.
2. Copie `secrets.example.h` para `secrets.h` e preencha a rede Wi-Fi (opcionalmente, a senha da rede própria).
3. `MODO_SIMULACAO 1` testa só com a placa no USB; `0` usa os sensores reais.
4. Grave e abra o Monitor Serial (115200): ele mostra a versão, o IP e um log por segundo.

Linha de comando: `arduino-cli compile --fqbn esp32:esp32:esp32 firmware/GuardiaoHidrico`.

## Funcionamento

**Laço principal** (`loop`, sem bloqueios): atende o servidor HTTP, amostra o sensor de piso a cada
50 ms, roda o ciclo de controle a cada 1 s, atualiza LEDs/buzzer e lê comandos do Serial.

**Estados**

| Estado | Como entra | Como sai |
| --- | --- | --- |
| Desarmado | Ao ligar; botão Desarmar | Armar (piso seco e reservatório com nível) |
| Armado, operação normal | Armar ou rearmar | Qualquer proteção ou Desarmar |
| Vazamento | Piso molhado 3 s, ou fluxo contínuo > `tempoMax` | Rearme |
| Falha de sobrevazão | Vazão > `vazaoMax` por 2 leituras seguidas | Rearme |
| Nível baixo / aguardando rearme | Boia indica nível baixo | Reservatório normaliza e rearme |

Desarmado, o ESP32 só mede: válvula fechada, bomba desligada e nenhuma proteção atua.

**Filtros contra leituras falsas**

- Sensor de piso: precisa de 60 amostras molhadas seguidas (3 s); uma leitura seca zera a contagem.
- Sensor de vazão: pulsos com menos de 2 ms de intervalo são descartados (a 30 L/min o intervalo real é ~4,4 ms).
- Chaveamento de relé: a vazão é ignorada por 1,5 s depois de qualquer mudança da válvula ou da bomba.
- Sobrevazão: exige 2 leituras seguidas acima do máximo.

**Sinalização**

| Situação | LED verde | LED vermelho | Buzzer |
| --- | --- | --- | --- |
| Desarmado | Piscando | Apagado | Mudo |
| Armado, normal | Aceso | Apagado | Mudo |
| Nível baixo, consumo alto ou aguardando rearme | Apagado | Piscando | Mudo |
| Vazamento | Apagado | Aceso | Bipe a cada 0,5 s |
| Falha de sobrevazão | Alternando com o vermelho | Alternando | Três bipes rápidos e pausa |

**Parâmetros persistentes:** `vazaoMax`, `limiteVazao`, `tempoMax`, `limiteConsumo` e `autoFechar` ficam
na flash (NVS, via `Preferences`) e sobrevivem a desligar a placa.

**Wi-Fi:** tenta a rede de `secrets.h` por 15 s; se falhar, cria a rede `GuardiaoHidrico` (modo AP,
`http://192.168.4.1`). Em ambos os casos anuncia `http://guardiao.local` por mDNS.

## API

Leitura em `GET /api/telemetria` e comandos por `POST`. Contrato completo em [docs/api_esp32.md](../docs/api_esp32.md).

## Monitor Serial (115200)

| Tecla | Ação |
| --- | --- |
| `a` | Armar / desarmar |
| `r` | Rearmar |
| `t` `v` `s` `n` `x` | Simulação: torneira, vazamento, secar sensor, nível, sobrevazão (só com `MODO_SIMULACAO 1`) |

## Validação na bancada (pendente)

- [ ] Calibrar `PULSOS_POR_LITRO` com um volume conhecido (ex.: 1 L em recipiente graduado).
- [ ] Confirmar a polaridade dos relés, do FC-37 e da boia.
- [ ] Testar: armar, vazamento pelo piso, fluxo contínuo, sobrevazão, nível baixo e rearme.
- [ ] Confirmar que fechar a válvula não gera falha de sobrevazão (filtros de ruído).
