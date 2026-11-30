
/*
  =====================================================================
   GUARDIÃO HÍDRICO INTELIGENTE — Firmware ESP32
   Projeto A3 · Sistemas Automatizados · Universidade São Judas Tadeu
  =====================================================================
   Responsabilidades deste firmware
    - Medir a vazão (YF-S201, por interrupção) e acumular o volume da sessão.
    - Chave geral: o sistema liga DESARMADO e só aciona válvula/bomba depois de armado.
    - Proteções locais (funcionam mesmo sem nenhum painel aberto):
        1) água no sensor de piso (FC-37) por 3 s        -> vazamento: fecha tudo
        2) fluxo contínuo acima do tempo configurado      -> vazamento: fecha tudo
        3) vazão acima do máximo do circuito por 2 s      -> falha: fecha tudo
        4) reservatório em nível baixo (boia)             -> desliga a bomba
        5) consumo acima do limite                        -> só alerta
      Toda parada exige REARME manual pelo painel ou pelo Monitor Serial.
    - Sinalização: LED verde, LED vermelho e buzzer ativo.
    - Wi-Fi: conecta na rede configurada ou cria a própria (modo AP).
    - Servidor HTTP: página de supervisão embarcada (dashboard.h) e API JSON
      usada pelo painel Python e pelo app mobile (ver docs/api_esp32.md).

   Placa na Arduino IDE: "ESP32 Dev Module" (pacote esp32 da Espressif).
   Bibliotecas: apenas as que acompanham o pacote ESP32.

   Teste sem sensores: MODO_SIMULACAO 1. Com a maquete montada: MODO_SIMULACAO 0.
  =====================================================================
*/

#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include "dashboard.h"

// Credenciais do Wi-Fi ficam fora do git: copie secrets.example.h para secrets.h
#if __has_include("secrets.h")
#include "secrets.h"
#else
#define WIFI_SSID_CFG  "SUA_REDE"
#define WIFI_SENHA_CFG ""
#endif
#ifndef AP_SENHA_CFG
#define AP_SENHA_CFG   "agua1234"            // senha da rede própria (modo AP); troque em secrets.h
#endif

#define FIRMWARE_VERSAO "1.0.0"

// ============================ CONFIGURAÇÃO ============================

#define MODO_SIMULACAO 0      // 1 = sensores simulados (teste sem hardware) | 0 = sensores reais

// Wi-Fi: tenta a rede de secrets.h por 15 s; se falhar, cria a rede própria
// "GuardiaoHidrico" (modo AP), acessível em http://192.168.4.1
const char* WIFI_SSID  = WIFI_SSID_CFG;
const char* WIFI_SENHA = WIFI_SENHA_CFG;
const char* AP_SSID   = "GuardiaoHidrico";
const char* AP_SENHA  = AP_SENHA_CFG;        // mínimo 8 caracteres
const char* NOME_MDNS = "guardiao";          // → http://guardiao.local
const char* DEVICE_ID = "bancada-principal";  // identidade lógica informada na telemetria

// Pinos (iguais ao diagrama de ligações)
const int PIN_VAZAO        = 34;  // YF-S201 (sinal pelo divisor 10k/20k)
const int PIN_AGUA         = 27;  // Sensor de água FC-37, saída D0
const int PIN_BOIA         = 25;  // Boia: contato entre o pino e o GND
const int PIN_RELE_VALVULA = 26;  // Relé 1 → válvula solenoide
const int PIN_RELE_BOMBA   = 33;  // Relé 2 → bomba
const int PIN_BUZZER       = 32;
const int PIN_LED_OK       = 14;  // verde
const int PIN_LED_ALERTA   = 12;  // vermelho

// Ajustes de hardware — se algo funcionar "ao contrário", troque aqui:
const bool RELE_ATIVO_EM_LOW = false;  // false: o módulo relé desta montagem liga com HIGH
const int  AGUA_MOLHADO      = LOW;    // FC-37: a saída D0 vai para LOW quando molha
const int  BOIA_NIVEL_BAIXO  = LOW;    // INPUT_PULLUP: contato aberto lê HIGH, fechado lê LOW.
                                       // LOW = boia fechada = nível baixo nesta montagem.
