import assert from 'node:assert/strict';
import test from 'node:test';
import { MemoryClient } from '../memory-client.js';

test('the host MCRE call carries the explicit scoped grant only on its own request', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => new Response('{}'));
  const client = new MemoryClient({ baseUrl: 'http://127.0.0.1:1', token: 'node-fixture' });
  const body = { query: 'orchids', bank_id: 'personal', task_context_id: 'fixture' };
  assert.throws(() => client.retrieveMcre(body), /requires an agent grant/);
  await client.retrieveMcre(body, { agentId: 'fixture-agent', agentToken: 'fixture-token' });
  await client.health();
  assert.equal(fetch.mock.calls[0].arguments[0], 'http://127.0.0.1:1/api/v1/retrieve/mcre');
  const scoped = fetch.mock.calls[0].arguments[1];
  assert.deepEqual(JSON.parse(scoped.body), body);
  assert.equal(scoped.headers['X-Agent-Id'], 'fixture-agent');
  assert.equal(scoped.headers['X-Agent-Token'], 'fixture-token');
  assert.equal(fetch.mock.calls[1].arguments[1].headers['X-Agent-Token'], undefined);
});

test('the host MCRE bridge passes through B2 Reader and provenance fields', async (t) => {
  const receipt = {
    retrieval_mode: 'b2',
    reader_prompt: { system: 'fixture', user: 'original turn' },
    reader_prompt_tokens: 140,
    source_anchors: [{ observation_id: 'obs-fixture', session_id: 'session', speaker: 'user' }],
  };
  t.mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify(receipt)));
  const client = new MemoryClient({ baseUrl: 'http://127.0.0.1:1', token: 'node-fixture' });
  const actual = await client.retrieveMcre(
    { query: 'orchids', bank_id: 'personal', task_context_id: 'fixture' },
    { agentId: 'fixture-agent', agentToken: 'fixture-token' },
  );
  assert.deepEqual(actual, receipt);
});
