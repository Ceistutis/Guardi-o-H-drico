# Validação

Registro do que foi verificado na versão atual (firmware 1.0.0), como, e do que ainda depende da
bancada física. Testes simulados não substituem a validação com sensores e atuadores reais.

## Executado

| Item | Como | Resultado |
| --- | --- | --- |
| Firmware compila | `arduino-cli compile --fqbn esp32:esp32:esp32 --warnings default`, pacote esp32 3.3.12 | Sem erros nem avisos nos dois modos |
| Uso de memória | Saída do compilador | Flash: 1.019.080 bytes (77%) com sensores reais; 1.020.315 (77%) em simulação. RAM: 50.328 bytes (15%) |
| Testes do painel | `python -m unittest` (Python 3.14.10) | 22 testes passaram |
| Tipos do app | `npx tsc --noEmit` (TypeScript 6.0.3) | Sem erros |
| Ponta a ponta | ESP32 simulado em Python servindo a página real de `dashboard.h` e a API; painel Python em modo ESP32; app no Expo web; navegador Edge automatizado (Playwright) | 10 de 10 verificações (abaixo) |
| Capturas de tela | Mesmo ambiente, larguras de 1280 px e 400 px, temas claro e escuro | Revisadas visualmente; em [img/](img/) |

Verificações de ponta a ponta:

1. A página embarcada lê `GET /api/telemetria` e mostra *OPERAÇÃO NORMAL*.
2. A página embarcada mostra a versão do firmware.
3. *Fechar válvula* na página envia `POST` e a leitura seguinte confirma *VÁLVULA FECHADA*.
4. Em falha de sobrevazão, a página mostra *FALHA · SOBREVAZÃO*.
5. Na falha, os comandos ficam bloqueados (exceto rearmar e silenciar).
6. O painel Python mostra *OPERAÇÃO NORMAL*.
7. O painel Python mostra *FALHA · SOBREVAZÃO*.
8. O painel Python mostra *DESARMADO*.
9. O app mostra *OPERAÇÃO NORMAL*.
10. Nenhum erro de JavaScript na página embarcada nem no app.

Também verificado: comandos por `GET` recebem 404; chave geral, nível baixo e rearme com um clique na
demonstração da página embarcada; modo escuro nas três interfaces, com a escolha preservada ao recarregar.

## Pendente na bancada física

- [ ] Calibrar `PULSOS_POR_LITRO` com volume conhecido.
- [ ] Confirmar polaridade dos relés, do sensor de piso (FC-37) e da boia.
- [ ] Confirmar que fechar/abrir a válvula não gera falha de sobrevazão (filtros de ruído) e que o rearme
      funciona com um clique; instalar o diodo de proteção na solenoide.
- [ ] Testar cada proteção com água: piso molhado, fluxo contínuo, sobrevazão e nível baixo.
- [ ] Testar o app em APK de release no Android (acesso HTTP ao ESP32).
- [ ] Testar queda e retorno do Wi-Fi com o sistema armado.

Ao executar um ensaio, registre a data, a versão do firmware, o commit, as condições e o resultado na wiki.
