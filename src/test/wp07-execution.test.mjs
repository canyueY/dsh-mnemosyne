import assert from 'node:assert/strict';
import test from 'node:test';
import { MemoryClient } from '../memory-client.js';

const permit = {
  agentId: 'test-agent', grantId: 'test-grant', agentToken: 'test-agent-token',
  permitId: 'test-permit', permitToken: 'test-permit-token',
};

for (const status of ['committed', 'not_consumed', 'unavailable']) {
  test(`Policy execute reconciles ${status} without resubmitting`, async () => {
    const client = new MemoryClient({ baseUrl: 'http://127.0.0.1', token: 'fixture' });
    const methods = [];
    client.request = async (method, path, body, { headers }) => {
      methods.push(method);
      assert.equal(headers['X-Write-Permit-Id'], permit.permitId);
      if (method === 'POST') {
        assert.match(path, /artifacts\/fixture\/execute$/);
        assert.equal(body.confirmed, true);
        throw Object.assign(new Error('response lost'), { status: 503, data: { detail: { code: 'commit_unknown' } } });
      }
      assert.match(path, /write-permits\/test-permit\/receipt$/);
      if (status === 'unavailable') throw new Error('reconciliation unavailable');
      if (status === 'not_consumed') return { status };
      return { status, receipt: {
        operation: 'policy.execute', round_id: 'fixture', permit_id: permit.permitId, summary: { phase: 'executed' },
      } };
    };
    const result = await client.executePolicy('fixture', { confirmed: true }, permit);
    assert.deepEqual(methods, ['POST', 'GET']);
    assert.equal(result.status, status === 'unavailable' ? 'commit_unknown' : status);
    assert.equal(result.phase, status === 'committed' ? 'executed' : undefined);
  });
}

test('Policy execute preserves a definitive authorization denial', async () => {
  const client = new MemoryClient({ baseUrl: 'http://127.0.0.1', token: 'fixture' });
  const methods = [];
  client.request = async (method) => {
    methods.push(method);
    throw Object.assign(new Error('denied'), { status: 403 });
  };
  await assert.rejects(client.executePolicy('fixture', { confirmed: true }, permit), { status: 403 });
  assert.deepEqual(methods, ['POST']);
});
