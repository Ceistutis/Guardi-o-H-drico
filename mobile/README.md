# Guardião Hídrico — app mobile

App em React Native com Expo (SDK 58), TypeScript e Expo Router. Conecta direto ao ESP32 pela rede
Wi-Fi, usando a mesma API do painel Python ([docs/api_esp32.md](../docs/api_esp32.md)).

## Telas

| Aba | Arquivo | Conteúdo |
| --- | --- | --- |
| Painel | `src/app/index.tsx` | Estado, chave geral, instrumentos, comandos e gráfico de vazão |
| Eventos | `src/app/alerts.tsx` | Registro de eventos com hora e tipo |
| Consumo | `src/app/history.tsx` | Volume da sessão, média, pico e amostras dos últimos 10 minutos |
| Parâmetros | `src/app/device.tsx` | Limites de proteção, manutenção, simulação e dados do dispositivo |

## Como funciona

- `src/hooks/use-telemetry.ts` mantém um **store único**: uma só consulta a `GET /api/telemetria` a cada
  2 s alimenta todas as abas (via `useSyncExternalStore`). Detecta reinício do ESP32 pela `session_id`,
  acumula eventos pelo `id` e guarda uma amostra a cada 10 s (últimos 10 minutos).
- Comandos vão por `POST` (`sendCommand`) e a leitura é atualizada logo em seguida.
- `src/components/gh.tsx` reúne os componentes visuais e as regras de apresentação (estado, frases e
  cores), as mesmas do painel Python e da página do ESP32.
- `src/hooks/use-tema.ts`: tema claro/escuro (segue o celular, com troca manual no cabeçalho).

## Executar

```powershell
npm install
$env:EXPO_PUBLIC_ESP_URL = "http://192.168.0.50"   # IP do ESP32 (o Android não resolve guardiao.local)
npx expo start
```

Abra no Expo Go pelo QR code. Celular, computador e ESP32 precisam estar na mesma rede. Se o ESP32 criou
a própria rede, conecte o celular nela e use `http://192.168.4.1` (padrão quando a variável não é definida).

**APK (EAS Build):** `npx eas-cli@latest build -p android --profile preview`. O `app.json` usa o plugin
`expo-build-properties` com `usesCleartextTraffic`, necessário porque o ESP32 só fala HTTP e o
Android 9+ bloqueia HTTP em builds de release.

## Verificar

```powershell
npx tsc --noEmit
npm run lint
npm test
```

Os testes usam Node 24. Contrato e roteiro conjunto: [integração da bancada](../docs/integracao_bancada.md).
