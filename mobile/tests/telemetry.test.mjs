import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { getSnapshot, refresh, sendCommand } from '../src/hooks/telemetry-store.ts';

const fixture = JSON.parse(readFileSync(new URL('../../contracts/telemetry-v1.json', import.meta.url)));
const originalFetch = globalThis.fetch;
const originalNow = Date.now;
let now = 20000;
let payload = structuredClone(fixture);
let status = 200;
let commands = [];
Date.now = () => now;
globalThis.fetch = async (url, options) => {
  if (options.method === 'POST') {
    commands.push(String(url));
    return new Response(JSON.stringify({ ok: false, msg: 'Rearme o sistema primeiro' }));
  }
  return new Response(JSON.stringify(payload), { status });
};

test('contrato ESP: sessão, ordenação, dados inválidos e comandos', async () => {
  try {
    await refresh();
    assert.equal(getSnapshot().online, true);
    assert.equal(getSnapshot().valveState, 'Aberta');
    assert.equal(getSnapshot().sessionVolume, 12.35);
    assert.deepEqual(getSnapshot().events.map(e => e.id), [2, 1]);
    now += 12000;
    await refresh(); // mesma sequência não renova a idade
    assert.equal(getSnapshot().lastSeen, 20000);
    assert.equal(getSnapshot().online, false);
    assert.equal(getSnapshot().valveState, 'Desconhecido');
    payload.sequence++;
    payload.alarm = true;
    payload.flow_error = true;
    await refresh();
    assert.equal(getSnapshot().online, true);
    assert.equal(getSnapshot().waterDetected, false);
    const seen = getSnapshot().lastSeen;
    for (const change of [{ flow_l_min: 'bad' }, { valve_reported_state: '??' },
      { device_id: 'outro' }, { armed: 'false' }, { schema_version: '2.0' }, { events: [null] }]) {
      payload = { ...fixture, sequence: 100, ...change };
      await refresh();
      assert.equal(getSnapshot().online, false);
      assert.equal(getSnapshot().lastSeen, seen);
    }
    payload = { ...fixture, session_id: 'reinicio', sequence: 0, session_volume_l: 0 };
    now += 1000;
    await refresh();
    assert.equal(getSnapshot().online, true);
    assert.equal(getSnapshot().history.length, 1);
    const result = await sendCommand('valvula', { acao: 'abrir' });
    assert.equal(result.ok, false);
    assert.match(result.msg, /Rearme/);
    assert.match(commands[0], /\/api\/valvula\?acao=abrir$/);
    status = 503;
    await refresh();
    assert.equal(getSnapshot().online, false);
    assert.equal(getSnapshot().valveState, 'Desconhecido');
  } finally {
    globalThis.fetch = originalFetch;
    Date.now = originalNow;
  }
});

test('consultas simultâneas compartilham uma única requisição', async () => {
  let calls = 0;
  let release;
  globalThis.fetch = () => { calls++; return new Promise(resolve => { release = resolve; }); };
  try {
    const first = refresh();
    const second = refresh();
    assert.equal(first, second);
    assert.equal(calls, 1);
    release(new Response(JSON.stringify({ ...fixture, session_id: 'nova' })));
    await first;
  } finally { globalThis.fetch = originalFetch; }
});

test('HTTP real: POST aceito só muda a válvula após nova sequência', async () => {
  const data = structuredClone(fixture);
  const requests = [];
  const server = createServer((req, res) => {
    requests.push([req.method, req.url]);
    res.setHeader('Content-Type', 'application/json');
    if (req.method === 'POST') {
      data.valve_reported_state = 'fechada';
      // Mesmo ciclo de controle: o cliente ainda não pode confirmar essa leitura.
      res.end(JSON.stringify({ ok: true, msg: 'ok' }));
    } else res.end(JSON.stringify(data));
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  const oldUrl = process.env.EXPO_PUBLIC_ESP_URL;
  process.env.EXPO_PUBLIC_ESP_URL = `http://127.0.0.1:${server.address().port}`;
  try {
    const client = await import('../src/hooks/telemetry-store.ts?http-test');
    await client.refresh();
    const result = await client.sendCommand('valvula', { acao: 'fechar' });
    assert.equal(result.ok, true);
    assert.equal(client.getSnapshot().valveState, 'Aberta');
    data.sequence++;
    await client.refresh();
    assert.equal(client.getSnapshot().valveState, 'Fechada');
    assert.deepEqual(requests[1], ['POST', '/api/valvula?acao=fechar']);
  } finally {
    if (oldUrl === undefined) delete process.env.EXPO_PUBLIC_ESP_URL;
    else process.env.EXPO_PUBLIC_ESP_URL = oldUrl;
    server.closeAllConnections();
    await new Promise(resolve => server.close(resolve));
  }
});
