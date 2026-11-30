# Integração da bancada — revisão de 30/11/2026

Base analisada: commit `157eed4` (Gustavo, “Versão Final”). Já contém o firmware,
a API HTTP, o cliente Python com SQLite e o aplicativo conectado ao ESP32.
A integração usa diretamente o contrato [API ESP32 v1](api_esp32.md).

## O que foi ajustado

- Os clientes rejeitam telemetria incompatível, números inválidos e identidade incorreta.
- No aplicativo, uma sequência repetida não renova o horário da leitura. Após 10 s
  sem sequência nova, o equipamento fica offline e a válvula fica desconhecida.
- Falhas HTTP e de rede mantêm os últimos valores como referência, sem habilitar comandos.
- Consultas simultâneas do aplicativo compartilham uma requisição. Comandos têm timeout
  e nunca são repetidos automaticamente quando a resposta é incerta.
- Reinício do ESP limpa a janela de amostras dos clientes. No painel, invalida também
  um comando pendente, impedindo que o estado de inicialização confirme um pedido antigo.
- O painel serializa envio e consulta para evitar confirmação por uma leitura anterior.
- Alarme de sobrevazão não vira sensor de piso molhado no aplicativo.
- Parâmetros do aplicativo acompanham alterações de outro painel enquanto não há edição local.
- `contracts/telemetry-v1.json` é um exemplo compartilhado pelos testes Python e mobile,
  compatível com os campos de `handleTelemetria()` do firmware. Não é uma captura física.

## Conectar as interfaces ao mesmo ESP

Use o IP mostrado no Monitor Serial. O computador e o celular precisam alcançar esse IP.
No modo AP do firmware, conecte ambos ao Wi-Fi do ESP e use `http://192.168.4.1`.
O APK deve ter sido compilado com o endereço correto; a variável `EXPO_PUBLIC_ESP_URL`
é incorporada ao bundle, não alterada remotamente depois da instalação.

Terminal do painel, na raiz:

```powershell
$env:GUARDIAO_FONTE = 'esp'
$env:GUARDIAO_ESP_URL = 'http://192.168.4.1'
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Terminal do aplicativo, em `mobile/`:

```powershell
npm ci
$env:EXPO_PUBLIC_ESP_URL = 'http://192.168.4.1'
npm start
```

Para verificar somente a leitura, sem atuar na bancada:

```powershell
Invoke-RestMethod 'http://192.168.4.1/api/telemetria'
```

Compare `device_id`, `session_id`, vazão, volume, chave geral, bomba e válvula entre
as três interfaces. Uma mudança comandada em uma interface aparece nas outras após
o próximo ciclo de leitura. Faça ensaios de atuação somente com a bancada preparada
e supervisão presencial. A lógica de proteção continua no ESP, mesmo sem clientes.

## Hospedagem e API separada

O Streamlit Community Cloud não alcança o IP privado da bancada por estar na nuvem.
O dashboard publicado anteriormente usa a branch `feat/reformulacao-dashboard`:
enviar mudanças para outra branch não atualiza automaticamente aquele deploy.
Esta revisão não publica comandos físicos na internet nem altera o deploy existente.

Para supervisão remota real, será necessário definir e implementar um serviço autenticado
com comunicação de saída do ESP/gateway (por exemplo, MQTT/TLS). O item
`hydro-guardian-api` está registrado como gitlink, sem `.gitmodules`; o código da API
não está disponível em um clone normal e ainda não pode ser integrado ou validado aqui.
É necessário fornecer seu repositório ou incorporar os fontes com configuração correta.

## Verificação reproduzível

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s app/tests -v
cd mobile
npm run typecheck
npm run lint
npm test
```

Os testes mobile usam Node 24 com remoção nativa dos tipos TypeScript. ESLint foi
configurado com o preset do Expo SDK 58; o comando chama ESLint diretamente porque
o wrapper `expo lint` deste ambiente recusou a versão instalada apesar de compatível.

Há testes de contrato, reinício, sequência repetida, payload inválido, HTTP com erro,
requisições simultâneas e transporte HTTP em loopback nos dois clientes. O servidor
dos testes não aciona hardware. Esses testes não substituem ensaio da maquete,
calibração dos sensores, compilação do firmware ou instalação de um APK no celular.
