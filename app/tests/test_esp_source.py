"""Adaptador do ESP32 com um ESP falso injetado (sem rede nem hardware)."""
from datetime import datetime, timedelta, timezone
import unittest
from urllib.error import URLError
from uuid import uuid4

from app.adapters.esp_http_source import EspHttpSource
from app.core.models import CommandStatus, EventState, ValveCommand, ValveState
from app.core.storage import Storage


class FakeEsp:
    def __init__(self):
        self.online = True
        self.session = "abc"
        self.sequence = 0
        self.volume = 0.0
        self.valve = "aberta"
        self.alarm = False
        self.events = [{"id": 1, "t": 0, "msg": "Sistema iniciado - valvula aberta, bomba ligada"}]

    def __call__(self, method, path, params=None):
        if not self.online:
            raise URLError("offline")
        if path == "/api/telemetria":
            return {"schema_version": "1.0", "device_id": "bancada-principal",
                    "session_id": self.session, "sequence": self.sequence,
                    "flow_l_min": 4.0, "session_volume_l": self.volume,
                    "water_detected": self.alarm, "valve_reported_state": self.valve,
                    "pump_on": True, "alarm": self.alarm, "alarm_cause": "Agua no piso" if self.alarm else "",
                    "low_level": False, "consumption_alert": False, "quality": "good",
                    "simulated": False, "armed": True, "events": self.events}
        if path == "/api/valvula":
            if params["acao"] == "abrir" and self.alarm:
                return {"ok": False, "msg": "Rearme o sistema primeiro"}
            self.valve = "aberta" if params["acao"] == "abrir" else "fechada"
            self.sequence += 1
            return {"ok": True, "msg": "ok"}
        return {"ok": True, "msg": "ok"}


class EspSourceTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 28, 15, 0, tzinfo=timezone.utc)
        self.esp = FakeEsp()
        self.storage = Storage(":memory:")
        self.source = EspHttpSource(self.esp, self.storage, utc_now=lambda: self.now)

    def tick(self, seconds=2.0, liters=0.0):
        self.now += timedelta(seconds=seconds)
        self.esp.sequence += 1
        self.esp.volume += liters
        self.source.poll()

    def test_reading_and_duplicates(self):
        self.source.poll()
        self.assertTrue(self.source.is_available())
        self.assertEqual(self.source.get_latest().valve_reported_state, ValveState.OPEN)
        self.source.poll()  # mesma sequência: ignorada
        self.assertEqual(len(self.source.get_recent_history()), 1)
        self.assertEqual(len(self.source.get_events()), 1)  # log do ESP importado uma vez

    def test_offline_raises_communication_alert(self):
        self.source.poll()
        self.esp.online = False
        self.source.poll()
        self.assertFalse(self.source.is_available())
        self.assertTrue(any(e.category == "comunicacao" and e.state == EventState.ACTIVE
                            for e in self.source.get_events()))
        self.esp.online = True
        self.tick()
        self.assertTrue(all(e.state == EventState.RESOLVED for e in self.source.get_events()
                            if e.category == "comunicacao"))

    def test_alarm_blocks_open_and_resolves_on_rearm(self):
        self.source.poll()
        self.esp.alarm, self.esp.valve = True, "fechada"
        self.tick()
        leak = [e for e in self.source.get_events() if e.category == "vazamento"]
        self.assertEqual(leak[0].state, EventState.ACTIVE)
        result = self.source.send_valve_command(ValveCommand(
            str(uuid4()), "bancada-principal", ValveState.OPEN, self.now))
        self.assertEqual(result.status, CommandStatus.FAILED)
        self.esp.alarm = False
        self.tick()
        self.assertEqual([e for e in self.source.get_events() if e.category == "vazamento"][0].state,
                         EventState.RESOLVED)

    def test_flow_error_is_one_critical_event(self):
        self.source.poll()
        fetch = self.esp
        self.source._fetch = lambda m, p, q=None: (
            {**fetch(m, p, q), "flow_error": True, "alarm": True,
             "alarm_cause": "Vazao de 35.0 L/min acima do maximo (30.0 L/min)"}
            if p == "/api/telemetria" else fetch(m, p, q))
        self.tick()
        active = [e for e in self.source.get_events() if e.state == EventState.ACTIVE]
        self.assertEqual([(e.category, e.severity) for e in active], [("protecao", "crítico")])
        self.assertIn("35.0", active[0].message)
        self.assertTrue(self.source.extra()["flow_error"])

    def test_command_confirmed_by_reading(self):
        self.source.poll()
        result = self.source.send_valve_command(ValveCommand(
            str(uuid4()), "bancada-principal", ValveState.CLOSED, self.now))
        self.assertNotEqual(result.status, CommandStatus.FAILED)
        self.assertEqual(self.source.get_command_result().status, CommandStatus.ACKNOWLEDGED)
        self.assertEqual(self.source.get_latest().valve_reported_state, ValveState.CLOSED)

    def test_daily_volume_survives_reboot(self):
        self.source.poll()
        self.tick(liters=1.5)
        self.tick(liters=1.0)
        self.esp.session, self.esp.sequence, self.esp.volume = "reboot", 0, 0.0
        self.tick(liters=0.5)   # primeira leitura da nova sessão: só referência
        self.tick(liters=2.0)
        rows = self.storage.daily_volume()
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]["Volume (L)"], 4.5)


if __name__ == "__main__":
    unittest.main()
