"""Adaptador real: consulta o ESP32 por HTTP (GET /api/telemetria) e envia comandos.

Uma thread em segundo plano lê o ESP a cada POLL_SECONDS, independente de haver
página aberta, e grava as leituras no SQLite. Todas as sessões do Streamlit
compartilham a mesma instância (st.cache_resource).
"""
from collections import deque
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import math
import threading
from typing import Callable
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from app.core.config import (
    DEVICE_ID, ESP_CHART_SECONDS, HTTP_TIMEOUT_SECONDS, MAX_EVENTS, POLL_SECONDS,
)
from app.core.models import (
    CommandResult, CommandStatus, Event, EventState, TelemetryReading,
    ValveCommand, ValveState,
)
from app.core.storage import Storage

# fetch(method, path, params) -> dict JSON. Injetável para testes.
Fetch = Callable[[str, str, dict | None], dict]


def http_fetch(base_url: str) -> Fetch:
    def fetch(method: str, path: str, params: dict | None = None) -> dict:
        url = f"{base_url}{path}"
        if params:
            url += "?" + urlencode(params)
        body = b"" if method == "POST" else None   # POST sem corpo, mas com Content-Length: 0
        with urlopen(Request(url, data=body, method=method), timeout=HTTP_TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode("utf-8"))
    return fetch


# Condições contínuas informadas pelo ESP → (categoria, severidade, mensagem)
CONDITIONS = {
    "flow_error": ("protecao", "crítico", "Passou água demais pelo cano e desliguei tudo."),
    "alarm": ("vazamento", "crítico", "Possível vazamento: fechei a água e desliguei a bomba."),
    "consumption_alert": ("consumo", "atenção", "O consumo passou do limite que você definiu."),
    "low_level": ("protecao", "atenção", "A caixa d'água está baixa; desliguei a bomba."),
    "needs_rearm": ("protecao", "atenção", "O sistema parou e aguarda rearme para voltar a operar."),
}


def classify(message: str) -> tuple[str, str]:
    m = message.lower()
    if m.startswith("erro"):
        return "protecao", "crítico"
    if "vazamento" in m:
        return "vazamento", "crítico"
    if "consumo passou" in m:
        return "consumo", "atenção"
    if "nivel" in m:
        return "protecao", "atenção"
    return "comando", "informação"


