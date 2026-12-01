import assert from 'node:assert/strict';
import test from 'node:test';
import { MemoryClient, normalizeRetrieval } from '../memory-client.js';
import { RETRIEVE_TOOL, retrieveToolSpec } from '../tool-spec.js';

test('retrieve tool names the unavailable context status', () => {
  const spec = retrieveToolSpec();
  assert.equal(spec.name, RETRIEVE_TOOL);
  assert.match(spec.description, /CONTEXT_UNAVAILABLE/);
  assert.equal(spec.parameters.scene_id.type, 'string');
});

test('normalizeRetrieval keeps numeric zeros and an empty brief', () => {
  const out = normalizeRetrieval({
    status: 'CONTEXT_UNAVAILABLE',
    brief: null,
    count: null,
    token_estimate: null,
    retrieval_ready: true,
    items: [{ id: 'kept' }],
  });
  assert.equal(out.brief, '');
  assert.equal(out.count, 0);
  assert.equal(out.token_estimate, 0);
  assert.deepEqual(out.items, []);
  assert.equal(out.retrieval_ready, false);
  assert.equal(out.context_usable, false);
  assert.equal(out.detail, 'budget_insufficient');
  assert.equal(out.context_status, 'unavailable');
});

test('retrieve forwards an explicit scene and does not invent one', async () => {
  const calls = [];
  const client = new MemoryClient({ baseUrl: 'http://127.0.0.1:9', token: 't' });
  client.request = async (_method, path, body) => {
    calls.push({ path, body });
    return { status: 'FOUND', brief: 'ok', count: 1, token_estimate: 2, retrieval_ready: true, items: [], fragments: [] };
  };
  await client.retrieve({ query: '厨房里的锅', limit: 1 });
  assert.equal(calls[0].path, '/api/v1/retrieve');
  assert.equal(calls[0].body.scene_id, undefined);
  await client.retrieve({ query: '锅', scene_id: 'kitchen', scene_version: 'kitchen-v1', task_context_id: 'audit-task' });
  assert.equal(calls[1].body.scene_id, 'kitchen');
  assert.equal(calls[1].body.scene_version, 'kitchen-v1');
  assert.equal(calls[1].body.task_context_id, 'audit-task');
});