const float PULSOS_POR_LITRO = 450.0;  // YF-S201: ~450 pulsos por litro (calibrar na bancada)

// Valores padrão (podem ser mudados pela dashboard e ficam salvos)
const float PADRAO_LIMITE_VAZAO   = 0.3;   // L/min — abaixo disso considera "sem fluxo"
const int   PADRAO_TEMPO_MAX      = 30;    // s de fluxo contínuo até fechar (curto p/ demonstração)
const float PADRAO_LIMITE_CONSUMO = 50.0;  // L — só gera alerta, não fecha
const float PADRAO_VAZAO_MAX      = 30.0;  // L/min — acima disso: ERRO, desliga tudo (YF-S201 mede até ~30)

// ======================================================================

WebServer server(80);
Preferences prefs;

// Estado do sistema
volatile uint32_t pulsos = 0;
float  vazaoLmin = 0;
double litrosTotal = 0;
bool valvulaAberta = false, bombaLigada = false;
bool alarme = false, silenciado = false, alertaConsumo = false;
bool erroVazao = false;               // vazão passou do máximo suportado pelo circuito
bool armado = false;                  // chave geral: desarmado, nada é acionado (começa desarmado)
bool aguardaRearme = false;           // parou por nível baixo: só volta com rearme manual
int  leiturasAcimaMax = 0;            // filtro: sobrevazão precisa de 2 leituras seguidas
volatile unsigned long ultimoPulsoUs = 0;
unsigned long ruidoAte = 0;           // até quando ignorar o sensor após chavear um relé
bool molhado = false, nivelBaixo = false;
bool bombaDesejada = true;            // o usuário quer a bomba ligada?
String causa = "";
unsigned long fluxoDesde = 0;          // millis() em que o fluxo contínuo começou (0 = sem fluxo)
unsigned long ultimoCalculo = 0;

// Configuração
float cfgLimiteVazao, cfgLimiteConsumo;
int   cfgTempoMax;
bool  cfgAutoFechar;
float cfgVazaoMax;

// Simulação
bool simTorneira = false, simVazamento = false, simMolhado = false, simNivelBaixo = false;
bool simSobrevazao = false;
unsigned long simMolharEm = 0;
float simResto = 0;

// Telemetria (contrato v1): sessão muda a cada boot, sequência cresce a cada ciclo
char sessionId[17] = "";
uint32_t sequencia = 0;
uint32_t proximoEventoId = 1;

// Registro de eventos (últimos 10)
struct Evento { uint32_t id; unsigned long t; String msg; };
Evento eventos[10];
int nEventos = 0;

void registrar(const String& msg) {
  if (nEventos == 10) {
    for (int i = 1; i < 10; i++) eventos[i - 1] = eventos[i];
    nEventos = 9;
  }
  eventos[nEventos++] = { proximoEventoId++, millis() / 1000, msg };
  Serial.println("[EVENTO] " + msg);
}

// ---------------------------- Atuadores ----------------------------

// A bobina da solenoide/bomba gera um pico ao chavear que chega ao fio do sensor de vazão
// como pulsos falsos. Por isso, após cada troca de relé, a vazão é ignorada por 1,5 s.
const unsigned long JANELA_RUIDO_MS = 1500;

void escreveRele(int pino, bool ligado) {
  digitalWrite(pino, (ligado != RELE_ATIVO_EM_LOW) ? HIGH : LOW);
}

void setValvula(bool aberta) {          // válvula NF: energizada = aberta
  if (aberta != valvulaAberta) ruidoAte = millis() + JANELA_RUIDO_MS;
  valvulaAberta = aberta;
  escreveRele(PIN_RELE_VALVULA, aberta);
}

void setBomba(bool ligada) {
  if (ligada != bombaLigada) ruidoAte = millis() + JANELA_RUIDO_MS;
  bombaLigada = ligada;
  escreveRele(PIN_RELE_BOMBA, ligada);
}

