# Roteiro de apresentação — cerca de 6 minutos

## Antes de começar

- ESP32 gravado e ligado; IP anotado (Monitor Serial). Sem a maquete montada, grave com `MODO_SIMULACAO 1`.
- Computador e celular na mesma rede do ESP32.
- Painel Python aberto em modo ESP32 (`GUARDIAO_FONTE=esp`) e app aberto no celular.
- Página do ESP32 aberta no navegador (`http://IP_DO_ESP`).

## Roteiro

1. **0:00 — O problema e a ideia (30 s).** Vazamentos desperdiçam água e causam danos. O Guardião mede a
   vazão, detecta anomalias e fecha a válvula sozinho, sem depender de ninguém olhando uma tela.
2. **0:30 — Arquitetura (1 min).** Mostre o diagrama do PDF: sensores e atuadores no ESP32, que toma as
   decisões de segurança e expõe uma API HTTP; três interfaces usam a mesma API.
3. **1:30 — Chave geral (30 s).** O sistema está *DESARMADO*: LED verde piscando, válvula fechada.
   Clique em **Armar sistema**: a válvula abre, a bomba liga, o estado vira *OPERAÇÃO NORMAL*.
4. **2:00 — Medição (40 s).** Abra a torneira (ou *Abrir torneira* na simulação). Mostre a vazão nos três
   painéis ao mesmo tempo, o volume subindo e a barra de fluxo contínuo.
5. **2:40 — Vazamento (1 min).** Molhe o sensor de piso (ou *Simular vazamento*). Em 3 s: válvula fecha,
   bomba desliga, LED vermelho e buzzer. A faixa mostra *ALERTA · VAZAMENTO* com o horário. Tente abrir a
   válvula: recusado. Seque o sensor e clique em **Rearmar sistema**.
6. **3:40 — Sobrevazão (40 s).** *Simular sobrevazão*: *FALHA · SOBREVAZÃO*, LEDs alternando, três bipes.
   Todos os comandos ficam bloqueados, exceto rearmar e silenciar.
7. **4:20 — Reservatório (40 s).** Baixe a boia (ou *Esvaziar reservatório*): a bomba desliga. Ao encher,
   o estado vira *AGUARDANDO REARME*: nada volta sozinho.
8. **5:00 — Histórico e parâmetros (40 s).** No painel Python: registro de eventos, consumo diário salvo
   em SQLite e os parâmetros de proteção (gravados na flash do ESP32). Mostre o modo escuro.
9. **5:40 — Fechamento (20 s).** Limitações e próximos passos (seção final do PDF): calibração na
   bancada, autenticação da API e relógio (NTP).

## Perguntas prováveis

- **E se o Wi-Fi cair?** As proteções continuam no ESP32; os painéis mostram *SEM COMUNICAÇÃO*.
- **Por que HTTP e não MQTT?** Sem servidor intermediário: qualquer navegador fala com o ESP32. Para
  muitos dispositivos ou acesso pela internet, MQTT com um broker seria o próximo passo.
- **Como evita alarme falso?** Filtros: 3 s de piso molhado, 2 leituras de sobrevazão, pulsos com menos de
  2 ms descartados e 1,5 s de leitura ignorada depois de chavear um relé.
