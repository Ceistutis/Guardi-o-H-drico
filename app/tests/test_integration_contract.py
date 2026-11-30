"""Contrato compartilhado com mobile, incluindo o transporte HTTP real em loopback."""
from copy import deepcopy
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import unittest
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from app.adapters.esp_http_source import EspHttpSource, http_fetch
from app.core.models import CommandStatus, ValveCommand, ValveState

FIXTURE = json.loads((Path(__file__).resolve().parents[2] / 'contracts' / 'telemetry-v1.json').read_text('utf-8'))


class ContractTests(unittest.TestCase):
    def test_invalid_payloads_preserve_last_reading_and_allow_recovery(self):
        payload = deepcopy(FIXTURE)
        source = EspHttpSource(lambda *_: payload)
        source.poll()
        original = source.get_latest()
        for change in ({'flow_l_min': float('nan')}, {'session_volume_l': float('inf')},
                       {'device_id': 'outro'}, {'sequence': True}, {'armed': 'false'},
                       {'events': [None]}, {'schema_version': '2.0'}, {'session_id': None}):
            payload = {**FIXTURE, 'sequence': 13, **change}
            source.poll()
            self.assertFalse(source.is_available(), change)
            self.assertIs(source.get_latest(), original)
        payload = {**FIXTURE, 'sequence': 13, 'events': list(reversed(FIXTURE['events']))}
        source.poll()
        self.assertTrue(source.is_available())
        self.assertEqual(len([e for e in source.get_events() if e.message.startswith('ESP32:')]), 2)

    def test_reboot_does_not_confirm_old_command(self):
        payload = deepcopy(FIXTURE)
        source = EspHttpSource(lambda method, *_: payload if method == 'GET' else {'ok': True, 'msg': 'ok'})
        source.poll()
        source.send_valve_command(ValveCommand(str(uuid4()), 'bancada-principal', ValveState.CLOSED,
                                             datetime.now(timezone.utc)))
        payload.update(session_id='reboot', sequence=0, valve_reported_state='fechada')
        source.poll()
        self.assertEqual(source.get_command_result().status, CommandStatus.FAILED)
        self.assertEqual(len(source.get_recent_history()), 1)

    def test_http_transport_uses_post_and_confirms_from_next_reading(self):
        payload = deepcopy(FIXTURE)
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def respond(self, data):
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def do_GET(self):
                requests.append(('GET', self.path))
                self.respond(payload)

            def do_POST(self):
                requests.append(('POST', self.path))
                query = parse_qs(urlparse(self.path).query)
                payload['valve_reported_state'] = 'fechada' if query['acao'] == ['fechar'] else 'aberta'
                payload['sequence'] += 1
                self.respond({'ok': True, 'msg': 'ok'})

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            source = EspHttpSource(http_fetch(f'http://127.0.0.1:{server.server_port}'))
            source.poll()
            result = source.send_valve_command(ValveCommand(str(uuid4()), 'bancada-principal',
                                                           ValveState.CLOSED, datetime.now(timezone.utc)))
            self.assertEqual(result.status, CommandStatus.ACKNOWLEDGED)
            self.assertEqual(source.get_latest().valve_reported_state, ValveState.CLOSED)
            self.assertEqual(requests, [('GET', '/api/telemetria'), ('POST', '/api/valvula?acao=fechar'),
                                        ('GET', '/api/telemetria')])
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