// Vazão acima do que o circuito suporta: desliga tudo e entra em modo de erro.
// Reaproveita o alarme (bloqueia abrir/ligar e exige rearme) e adiciona sinalização própria.
void disparaErroVazao(float vazao) {
  if (erroVazao) return;
  erroVazao = true;
  alarme = true;
  silenciado = false;
  causa = "Vazao de " + String(vazao, 1) + " L/min acima do maximo (" + String(cfgVazaoMax, 1) + " L/min)";
  setValvula(false);
  setBomba(false);
  registrar("ERRO: " + causa + " - tudo desligado");
}

void disparaVazamento(const String& motivo) {
  if (alarme) return;
  alarme = true;
  silenciado = false;
  causa = motivo;
  setValvula(false);
  setBomba(false);
  registrar("VAZAMENTO: " + motivo + " - valvula fechada");
}

// ---------------------------- Sensores ----------------------------

void IRAM_ATTR isrVazao() {
  unsigned long agora = micros();
  if (agora - ultimoPulsoUs < 2000) return;   // < 2 ms: ruído elétrico, não é água
  ultimoPulsoUs = agora;
  pulsos = pulsos + 1;                        // (C++20: evita ++ em volatile)
}

bool lerMolhado() {
#if MODO_SIMULACAO
  return simMolhado;
#else
  return digitalRead(PIN_AGUA) == AGUA_MOLHADO;
#endif
}

bool lerNivelBaixo() {
#if MODO_SIMULACAO
  return simNivelBaixo;
#else
  return digitalRead(PIN_BOIA) == BOIA_NIVEL_BAIXO;
#endif
}

uint32_t pegarPulsos(float dt) {
#if MODO_SIMULACAO
  // Gera pulsos como se a água estivesse passando pelo sensor
  float q = 0;
  if (valvulaAberta && bombaLigada) {
    if (simTorneira)  q += 4.0;   // torneira aberta ≈ 4 L/min
    if (simVazamento) q += 0.8;   // vazamento ≈ 0,8 L/min
    if (simSobrevazao) q += cfgVazaoMax + 5.0;  // força o erro de vazão máxima
    if (q > 0) q += random(-15, 16) / 100.0;
  }
  float p = q / 60.0 * PULSOS_POR_LITRO * dt + simResto;
  uint32_t n = (uint32_t)p;
  simResto = p - n;
  return n;
#else
  noInterrupts();
  uint32_t n = pulsos;
  pulsos = 0;
  interrupts();
  return n;
#endif
}

// ---------------------------- Lógica principal (1x por segundo) ----------------------------
unsigned long ultimaAmostraAgua = 0;
int  contMolhado   = 0;
bool aguaFiltrada  = false;

