import assert from 'node:assert/strict';
import { MemoryProcessHost } from '../../src/memory-process.js';

const [mode, pointer, rejectedPointer] = process.argv.slice(2);
const config = JSON.parse(await new Promise((resolve, reject) => {
  let body = '';
  process.stdin.setEncoding('utf8').on('data', part => { body += part; })
    .on('end', () => resolve(body)).on('error', reject);
}));
const host = new MemoryProcessHost({ releasePointer: pointer, token: config.nodeToken });
const opened = performance.now();
try {
  const info = await host.start();
  const readyMs = performance.now() - opened;
  const node = { 'X-Memory-Token': info.token };
  const agent = name => ({ 'X-Agent-Id': name, 'X-Agent-Token': config.agents[name] });
  const call = async (route, headers = node, body, method = body ? 'POST' : 'GET') => {
    const res = await fetch(info.baseUrl + '/api/v1' + route, {
      method, headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    return { status: res.status, json: await res.json() };
  };
  const health = await call('/health');
  assert.equal(health.status, 200);
  const notice = { bank_id: 'personal', recipient: 'reader', schema_version: 2, code: 'needs_review',
    delivery_key: 'wp11-canary' };
  const receipt = { ready_ms: readyMs, read_only: health.json.startup_read_only };
  if (mode === 'mirror' || mode === 'baseline') {
    assert.equal(receipt.read_only, true);
    const queries = config.queries;
    const result = await Promise.all(queries.map(body => call('/memories/search', node, body)));
    assert.ok(result.every(res => res.status === 200 && res.json.count === 1));
    receipt.results = result.map(res => res.json.items.map(row => [row.id, row.content, row.bank_id]));
    const forbidden = await call('/events/peer', agent('pilot'), notice);
    assert.equal(forbidden.status, 403);
    receipt.hash_inputs = queries.length;
    receipt.write_denied = true;
  } else if (mode === 'canary') {
    assert.equal(receipt.read_only, false);
    const intruder = new MemoryProcessHost({ releasePointer: pointer, token: config.nodeToken });
    try {
      await assert.rejects(intruder.start());
      assert.equal(intruder.info().pid, null);
    } finally {
      intruder.stop();
    }
    const oldMirror = new MemoryProcessHost({ releasePointer: rejectedPointer, token: config.nodeToken });
    try {
      await assert.rejects(oldMirror.start());
    } finally {
      oldMirror.stop();
    }
    const denied = await Promise.all([
      call('/events/peer', agent('reader'), notice),
      call('/events/peer', node, notice),
      call('/events/peer', agent('pilot'), { ...notice, bank_id: 'projects' }),
      call('/observations', agent('pilot'), { content: 'must not persist' }),
    ]);
    assert.deepEqual(denied.map(row => row.status), [403, 403, 403, 403]);
    const accepted = await call('/events/peer', agent('pilot'), notice);
    assert.equal(accepted.status, 200, JSON.stringify(accepted));
    receipt.event_id = accepted.json.event_id;
    receipt.denied = denied.length;
    receipt.second_writer_refused = true;
  } else {
    assert.equal(receipt.read_only, false);
    const payload = {
      type: 'episodic', status: 'candidate', bank_id: 'projects',
      content: mode === 'late' ? 'wp11late words' : 'wp11new words',
      idempotency_key: 'rollout-' + mode,
    };
    const created = await call('/memories', node, payload);
    assert.equal(created.status, 200, JSON.stringify(created));
    const visible = await call('/memories/search', node, { query: payload.content, banks: ['projects'], limit: 3 });
    assert.equal(visible.status, 200);
    assert.ok(visible.json.items.some(row => row.id === created.json.id));
    const restricted = await call('/memories/search', agent('pilot'), { query: payload.content, banks: ['projects'] });
    assert.equal(restricted.status, 403);
    receipt.memory_id = created.json.id;
    if (mode === 'cutover') {
      const changed = await call('/memories/' + config.updateId, node, {
        content: 'wp11amended revision', expected_version: 1,
      }, 'PATCH');
      assert.equal(changed.status, 200, JSON.stringify(changed));
      assert.equal(changed.json.version, 2);
      receipt.revised_id = changed.json.id;
    }
  }
  console.log(JSON.stringify(receipt));
} finally {
  const child = host.child;
  const stopped = child && new Promise(resolve => child.once('exit', resolve));
  host.stop();
  await stopped;
}
