"""Regras de apresentação: código de estado, frases e capacidades da fonte."""
from datetime import datetime, timedelta, timezone
import unittest

from app.adapters.mock_source import MockTelemetrySource
from app.core.contracts import BenchControl
from app.core.models import TelemetryReading, ValveState
from app.ui import screens

AGORA = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)


class FonteBancada:
    """Fonte mínima com os recursos do ESP32 real (TelemetrySource + BenchControl)."""

    def __init__(self, extra: dict, valvula=ValveState.OPEN, vazao=0.0, disponivel=True):
        self._extra = extra
        self._disponivel = disponivel
        self._leitura = TelemetryReading("1.0", "bancada-principal", "s1", 1, AGORA, AGORA,
                                         vazao, 1.5, False, valvula, "good", False)

    def get_latest(self): return self._leitura
    def get_recent_history(self): return [self._leitura]
    def send_valve_command(self, command): raise NotImplementedError
    def get_last_command(self): return None
    def get_command_result(self): return None
    def get_events(self): return []
    def acknowledge_event(self, event_id): pass
    def is_available(self): return self._disponivel
    def extra(self): return self._extra
    def action(self, path, params=None): return True, "ok"


def codigo(fonte) -> str:
    return screens.estado(fonte, AGORA)[1]


class EstadoTests(unittest.TestCase):
    def test_prioridade_dos_estados(self):
        casos = [
            ({"armed": False, "flow_error": True}, "DESARMADO"),       # desarmado vem antes de tudo
            ({"armed": True, "flow_error": True, "alarm": True}, "FALHA · SOBREVAZÃO"),
            ({"armed": True, "alarm": True, "alarm_cause": "Agua detectada no sensor de piso"},
             "ALERTA · VAZAMENTO"),
            ({"armed": True, "low_level": True, "needs_rearm": True}, "ATENÇÃO · NÍVEL BAIXO"),
            ({"armed": True, "needs_rearm": True}, "AGUARDANDO REARME"),
            ({"armed": True, "consumption_alert": True}, "ATENÇÃO · CONSUMO"),
        ]
        for extra, esperado in casos:
            with self.subTest(extra=extra):
                self.assertEqual(codigo(FonteBancada(extra)), esperado)

    def test_valvula_fechada_e_operacao_normal(self):
        self.assertEqual(codigo(FonteBancada({"armed": True}, valvula=ValveState.CLOSED)), "VÁLVULA FECHADA")
        self.assertEqual(codigo(FonteBancada({"armed": True}, vazao=4.0)), "OPERAÇÃO NORMAL")

    def test_sem_comunicacao(self):
        self.assertEqual(codigo(FonteBancada({"armed": True}, disponivel=False)), "SEM COMUNICAÇÃO")
        velha = FonteBancada({"armed": True})
        self.assertEqual(screens.estado(velha, AGORA + timedelta(seconds=30))[1], "SEM COMUNICAÇÃO")

    def test_frase_do_vazamento_cita_a_causa(self):
        frase = screens.estado(FonteBancada({"armed": True, "alarm": True,
                                             "alarm_cause": "Agua detectada no sensor de piso"}), AGORA)[2]
        self.assertIn("detectei água no sensor de piso", frase)


class TextoTests(unittest.TestCase):
    def test_mensagens_do_firmware_viram_frases(self):
        self.assertEqual(screens.humano("ESP32: Sistema armado - sistema armado"),
                         "Sistema armado. Válvula aberta e proteções ativas.")
        self.assertIn("Fechei a válvula", screens.humano("VAZAMENTO: Agua detectada no sensor de piso"))
        self.assertEqual(screens.humano("mensagem nova"), "mensagem nova")   # desconhecida: mantém


class CapacidadeTests(unittest.TestCase):
    def test_simulacao_nao_tem_controles_da_bancada(self):
        self.assertNotIsInstance(MockTelemetrySource(AGORA), BenchControl)
        self.assertIsInstance(FonteBancada({}), BenchControl)
        self.assertTrue(screens.armado(MockTelemetrySource(AGORA)))   # demonstração conta como armada


if __name__ == "__main__":
    unittest.main()