void amostraAgua() {
  if (millis() - ultimaAmostraAgua < 50) return;   // lê a cada 50 ms
  ultimaAmostraAgua = millis();
  if (lerMolhado()) {
    if (contMolhado < 60) contMolhado++;
  } else {
    contMolhado = 0;                               // qualquer leitura "seca" zera
  }
  aguaFiltrada = contMolhado >= 60;                // 60 × 50 ms = 3 s seguidos
}
void cicloControle() {
  unsigned long agora = millis();
  float dt = (agora - ultimoCalculo) / 1000.0;
  if (dt < 1.0) return;
  ultimoCalculo = agora;
  sequencia++;

  // 1) Vazão e consumo
  uint32_t n = pegarPulsos(dt);
  bool emRuido = (long)(ruidoAte - agora) > 0;
  if (emRuido) n = 0;                       // relé acabou de chavear: leitura não confiável
  float litros = n / PULSOS_POR_LITRO;
  litrosTotal += litros;
  vazaoLmin = litros / dt * 60.0;

#if MODO_SIMULACAO
  if (simMolharEm && agora >= simMolharEm) { simMolhado = true; simMolharEm = 0; }
#endif

  // Desarmado: só mede e acompanha os sensores; nenhuma proteção aciona nada.
  if (!armado) {
    molhado = aguaFiltrada;
    nivelBaixo = lerNivelBaixo();
    fluxoDesde = 0;
    leiturasAcimaMax = 0;
    Serial.printf("[DESARMADO] vazao=%.2f L/min | total=%.3f L | molhado=%d | nivelBaixo=%d\n",
                  vazaoLmin, litrosTotal, molhado, nivelBaixo);
    return;
  }

  // 1b) Vazão acima do máximo do circuito → falha, desliga tudo
  if (!emRuido && vazaoLmin > cfgVazaoMax) {
    if (++leiturasAcimaMax >= 2) disparaErroVazao(vazaoLmin);   // 2 s seguidos acima do máximo
  } else {
    leiturasAcimaMax = 0;
  }

  // 2) Sensor de água no piso (filtrado: 3 s seguidos molhado)
  molhado = aguaFiltrada;
  if (molhado) disparaVazamento("Agua detectada no sensor de piso");

  // 3) Fluxo contínuo
  if (vazaoLmin > cfgLimiteVazao) {
    if (fluxoDesde == 0) fluxoDesde = agora;
    if (cfgAutoFechar && agora - fluxoDesde > (unsigned long)cfgTempoMax * 1000UL)
      disparaVazamento("Fluxo continuo por mais de " + String(cfgTempoMax) + "s");
  } else {
    fluxoDesde = 0;
  }

  // 4) Consumo acima do limite (só alerta)
  if (!alertaConsumo && litrosTotal > cfgLimiteConsumo) {
    alertaConsumo = true;
    registrar("Consumo passou de " + String(cfgLimiteConsumo, 0) + " L");
  }

  // 5) Nível do reservatório
  bool nb = lerNivelBaixo();
  if (nb && !nivelBaixo) {
    nivelBaixo = true;
    aguardaRearme = true;                   // qualquer parada exige rearme manual
    setBomba(false);
    registrar("Nivel baixo no reservatorio - bomba desligada");
  } else if (!nb && nivelBaixo) {
    nivelBaixo = false;
    registrar("Reservatorio normalizado - rearme para religar");
  }

  // Log no Serial
  Serial.printf("vazao=%.2f L/min | total=%.3f L | valvula=%s | bomba=%s | molhado=%d | nivelBaixo=%d | alarme=%d\n",
                vazaoLmin, litrosTotal, valvulaAberta ? "ABERTA" : "FECHADA", bombaLigada ? "ON" : "OFF",
                molhado, nivelBaixo, alarme);
}

// ---------------------------- Sinal sonoro do erro de vazão ----------------------------
// Buzzer ativo só liga/desliga, então o erro usa um ritmo próprio, diferente do alarme
// de vazamento (que bipa a cada 0,5 s): três bipes rápidos e uma pausa, em loop.
bool bipeErro() {
  unsigned long fase = millis() % 1400;          // ciclo de 1,4 s
  return fase < 900 && (fase % 300) < 150;       // 3 × (150 ms ligado, 150 ms desligado) + pausa
}

// Buzzer intermitente e LEDs (roda o tempo todo, sem travar o código)
void atualizaSinais() {
  if (!armado) {                           // desarmado: verde piscando, resto apagado
    digitalWrite(PIN_LED_OK, (millis() / 500) % 2 ? HIGH : LOW);
    digitalWrite(PIN_LED_ALERTA, LOW);
    digitalWrite(PIN_BUZZER, LOW);
    return;
  }
  if (erroVazao) {                         // falha: LEDs alternados + bipes rápidos
    bool alterna = (millis() / 300) % 2;
    digitalWrite(PIN_LED_OK, alterna ? HIGH : LOW);
    digitalWrite(PIN_LED_ALERTA, alterna ? LOW : HIGH);
    digitalWrite(PIN_BUZZER, (!silenciado && bipeErro()) ? HIGH : LOW);
    return;
  }
  bool pisca = (millis() / 500) % 2;
  bool buzzerAtivo = alarme && !silenciado;
  digitalWrite(PIN_BUZZER, buzzerAtivo && pisca ? HIGH : LOW);
  digitalWrite(PIN_LED_ALERTA, alarme ? HIGH : ((nivelBaixo || aguardaRearme || alertaConsumo) ? pisca : LOW));
  digitalWrite(PIN_LED_OK, (!alarme && !nivelBaixo && !aguardaRearme) ? HIGH : LOW);
}

