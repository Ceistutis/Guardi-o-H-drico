
// Endereço do ESP32. Android não resolve "guardiao.local": use o IP mostrado no
// Monitor Serial, ex.: EXPO_PUBLIC_ESP_URL=http://192.168.0.50 npx expo start
export const ESP_URL = (process.env.EXPO_PUBLIC_ESP_URL ?? 'http://192.168.4.1').replace(/\/$/, '');

const POLL_MS = 2000;
const HISTORY_EVERY_MS = 10000; // guarda uma leitura a cada 10 s no histórico da tela
const HISTORY_MAX = 60;         // ≈ últimos 10 minutos

export type EspEvent = { id: number; uptimeS: number; message: string; receivedAt: number };
export type Reading = { at: number; flow: number; volume: number };

export type Device = {
  id: string;
  online: boolean;
  lastSeen: number | null;   // Date.now() da última leitura válida
  uptimeS: number;
  simulated: boolean;
  firmware: string;        // versão do firmware informada pelo ESP32
  flowRate: number;
  sessionVolume: number;
  valveState: 'Aberta' | 'Fechada' | 'Desconhecido';
  pumpOn: boolean;
  waterDetected: boolean;
  alarm: boolean;
  alarmCause: string;
  lowLevel: boolean;
  consumptionAlert: boolean;
  flowError: boolean;     // vazão acima do máximo do circuito
  armed: boolean;         // chave geral: desarmado, nada é acionado
  needsRearm: boolean;    // parou (ex.: nível baixo) e só volta com rearme
  flowMax: number;
  cfg: { limiteVazao: number; tempoMax: number; limiteConsumo: number; autoFechar: boolean; vazaoMax: number };
  sim: { torneira: boolean; vazamento: boolean };
  buzzer: boolean;
  continuousFlowS: number;
  events: EspEvent[];
  history: Reading[];
};

const INITIAL: Device = {
  id: 'bancada-principal', online: false, lastSeen: null, uptimeS: 0, simulated: false, firmware: '',
  flowRate: 0, sessionVolume: 0, valveState: 'Desconhecido', pumpOn: false,
  waterDetected: false, alarm: false, alarmCause: '', lowLevel: false,
  consumptionAlert: false, flowError: false, armed: false, needsRearm: false, flowMax: 0,
  cfg: { limiteVazao: 0.3, tempoMax: 30, limiteConsumo: 50, autoFechar: true, vazaoMax: 30 },
  sim: { torneira: false, vazamento: false }, buzzer: false, continuousFlowS: 0, events: [], history: [],
};

// ---------- store único: uma consulta ao ESP alimenta todas as abas ----------
let state: Device = INITIAL;
let session: string | null = null;
let lastSample = 0;
let sequence = -1;
let inFlight: Promise<void> | null = null;
const listeners = new Set<() => void>();
let timer: ReturnType<typeof setInterval> | null = null;

function set(next: Device) {
  state = next;
  listeners.forEach((l) => l());
}

export function refresh(): Promise<void> {
  if (inFlight) return inFlight;
  inFlight = poll().finally(() => { inFlight = null; });
  return inFlight;
}

