import assert from 'node:assert/strict';
import test from 'node:test';
import { MnemosyneClient, MnemosyneClientError } from '../dist/index.js';

test('MCRE requires the agent grant and reports an older server explicitly', async () => {
  const baseUrl = 'http://127.0.0.1:1';
  const request = new MnemosyneClient({
    baseUrl, token: '', agentId: 'agent', agentToken: 'fixture',
    fetchImpl: async (url, init) => {
      assert.equal(url, baseUrl + '/api/v1/retrieve/mcre');
      assert.equal(init.headers['X-Agent-Id'], 'agent');
      assert.equal(init.headers['X-Agent-Token'], 'fixture');
      assert.deepEqual(JSON.parse(init.body), {
        query: 'orchids', bank_id: 'personal', task_context_id: 'fixture-task', token_budget: 4096,
      });
      return new Response('{}', { status: 404 });
    },
  });
  assert.throws(() => new MnemosyneClient({ baseUrl, token: '' }).retrieveMcre('x', 'personal', 'task'));
  await assert.rejects(request.retrieveMcre('orchids', 'personal', 'fixture-task'),
    (err) => err instanceof MnemosyneClientError && err.status === 404);
});
