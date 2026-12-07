import assert from 'node:assert/strict';
import test from 'node:test';
import { MemoryClient } from '../memory-client.js';

test('N1 host bridge sends scoped advice requests and returns the Node checkpoints verbatim', async (t) => {
  const advice = { kind: 'hypothesis', origin_verified: false, execution_allowed: false,
    salient_checkpoints: [{ code: 'close_evidence', required: true, confirmed: false }] };
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(advice));
  const client = new MemoryClient({ baseUrl: 'http://127.0.0.1:1', token: 'fixture' });
  const body = { scope: { subject: 'fixture', bank_id: 'projects', context: { domain: 'WCD' } } };
  const opts = { headers: { 'X-Agent-Id': 'fixture-agent', 'X-Agent-Token': 'fixture-token' } };
  for (const [call, path] of [
    ['projectNeedUrgency', 'need-urgency'], ['projectAffordances', 'affordances/project'],
    ['routeDualSystem', 'dual-system/route'],
  ]) {
    assert.deepEqual(await client[call](body, opts), advice);
    const [url, request] = fetch.mock.calls.at(-1).arguments;
    assert.equal(url, `http://127.0.0.1:1/api/v1/cognition/n1/${path}`);
    assert.equal(request.method, 'POST');
    assert.equal(request.headers['X-Agent-Token'], 'fixture-token');
    assert.deepEqual(JSON.parse(request.body), body);
  }
  assert.equal(fetch.mock.calls.length, 3);
});
