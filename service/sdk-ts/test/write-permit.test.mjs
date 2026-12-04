import assert from 'node:assert/strict';
import test from 'node:test';
import { MnemosyneClient } from '../dist/index.js';

test('governed SDK methods keep scope credentials and permit headers on the intended call', async () => {
  const requests = [];
  const client = new MnemosyneClient({
    baseUrl: 'http://synthetic.invalid',
    token: 'isolated-node',
    fetchImpl: async (url, options) => {
      requests.push({ path: new URL(url).pathname, ...options });
      return new Response(JSON.stringify({ permit_id: 'fixture-id', permit_token: 'fixture-permit' }));
    },
  });
  const grant = { agentId: 'fixture-agent', grantId: 'fixture-grant', agentToken: 'fixture-token' };
  const issued = await client.issueWritePermit(grant, 'learning.apply', 'row-1');
  const permit = { ...grant, permitId: issued.permit_id, permitToken: issued.permit_token };
  await client.applyLearningUpdate('row-1', true, permit);
  await client.rollbackLearningUpdate('row-1', true, permit);
  await client.executionAdopt('prop-1', permit);
  await client.readWritePermit(permit);
  await client.writeAgentGrant('agent:synthetic', { banks: ['personal'] }, permit);
  await client.revokeAgentGrant('agent:synthetic', 'isolated', permit);
  await client.health();
  assert.deepEqual(requests.map(request => request.path), [
    '/api/v1/write-permits',
    '/api/v1/cognition/learning-updates/row-1/apply',
    '/api/v1/cognition/learning-updates/row-1/rollback',
    '/api/v1/cognition/executions/prop-1/adopt',
    '/api/v1/write-permits/fixture-id/receipt',
    '/api/v1/agents/agent%3Asynthetic/grants',
    '/api/v1/agents/agent%3Asynthetic/revoke',
    '/api/v1/health',
  ]);
  assert.deepEqual(JSON.parse(requests[0].body), { operation: 'learning.apply', target_id: 'row-1', payload: {} });
  assert.equal(requests[0].headers['X-Permit-Agent-Token'], grant.agentToken);
  assert.equal(requests[0].headers['X-Write-Permit-Token'], undefined);
  for (const request of requests.slice(1, 7)) {
    assert.equal(request.headers['X-Permit-Grant-Id'], grant.grantId);
    assert.equal(request.headers['X-Write-Permit-Id'], permit.permitId);
    assert.equal(request.headers['X-Write-Permit-Token'], permit.permitToken);
  }
  assert.equal(requests[7].headers['X-Permit-Agent-Token'], undefined);
  assert.equal(requests[7].headers['X-Write-Permit-Token'], undefined);
});