class EspHttpSource:
    def __init__(self, fetch: Fetch, storage: Storage | None = None,
                 utc_now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> None:
        self._fetch = fetch
        self._storage = storage
        self._utc_now = utc_now
        self._lock = threading.RLock()
        self._io_lock = threading.RLock()
        self._history: deque[TelemetryReading] = deque(maxlen=151)
        self._events: deque[Event] = deque(maxlen=MAX_EVENTS)
        self._condition_events: dict[str, str] = {}  # chave da condição -> event_id ativo
        self._available = False
        self._last_session: str | None = None
        self._last_sequence = -1
        self._last_esp_event = 0
        self._extra: dict = {}
        self._command: ValveCommand | None = None
        self._result: CommandResult | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    # ---------------- ciclo de leitura ----------------
    def start(self) -> "EspHttpSource":
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="esp-poller", daemon=True)
            self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.poll()
            self._stop.wait(POLL_SECONDS)

    def poll(self) -> None:
        with self._io_lock:
            self._poll()

    def _poll(self) -> None:
        try:
            data = self._fetch("GET", "/api/telemetria", None)
        except (URLError, OSError, ValueError):
            self._set_available(False)
            return
        with self._lock:
            self._ingest(data)

    def _set_available(self, available: bool) -> None:
        with self._lock:
            if available == self._available:
                return
            self._available = available
            if available:
                self._clear_condition("comunicacao")
            else:
                self._raise_condition("comunicacao", "comunicacao", "atenção",
                                      "Perdi o contato com o Guardião. Confira se ele está ligado e no Wi-Fi.")

    def _ingest(self, d: dict) -> None:
        now = self._utc_now()
        try:
            if not isinstance(d, dict) or d.get("schema_version") != "1.0":
                raise ValueError("Contrato incompatível")
            session, seq = d["session_id"], d["sequence"]
            flow, volume = d["flow_l_min"], d["session_volume_l"]
            valve = ValveState(d["valve_reported_state"])
            if (not isinstance(session, str) or not session or type(seq) is not int or seq < 0
                    or any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in (flow, volume))
                    or d.get("device_id") != DEVICE_ID or d.get("quality") != "good"
                    or valve == ValveState.UNKNOWN
                    or any(type(d.get(k)) is not bool for k in ("water_detected", "simulated", "armed"))):
                raise ValueError("Telemetria inválida")
            events = d.get("events", [])
            if not isinstance(events, list) or any(
                not isinstance(e, dict) or type(e.get("id")) is not int or e["id"] < 0
                or not isinstance(e.get("msg"), str) for e in events
            ):
                raise ValueError("Eventos inválidos")
        except (KeyError, TypeError, ValueError):
            self._set_available(False)
            return
        if session != self._last_session:  # ESP reiniciou: nova sessão
            self._history.clear()
            if self._result and self._result.status == CommandStatus.PENDING:
                self._result = replace(self._result, status=CommandStatus.FAILED,
                                       message="ESP32 reiniciou; comando não confirmado.", completed_at_utc=now)
            self._last_session, self._last_sequence, self._last_esp_event = session, -1, 0
        if seq <= self._last_sequence:      # duplicada ou fora de ordem
            return
        self._last_sequence = seq
        reading = TelemetryReading(
            str(d.get("schema_version", "1.0")), DEVICE_ID, session, seq, now, now,
            flow, volume, bool(d.get("water_detected")), valve,
            str(d.get("quality", "good")), bool(d.get("simulated")),
        )
        self._history.append(reading)
        self._extra = {k: d.get(k) for k in (
            "pump_on", "alarm", "alarm_cause", "low_level", "consumption_alert", "flow_error", "needs_rearm", "armed",
            "buzzer", "continuous_flow_s", "uptime_ms", "cfg", "sim", "water_detected", "simulated", "firmware_version")}
        if self._storage:
            self._storage.save_reading(reading)
        self._set_available(True)
        for key, (category, severity, message) in CONDITIONS.items():
            if key == "alarm" and d.get("flow_error"):
                self._clear_condition(key)  # o alarme aqui é o erro de vazão, já registrado
                continue
            if d.get(key):
                cause = d.get("alarm_cause") if key in ("alarm", "flow_error") else ""
                self._raise_condition(key, category, severity,
                                      f"{message} ({cause})" if cause else message)
            else:
                self._clear_condition(key)
        for ev in sorted(events, key=lambda event: event["id"]):
            if int(ev.get("id", 0)) > self._last_esp_event:
                self._last_esp_event = int(ev["id"])
                category, severity = classify(ev.get("msg", ""))
                self._add(Event(str(uuid4()), now, severity, category,
                                f"ESP32: {ev.get('msg', '')}", EventState.RESOLVED))
        # Comando confirmado: a leitura posterior informa a posição real.
        if (self._result and self._result.status == CommandStatus.PENDING
                and self._command and valve == self._command.desired_state):
            self._result = replace(self._result, status=CommandStatus.ACKNOWLEDGED,
                                   message="Leitura do ESP32 confirma a posição da válvula.",
                                   completed_at_utc=now)

    def _add(self, event: Event) -> None:
        self._events.append(event)
        if self._storage:
            self._storage.save_event(event)

    def _raise_condition(self, key: str, category: str, severity: str, message: str) -> None:
        if key not in self._condition_events:
            event = Event(str(uuid4()), self._utc_now(), severity, category, message, EventState.ACTIVE)
            self._condition_events[key] = event.event_id
            self._add(event)

    def _clear_condition(self, key: str) -> None:
        event_id = self._condition_events.pop(key, None)
        if event_id:
            self._update_event(event_id, EventState.RESOLVED)

    def _update_event(self, event_id: str, state: EventState) -> None:
        events = list(self._events)
        for i, e in enumerate(events):
            if e.event_id == event_id and e.state != EventState.RESOLVED:
                events[i] = replace(e, state=state)
                if self._storage:
                    self._storage.save_event(events[i])
        self._events = deque(events, maxlen=MAX_EVENTS)

    # ---------------- TelemetrySource ----------------
    def get_latest(self) -> TelemetryReading | None:
        with self._lock:
            return self._history[-1] if self._history else None

    def get_recent_history(self) -> list[TelemetryReading]:
        cutoff = self._utc_now() - timedelta(seconds=ESP_CHART_SECONDS)
        with self._lock:
            return [r for r in self._history if r.measured_at_utc >= cutoff]

    def get_events(self) -> list[Event]:
        with self._lock:
            return list(self._events)

    def get_last_command(self) -> ValveCommand | None:
        return self._command

    def get_command_result(self) -> CommandResult | None:
        with self._lock:
            if (self._result and self._result.status == CommandStatus.PENDING and self._command
                    and (self._utc_now() - self._command.requested_at_utc).total_seconds() > 8):
                self._result = replace(self._result, status=CommandStatus.TIMEOUT,
                                       message="Leitura não confirmou a posição em 8 s.",
                                       completed_at_utc=self._utc_now())
            return self._result

    def is_available(self) -> bool:
        return self._available

    def acknowledge_event(self, event_id: str) -> None:
        with self._lock:
            for e in self._events:
                if e.event_id == event_id and e.state == EventState.ACTIVE:
                    self._update_event(event_id, EventState.ACKNOWLEDGED)

    def send_valve_command(self, command: ValveCommand) -> CommandResult:
        # No GET started before this command may confirm it after the POST.
        with self._io_lock:
            return self._send_valve_command(command)

    def _send_valve_command(self, command: ValveCommand) -> CommandResult:
        with self._lock:
            if self._command and command.command_id == self._command.command_id:
                return self._result
            if self._result and self._result.status == CommandStatus.PENDING:
                return CommandResult(command.command_id, CommandStatus.FAILED,
                                     "Já existe um comando pendente.", self._utc_now())
            if command.desired_state == ValveState.UNKNOWN or command.device_id != DEVICE_ID:
                return CommandResult(command.command_id, CommandStatus.FAILED,
                                     "Dispositivo ou estado solicitado inválido.", self._utc_now())
            if command.desired_state == ValveState.OPEN and not command.confirm_alerts and any(
                    e.state != EventState.RESOLVED and e.category in ("consumo", "comunicacao")
                    for e in self._events):
                return CommandResult(command.command_id, CommandStatus.FAILED,
                                     "Confirme a abertura com alerta ainda presente.", self._utc_now())
            # Registra antes de enviar: a leitura logo após a resposta já pode confirmar.
            previous = (self._command, self._result)
            self._command = command
            self._result = CommandResult(command.command_id, CommandStatus.PENDING,
                                         "Enviado ao ESP32; aguardando leitura.")
        ok, msg = self.action("/api/valvula", {
            "acao": "abrir" if command.desired_state == ValveState.OPEN else "fechar"})
        with self._lock:
            if not ok:
                self._command, self._result = previous
                return CommandResult(command.command_id, CommandStatus.FAILED, msg, self._utc_now())
            return self._result

    # ---------------- comandos extras da bancada ----------------
    def action(self, path: str, params: dict | None = None) -> tuple[bool, str]:
        with self._io_lock:
            return self._action(path, params)

    def _action(self, path: str, params: dict | None = None) -> tuple[bool, str]:
        try:
            resp = self._fetch("POST", path, params)
        except (URLError, OSError, ValueError):
            self._set_available(False)
            return False, "Sem resposta do ESP32; comando não confirmado."
        if (not isinstance(resp, dict) or type(resp.get("ok")) is not bool
                or not isinstance(resp.get("msg"), str)):
            self._set_available(False)
            return False, "Resposta inválida do ESP32; comando não confirmado."
        # Only accepted commands can be confirmed by the following telemetry.
        if resp["ok"]:
            self.poll()
        return resp["ok"], resp["msg"]

    def extra(self) -> dict:
        with self._lock:
            return dict(self._extra)
