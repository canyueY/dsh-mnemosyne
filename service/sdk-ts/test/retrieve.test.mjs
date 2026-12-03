import assert from 'node:assert/strict';
import test from 'node:test';
import { normalizeRetrieval } from '../dist/index.js';

test('typescript client normalizes CONTEXT_UNAVAILABLE without nulls', () => {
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
  assert.equal(out.context_usable, false);
});