// ---------------------------- Configuração salva ----------------------------

void carregarConfig() {
  prefs.begin("guardiao", true);
  cfgLimiteVazao   = prefs.getFloat("limVaz", PADRAO_LIMITE_VAZAO);
  cfgTempoMax      = prefs.getInt("tempo", PADRAO_TEMPO_MAX);
  cfgLimiteConsumo = prefs.getFloat("limCon", PADRAO_LIMITE_CONSUMO);
  cfgAutoFechar    = prefs.getBool("auto", true);
  cfgVazaoMax      = prefs.getFloat("vazMax", PADRAO_VAZAO_MAX);
  prefs.end();
}

void salvarConfig() {
  prefs.begin("guardiao", false);
  prefs.putFloat("limVaz", cfgLimiteVazao);
  prefs.putInt("tempo", cfgTempoMax);
  prefs.putFloat("limCon", cfgLimiteConsumo);
  prefs.putBool("auto", cfgAutoFechar);
  prefs.putFloat("vazMax", cfgVazaoMax);
  prefs.end();
}

// ---------------------------- Servidor web ----------------------------

String jsonEscapa(const String& s) {
  String o;
  for (unsigned int i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c == '"' || c == '\\') o += '\\';
    o += c;
  }
  return o;
}

void responder(int codigo, const String& json) {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Cache-Control", "no-store");
  server.send(codigo, "application/json; charset=utf-8", json);
}

void responderMsg(bool ok, const String& msg) {
  responder(200, String("{\"ok\":") + (ok ? "true" : "false") + ",\"msg\":\"" + jsonEscapa(msg) + "\"}");
}

// GET /api/telemetria — leitura completa no contrato v1 (docs/api_esp32.md).
// Única fonte de leitura: usada pela página embarcada, pelo painel Python e pelo app.
void handleTelemetria() {
  unsigned long agora = millis();
  String j;
  j.reserve(1500);
  j += "{\"schema_version\":\"1.0\",\"firmware_version\":\"" FIRMWARE_VERSAO "\",\"device_id\":\""; j += DEVICE_ID;
  j += "\",\"session_id\":\""; j += sessionId;
  j += "\",\"sequence\":"; j += sequencia;
  j += ",\"uptime_ms\":"; j += agora;
  j += ",\"flow_l_min\":"; j += String(vazaoLmin, 3);
  j += ",\"session_volume_l\":"; j += String(litrosTotal, 3);
  j += ",\"water_detected\":"; j += molhado ? "true" : "false";
  j += ",\"valve_reported_state\":\""; j += valvulaAberta ? "aberta" : "fechada";
  j += "\",\"pump_on\":"; j += bombaLigada ? "true" : "false";
  j += ",\"alarm\":"; j += alarme ? "true" : "false";
  j += ",\"alarm_cause\":\""; j += jsonEscapa(causa);
  j += "\",\"low_level\":"; j += nivelBaixo ? "true" : "false";
  j += ",\"consumption_alert\":"; j += alertaConsumo ? "true" : "false";
  j += ",\"flow_error\":"; j += erroVazao ? "true" : "false";
  j += ",\"needs_rearm\":"; j += aguardaRearme ? "true" : "false";
  j += ",\"armed\":"; j += armado ? "true" : "false";
  j += ",\"buzzer\":"; j += (alarme && !silenciado) ? "true" : "false";
  j += ",\"continuous_flow_s\":"; j += fluxoDesde ? (agora - fluxoDesde) / 1000 : 0;
  j += ",\"quality\":\"good\",\"simulated\":"; j += MODO_SIMULACAO ? "true" : "false";
  j += ",\"cfg\":{\"limiteVazao\":"; j += String(cfgLimiteVazao, 1);
  j += ",\"tempoMax\":"; j += cfgTempoMax;
  j += ",\"limiteConsumo\":"; j += String(cfgLimiteConsumo, 0);
  j += ",\"autoFechar\":"; j += cfgAutoFechar ? "true" : "false";
  j += ",\"vazaoMax\":"; j += String(cfgVazaoMax, 1);
  j += "},\"sim\":{\"torneira\":"; j += simTorneira ? "true" : "false";
  j += ",\"vazamento\":"; j += simVazamento ? "true" : "false"; j += "}";
  j += ",\"events\":[";
  for (int i = 0; i < nEventos; i++) {
    if (i) j += ",";
    j += "{\"id\":"; j += eventos[i].id; j += ",\"t\":"; j += eventos[i].t;
    j += ",\"msg\":\""; j += jsonEscapa(eventos[i].msg); j += "\"}";
  }
  j += "]}";
  responder(200, j);
}