async function poll() {
  const ctrl = new AbortController();
  const abort = setTimeout(() => ctrl.abort(), 3000);
  try {
    const r = await fetch(`${ESP_URL}/api/telemetria`, { signal: ctrl.signal, cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP inválido');
    const d = await r.json();
    validateTelemetry(d);
    const now = Date.now();
    const newSession = d.session_id !== session;
    if (!newSession && d.sequence <= sequence) {
      if (state.lastSeen === null || now - state.lastSeen >= 10000) markOffline();
      return;
    }
    session = d.session_id;
    sequence = d.sequence;
    const flow = Number(d.flow_l_min) || 0;
    const volume = Math.round((Number(d.session_volume_l) || 0) * 100) / 100;

    // Eventos: o ESP guarda só os 10 últimos; acumulamos pelo id crescente da sessão.
    const known = newSession ? [] : state.events;
    const lastId = known.length ? known[0].id : 0;
    const fresh: EspEvent[] = (d.events ?? [])
      .filter((e: any) => Number(e.id) > lastId)
      .map((e: any) => ({ id: Number(e.id), uptimeS: Number(e.t), message: String(e.msg), receivedAt: now }))
      .sort((a: EspEvent, b: EspEvent) => b.id - a.id);

    let history = newSession ? [] : state.history;
    if (newSession || now - lastSample >= HISTORY_EVERY_MS) {
      lastSample = now;
      history = [{ at: now, flow, volume }, ...history].slice(0, HISTORY_MAX);
    }

    set({
      id: d.device_id,
      online: true,
      lastSeen: now,
      uptimeS: Math.floor((Number(d.uptime_ms) || 0) / 1000),
      simulated: Boolean(d.simulated),
      firmware: String(d.firmware_version ?? ''),
      flowRate: flow,
      sessionVolume: volume,
      valveState: d.valve_reported_state === 'aberta' ? 'Aberta' : 'Fechada',
      pumpOn: Boolean(d.pump_on),
      waterDetected: d.water_detected,
      alarm: Boolean(d.alarm),
      alarmCause: d.alarm_cause ?? '',
      lowLevel: Boolean(d.low_level),
      consumptionAlert: Boolean(d.consumption_alert),
      flowError: Boolean(d.flow_error),
      needsRearm: Boolean(d.needs_rearm),
      armed: d.armed === true,
      flowMax: Number(d.cfg?.vazaoMax) || 0,
      cfg: { ...INITIAL.cfg, ...(d.cfg ?? {}) },
      sim: { ...INITIAL.sim, ...(d.sim ?? {}) },
      buzzer: Boolean(d.buzzer),
      continuousFlowS: Number(d.continuous_flow_s) || 0,
      events: [...fresh, ...known].slice(0, 50),
      history,
    });
  } catch {
    // Sem resposta: mantém os últimos valores, mas a válvula deixa de ser confiável.
    markOffline();
  } finally {
    clearTimeout(abort);
  }
}

export function subscribe(listener: () => void) {
  listeners.add(listener);
  if (!timer) {
    refresh();
    timer = setInterval(refresh, POLL_MS);
  }
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0 && timer) {
      clearInterval(timer);
      timer = null;
    }
  };
}

export function getSnapshot(): Device { return state; }

function markOffline() {
  if (state.online || state.valveState !== 'Desconhecido') {
    set({ ...state, online: false, valveState: 'Desconhecido' });
  }
}

// Reject incomplete/foreign payloads before enabling physical controls.
export function validateTelemetry(d: any): void {
  const number = (n: unknown) => typeof n === 'number' && Number.isFinite(n) && n >= 0;
  if (!d || d.schema_version !== '1.0' || d.device_id !== 'bancada-principal'
      || typeof d.session_id !== 'string' || !d.session_id
      || !Number.isSafeInteger(d.sequence) || d.sequence < 0
      || !number(d.flow_l_min) || !number(d.session_volume_l)
      || !['aberta', 'fechada'].includes(d.valve_reported_state) || d.quality !== 'good'
      || ['water_detected', 'simulated', 'armed', 'pump_on', 'alarm', 'low_level',
          'consumption_alert', 'flow_error', 'needs_rearm', 'buzzer'].some(k => typeof d[k] !== 'boolean')
      || !number(d.uptime_ms) || !number(d.continuous_flow_s)
      || !d.cfg || ['limiteVazao', 'tempoMax', 'limiteConsumo', 'vazaoMax'].some(k => !number(d.cfg[k]))
      || typeof d.cfg.autoFechar !== 'boolean'
      || !Array.isArray(d.events) || d.events.some((e: any) => !e || !Number.isSafeInteger(e.id)
        || e.id < 0 || !number(e.t) || typeof e.msg !== 'string')) {
    throw new Error('Telemetria incompatível com o contrato v1');
  }
}

/** Envia um comando ao ESP (ex.: 'valvula', { acao: 'fechar' }) e atualiza a leitura. */
export async function sendCommand(path: string, params: Record<string, string> = {}) {
  const ctrl = new AbortController();
  const abort = setTimeout(() => ctrl.abort(), 3000);
  try {
    const qs = new URLSearchParams(params).toString();
    const r = await fetch(`${ESP_URL}/api/${path}${qs ? `?${qs}` : ''}`, { method: 'POST', signal: ctrl.signal });
    if (!r.ok) throw new Error('HTTP inválido');
    const res = (await r.json()) as { ok: boolean; msg: string };
    if (!res || typeof res.ok !== 'boolean' || typeof res.msg !== 'string') throw new Error('Resposta inválida');
    // Finish a pre-command poll before requesting a post-command reading.
    if (inFlight) await inFlight;
    await refresh();
    return res;
  } catch {
    markOffline();
    return { ok: false, msg: 'Sem resposta válida do ESP32; comando não confirmado. Confira a telemetria antes de repetir.' };
  } finally {
    clearTimeout(abort);
  }
}

export function formatNumber(n: number, digits = 2) {
  return n.toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function formatTime(ms: number) {
  return new Date(ms).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}
