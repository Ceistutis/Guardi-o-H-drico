# Colaboração

## Fluxo simples

1. Escolha uma tarefa no ClickUp e consulte as decisões na wiki.
2. Atualize sua cópia da branch principal antes de começar.
3. Crie uma branch: `feat/nome`, `fix/nome` ou `docs/nome`.
4. Faça commits pequenos com uma descrição clara.
5. Abra um pull request explicando a mudança, a tarefa relacionada e como foi validada.
6. Revise e integre a mudança à branch principal.

## Documentação

- Registre ferramentas, dependências e comandos de execução na pasta correspondente.
- Mantenha diagramas, pinagem e contrato de dados alinhados ao código.
- Publique decisões e evidências relevantes na wiki.
- Diferencie testes simulados de validação física na bancada.
- Registre versão do código, condições e resultado dos ensaios.

## Antes de abrir o pull request

- Painel: `.\.venv\Scripts\python.exe -m unittest` (todos os testes devem passar).
- App: `npx tsc --noEmit` dentro de `mobile/`.
- Firmware: compilar sem avisos (`arduino-cli compile --fqbn esp32:esp32:esp32 --warnings default firmware/GuardiaoHidrico`)
  nos dois modos (`MODO_SIMULACAO 0` e `1`).
- Mudou a API do ESP32? Atualize [docs/api_esp32.md](docs/api_esp32.md) e os três clientes (página embarcada,
  `app/adapters/esp_http_source.py` e `mobile/src/hooks/use-telemetry.ts`).

## Configurações locais

Credenciais, senhas de Wi-Fi, tokens e configurações locais devem ficar fora do Git.
Quando houver configuração necessária, adicione um arquivo de exemplo com valores fictícios e documente seu uso.