void handleValvula() {
  if (!armado) return responderMsg(false, "Arme o sistema primeiro");
  String a = server.arg("acao");
  if (a == "abrir") {
    if (alarme) return responderMsg(false, "Rearme o sistema primeiro");
    setValvula(true);
    registrar("Valvula aberta pelo painel");
    responderMsg(true, "Valvula aberta");
  } else if (a == "fechar") {
    setValvula(false);
    registrar("Valvula fechada pelo painel");
    responderMsg(true, "Valvula fechada");
  } else {
    responderMsg(false, "Acao invalida");
  }
}

void handleBomba() {
  if (!armado) return responderMsg(false, "Arme o sistema primeiro");
  String a = server.arg("acao");
  if (a == "ligar") {
    if (alarme || nivelBaixo || aguardaRearme) return responderMsg(false, "Rearme o sistema primeiro");
    bombaDesejada = true;
    setBomba(true);
    registrar("Bomba ligada pelo painel");
    responderMsg(true, "Bomba ligada");
  } else if (a == "desligar") {
    bombaDesejada = false;
    setBomba(false);
    registrar("Bomba desligada pelo painel");
    responderMsg(true, "Bomba desligada");
  } else {
    responderMsg(false, "Acao invalida");
  }
}

// Volta à operação depois de qualquer parada. Retorna "" se deu certo, ou o motivo da recusa.
String rearmar(const char* origem) {
  if (lerMolhado()) return "Seque o sensor de piso antes de rearmar";
  if (lerNivelBaixo()) return "Reservatorio ainda baixo - aguarde encher para rearmar";
  alarme = false;
  erroVazao = false;
  aguardaRearme = false;
  causa = "";
  silenciado = false;
  fluxoDesde = 0;
  leiturasAcimaMax = 0;
  molhado = false;
  contMolhado = 0;
  aguaFiltrada = false;
  setValvula(true);
  if (bombaDesejada) setBomba(true);
  registrar(String("Sistema rearmado") + origem);
  return "";
}

// Chave geral. Armar faz as mesmas verificações do rearme e liga tudo.
String armar() {
  if (armado) return "";
  armado = true;
  String erro = rearmar(" - sistema armado");
  if (erro.length()) armado = false;
  return erro;
}

void desarmar(const char* origem) {
  armado = false;
  alarme = false; erroVazao = false; aguardaRearme = false; causa = ""; silenciado = false;
  fluxoDesde = 0; leiturasAcimaMax = 0;
  setValvula(false);
  setBomba(false);
  registrar(String("Sistema desarmado") + origem + " - valvula fechada, bomba desligada");
}

void handleArmar() {
  String a = server.arg("acao");
  if (a == "desarmar") {
    desarmar(" pelo painel");
    return responderMsg(true, "Sistema desarmado");
  }
  if (a != "armar") return responderMsg(false, "Acao invalida");
  String erro = armar();
  if (erro.length()) return responderMsg(false, erro);
  responderMsg(true, "Sistema armado");
}

void handleReset() {
  if (!armado) return responderMsg(false, "Arme o sistema primeiro");
  String erro = rearmar(" - valvula reaberta");
  if (erro.length()) return responderMsg(false, erro);
  responderMsg(true, "Sistema rearmado");
}

void handleSilenciar() {
  silenciado = true;
  responderMsg(true, "Alarme silenciado");
}

void handleZerar() {
  litrosTotal = 0;
  alertaConsumo = false;
  registrar("Consumo zerado");
  responderMsg(true, "Consumo zerado");
}

void handleConfig() {
  if (server.hasArg("limiteVazao"))   cfgLimiteVazao   = constrain(server.arg("limiteVazao").toFloat(), 0.1f, 30.0f);
  if (server.hasArg("tempoMax"))      cfgTempoMax      = constrain((int)server.arg("tempoMax").toInt(), 5, 3600);
  if (server.hasArg("limiteConsumo")) cfgLimiteConsumo = constrain(server.arg("limiteConsumo").toFloat(), 1.0f, 100000.0f);
  if (server.hasArg("autoFechar"))    cfgAutoFechar    = server.arg("autoFechar") == "1";
  if (server.hasArg("vazaoMax"))      cfgVazaoMax      = constrain(server.arg("vazaoMax").toFloat(), 0.5f, 100.0f);
  salvarConfig();
  registrar("Configuracao alterada");
  responderMsg(true, "Configuracao salva");
}

// Ações de simulação, compartilhadas pela API e pelo Monitor Serial. Retorna false se recusada.
bool executarSim(const String& a, String& msg) {
#if MODO_SIMULACAO
  if (erroVazao && a != "secar") { msg = "Sistema em erro de vazao - rearme primeiro"; return false; }
  if (a == "torneira") {
    simTorneira = !simTorneira;
    msg = simTorneira ? "Torneira aberta" : "Torneira fechada";
  } else if (a == "vazamento") {
    simVazamento = !simVazamento;
    simMolharEm = simVazamento ? millis() + 4000 : 0;   // a água "pinga" no sensor em 4 s
    msg = simVazamento ? "Vazamento iniciado - agua pinga no sensor em 4s" : "Vazamento interrompido";
  } else if (a == "sobrevazao") {
    simSobrevazao = true;
    msg = "Vazao acima do maximo simulada";
  } else if (a == "secar") {
    simMolhado = false; simMolharEm = 0; simVazamento = false; simSobrevazao = false;
    msg = "Sensor seco";
  } else if (a == "nivel") {
    simNivelBaixo = !simNivelBaixo;
    msg = simNivelBaixo ? "Nivel baixo simulado" : "Reservatorio cheio";
  } else {
    msg = "Acao desconhecida";
    return false;
  }
  return true;
#else
  msg = "Simulacao desativada (MODO_SIMULACAO 0)";
  return false;
#endif
}

void handleSim() {
  String msg;
  bool ok = executarSim(server.arg("acao"), msg);
  responderMsg(ok, msg);
}

void handleRaiz() {
  server.send_P(200, "text/html; charset=utf-8", DASHBOARD_HTML);
}

void iniciarWiFi() {
  bool conectado = false;
  if (String(WIFI_SSID) != "SUA_REDE") {
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_SENHA);
    Serial.printf("Conectando em \"%s\"", WIFI_SSID);
    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < 15000) { delay(500); Serial.print("."); }
    Serial.println();
    conectado = WiFi.status() == WL_CONNECTED;
  }
  if (conectado) {
    Serial.println("Wi-Fi conectado! Abra no navegador:");
    Serial.println("  http://" + WiFi.localIP().toString());
  } else {
    WiFi.mode(WIFI_AP);
    WiFi.softAP(AP_SSID, AP_SENHA);
    Serial.printf("Rede propria criada: \"%s\" (senha %s)\n", AP_SSID, AP_SENHA);
    Serial.println("Conecte o celular nela e abra: http://" + WiFi.softAPIP().toString());
  }
  if (MDNS.begin(NOME_MDNS)) {
    MDNS.addService("http", "tcp", 80);
    Serial.printf("  ou http://%s.local\n", NOME_MDNS);
  }
}

// Comandos pelo Monitor Serial (115200):
//   a = armar/desarmar   r = rearmar
//   simulação: t = torneira  v = vazamento  s = secar sensor  n = nível  x = sobrevazão
void lerSerial() {
  if (!Serial.available()) return;
  char c = Serial.read();
  const char* sim = c == 't' ? "torneira" : c == 'v' ? "vazamento" : c == 's' ? "secar"
                  : c == 'n' ? "nivel" : c == 'x' ? "sobrevazao" : nullptr;
  if (sim) {
    String msg;
    executarSim(sim, msg);
    Serial.println(">> " + msg);
    return;
  }
  if (c == 'a') {
    if (armado) desarmar(" pelo Serial");
    else { String erro = armar(); Serial.println(erro.length() ? ">> " + erro : ">> sistema armado"); }
  }
  if (c == 'r' && !armado) { Serial.println(">> arme o sistema primeiro (a)"); return; }
  if (c == 'r') {
    String erro = rearmar(" pelo Serial");
    if (erro.length()) Serial.println(">> " + erro);
  }
}

// ---------------------------- setup / loop ----------------------------

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\n=== Guardiao Hidrico Inteligente - firmware " FIRMWARE_VERSAO " ===");
#if MODO_SIMULACAO
  Serial.println("MODO SIMULACAO ATIVO - comandos: a=armar/desarmar r=rearmar t=torneira v=vazamento s=secar n=nivel x=sobrevazao");
#endif

  // Relés começam desligados (escreve antes de virar saída para não "piscar" no boot)
  escreveRele(PIN_RELE_VALVULA, false);
  escreveRele(PIN_RELE_BOMBA, false);
  pinMode(PIN_RELE_VALVULA, OUTPUT);
  pinMode(PIN_RELE_BOMBA, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_LED_OK, OUTPUT);
  pinMode(PIN_LED_ALERTA, OUTPUT);
  pinMode(PIN_AGUA, INPUT);          // o módulo FC-37 já tem pull-up na saída D0
  pinMode(PIN_BOIA, INPUT_PULLUP);
  pinMode(PIN_VAZAO, INPUT);         // o divisor de tensão já define o nível
  attachInterrupt(digitalPinToInterrupt(PIN_VAZAO), isrVazao, FALLING);

  snprintf(sessionId, sizeof(sessionId), "%08lx%08lx", (unsigned long)esp_random(), (unsigned long)esp_random());
  carregarConfig();
  iniciarWiFi();

  // Leitura por GET; ações só por POST (um link aberto por engano não aciona nada).
  server.on("/", HTTP_GET, handleRaiz);
  server.on("/api/telemetria", HTTP_GET, handleTelemetria);
  server.on("/api/armar", HTTP_POST, handleArmar);
  server.on("/api/valvula", HTTP_POST, handleValvula);
  server.on("/api/bomba", HTTP_POST, handleBomba);
  server.on("/api/reset", HTTP_POST, handleReset);
  server.on("/api/silenciar", HTTP_POST, handleSilenciar);
  server.on("/api/zerar", HTTP_POST, handleZerar);
  server.on("/api/config", HTTP_POST, handleConfig);
  server.on("/api/sim", HTTP_POST, handleSim);
  server.onNotFound([]() {
    if (server.method() == HTTP_OPTIONS) {        // pré-requisição CORS de páginas abertas fora do ESP32
      server.sendHeader("Access-Control-Allow-Origin", "*");
      server.sendHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
      server.send(204);
    } else {
      server.send(404, "text/plain", "Nao encontrado");
    }
  });
  server.begin();

  // Começa DESARMADO: válvula fechada e bomba desligada até alguém armar pelo painel.
  nivelBaixo = lerNivelBaixo();
  setValvula(false);
  setBomba(false);
  registrar("Sistema iniciado - desarmado, aguardando armar");
  ultimoCalculo = millis();
}

void loop() {
  server.handleClient();
  amostraAgua();
  cicloControle();
  atualizaSinais();
  lerSerial();
  delay(2);
}

