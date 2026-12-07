/**
 * REST client for mnemosyne service (127.0.0.1).
 * SPDX-License-Identifier: Apache-2.0
 */

import { AsyncLocalStorage } from 'node:async_hooks';
import { randomBytes } from 'node:crypto';

const toolRuns = new AsyncLocalStorage();

export function withMemoryToolRun(fn) {
  return toolRuns.run(randomBytes(16).toString('hex'), fn);
}

export class MemoryClient {
  /**
   * @param {{ baseUrl: string, token: string, timeoutMs?: number }} opts
   */
  constructor(opts) {
    this.baseUrl = String(opts.baseUrl || '').replace(/\/$/, '');
    this.token = String(opts.token || '');
    this.timeoutMs = Number(opts.timeoutMs || 15000);
  }

  /**
   * @param {string} method
   * @param {string} path
   * @param {unknown} [body]
   * @param {{ signal?: AbortSignal }} [opts]
   */
  async request(method, path, body, opts = {}) {
    const toolRun = toolRuns.getStore();
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), this.timeoutMs);
    const outer = opts.signal;
    const onOuterAbort = () => ctrl.abort(outer?.reason);
    if (outer) {
      if (outer.aborted) ctrl.abort(outer.reason);
      else outer.addEventListener('abort', onOuterAbort, { once: true });
    }
    try {
      const res = await fetch(`${this.baseUrl}${path}`, {
        method,
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
          Authorization: `Bearer ${this.token}`,
          ...opts.headers,
          ...(toolRun ? { 'X-Mnemosyne-Tool-Run': toolRun } : {}),
        },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: ctrl.signal,
      });
      const text = await res.text();
      let data = null;
      try { data = text ? JSON.parse(text) : null; } catch { data = { raw: text }; }
      if (!res.ok) {
        const err = new Error(data?.message || `HTTP ${res.status}`);
        err.status = res.status;
        err.data = data;
        throw err;
      }
      return data;
    } finally {
      clearTimeout(timer);
      if (outer) outer.removeEventListener('abort', onOuterAbort);
    }
  }

  negotiatePeerEvents(versions, required, opts) {
    const query = new URLSearchParams({ versions: versions.join(','), require: required.join(',') });
    return this.request('GET', '/api/v1/events/peer/contract?' + query, undefined, opts);
  }

  publishPeerEvent(body, opts) {
    return this.request('POST', '/api/v1/events/peer', body, opts);
  }

  pollPeerEvents(bankId, version, opts) {
    const query = new URLSearchParams({ bank_id: bankId, version });
    return this.request('GET', '/api/v1/events/peer?' + query, undefined, opts);
  }

  ackPeerEvent(bankId, eventId, opts) {
    const query = new URLSearchParams({ bank_id: bankId });
    return this.request('POST', '/api/v1/events/peer/' + encodeURIComponent(eventId) + '/ack?' + query, undefined, opts);
  }

  compilePolicy(body, opts) {
    return this.request('POST', '/api/v1/cognition/wp07/compile', body, opts);
  }

  verifyPolicyArtifact(artifact, opts) {
    return this.request('POST', '/api/v1/cognition/wp07/verify', artifact, opts);
  }

  async executePolicy(id, body, permit, opts = {}) {
    const { agentId, grantId, agentToken, permitId, permitToken } = permit ?? {};
    if (![agentId, grantId, agentToken, permitId, permitToken].every((value) => typeof value === 'string' && value)) {
      throw new TypeError('Policy execution requires a scoped Permit');
    }
    const headers = {
      ...opts.headers,
      'X-Permit-Agent-Id': agentId,
      'X-Permit-Grant-Id': grantId,
      'X-Permit-Agent-Token': agentToken,
      'X-Write-Permit-Id': permitId,
      'X-Write-Permit-Token': permitToken,
    };
    const path = '/api/v1/cognition/wp07/artifacts/' + encodeURIComponent(id) + '/execute';
    try {
      return await this.request('POST', path, body, { ...opts, headers });
    } catch (error) {
      if (error.status && error.data?.detail?.code !== 'commit_unknown' && error.status < 500) throw error;
      if (opts.signal?.aborted) return { status: 'commit_unknown', reconciliation: 'cancelled', permitId };
    }
    try {
      const proof = await this.request(
        'GET', '/api/v1/write-permits/' + encodeURIComponent(permitId) + '/receipt',
        undefined, { ...opts, headers },
      );
      if (proof.status === 'not_consumed') return { status: 'not_consumed', permitId };
      if (proof.status === 'committed' && proof.receipt?.operation === 'policy.execute'
          && proof.receipt.round_id === id && proof.receipt.permit_id === permitId) {
        return { ...proof.receipt.summary, status: 'committed', reconciled: true, write_permit: proof };
      }
    } catch {
      // A failed read leaves the write outcome unknown.
    }
    return { status: 'commit_unknown', reconciliation: 'unavailable', permitId };
  }

  pollPolicyReminder(id, body, opts) {
    return this.request('POST', '/api/v1/cognition/wp07/reminders/' + encodeURIComponent(id) + '/poll', body, opts);
  }

  health(opts) { return this.request('GET', '/api/v1/health', undefined, opts); }
  search(body, opts) { return this.request('POST', '/api/v1/memories/search', body, opts); }
  get(id, includeEvidence = false, opts) {
    const q = includeEvidence ? '?include_evidence=true' : '';
    return this.request('GET', `/api/v1/memories/${encodeURIComponent(id)}${q}`, undefined, opts);
  }
  propose(body, opts) { return this.request('POST', '/api/v1/memories', body, opts); }
  update(id, body, opts) { return this.request('PATCH', `/api/v1/memories/${encodeURIComponent(id)}`, body, opts); }
  forget(id, hard = false, opts) {
    const q = hard ? '?hard=true' : '';
    return this.request('DELETE', `/api/v1/memories/${encodeURIComponent(id)}${q}`, undefined, opts);
  }
  observe(body, opts) { return this.request('POST', '/api/v1/observations', body, opts); }
  feedback(body, opts) { return this.request('POST', '/api/v1/feedback', body, opts); }
  context(body, opts) { return this.request('POST', '/api/v1/contexts/build', body, opts); }

  retrieveMcre(body, { agentId, agentToken, signal } = {}) {
    if (!agentId || !agentToken) throw new Error("MCRE requires an agent grant");
    return this.request('POST', '/api/v1/retrieve/mcre', body, {
      signal,
      headers: { 'X-Agent-Id': agentId, 'X-Agent-Token': agentToken },
    });
  }

  async retrieve(body = {}, opts = {}) {
    const payload = { query: body.query || '' };
    for (const key of ['force', 'limit', 'mode', 'token_budget', 'scene_id', 'scene_version', 'domain', 'task_context_id']) {
      if (body[key] !== undefined && body[key] !== null && body[key] !== '') payload[key] = body[key];
    }
    const result = await this.request('POST', '/api/v1/retrieve', payload, opts);
    return normalizeRetrieval(result);
  }
  task(id, opts) { return this.request('GET', `/api/v1/tasks/${encodeURIComponent(id)}`, undefined, opts); }

  /**
   * 显式答案选择。故障时返回 unavailable 信封，不把 Top1 search 伪造成 chosen。
   */
  async selectAnswer(body = {}, opts = {}) {
    try {
      const result = await this.request('POST', '/api/v1/cognition/answers/select', body, opts);
      return normalizeSelectionDelivery(result);
    } catch (err) {
      return unavailableSelection(err);
    }
  }

  /** 会话消息账本：稳定键去重；重放不增加事实支持。 */
  recordSessionMessage(body, opts) {
    return this.request('POST', '/api/v1/cognition/sessions/messages', body, opts);
  }

  /** 交付账本：只证明宿主交付，不证明模型理解。 */
  recordSessionDelivery(body, opts) {
    return this.request('POST', '/api/v1/cognition/sessions/deliveries', body, opts);
  }

  saveSessionCheckpoint(body, opts) {
    return this.request('POST', '/api/v1/cognition/sessions/checkpoints', body, opts);
  }

  getSessionCheckpoint(checkpointId, opts) {
    return this.request(
      'GET',
      `/api/v1/cognition/sessions/checkpoints/${encodeURIComponent(checkpointId)}`,
      undefined,
      opts,
    );
  }

  resumeSessionCheckpoint(body, opts) {
    return this.request('POST', '/api/v1/cognition/sessions/checkpoints/resume', body, opts);
  }

  /** 宿主 usage 回执；缺省时 Node 侧记 unknown，不转零。 */
  recordUsageReceipt(body, opts) {
    return this.request('POST', '/api/v1/cognition/usage/receipts', body, opts);
  }

  usageReport(body, opts) {
    return this.request('POST', '/api/v1/cognition/usage/report', body, opts);
  }

  routeCognition(body, opts) {
    return this.request('POST', '/api/v1/cognition/ccp/route', body, opts);
  }

  recordPreference(body, opts) {
    return this.request('POST', '/api/v1/cognition/preferences', body, opts);
  }

  projectPreferences(body, opts) {
    return this.request('POST', '/api/v1/cognition/preferences/project', body, opts);
  }

  recordExpression(body, opts) {
    return this.request('POST', '/api/v1/cognition/expression', body, opts);
  }

  filterExpression(body, opts) {
    return this.request('POST', '/api/v1/cognition/expression/filter', body, opts);
  }

  withdrawExpressionSource(body, opts) {
    return this.request('POST', '/api/v1/cognition/expression/withdraw', body, opts);
  }

  recordWorkAttempt(body, opts) {
    return this.request('POST', '/api/v1/cognition/ccp/attempts', body, opts);
  }

  recordWorkHandoff(body, opts) {
    return this.request('POST', '/api/v1/cognition/ccp/handoff', body, opts);
  }

  projectWorkHandoff(body, opts) {
    return this.request('POST', '/api/v1/cognition/ccp/handoff/project', body, opts);
  }

  projectNarrative(body, opts) {
    return this.request('POST', '/api/v1/cognition/narrative/project', body, opts);
  }

  projectNeedUrgency(body, opts) {
    return this.request('POST', '/api/v1/cognition/n1/need-urgency', body, opts);
  }

  projectAffordances(body, opts) {
    return this.request('POST', '/api/v1/cognition/n1/affordances/project', body, opts);
  }

  routeDualSystem(body, opts) {
    return this.request('POST', '/api/v1/cognition/n1/dual-system/route', body, opts);
  }

  registerPrediction(body, opts) {
    return this.request('POST', '/api/v1/cognition/predictions', body, opts);
  }

  recordPredictionOutcome(predictionId, body, opts) {
    return this.request('POST', `/api/v1/cognition/predictions/${encodeURIComponent(predictionId)}/outcomes`, body, opts);
  }

  createPerception(body, opts) {
    return this.request('POST', '/api/v1/cognition/perceptions', body, opts);
  }

  getPerception(runId, opts) {
    return this.request('GET', `/api/v1/cognition/perceptions/${encodeURIComponent(runId)}`, undefined, opts);
  }

  patchPerception(runId, body, opts) {
    return this.request('POST', `/api/v1/cognition/perceptions/${encodeURIComponent(runId)}/patches`, body, opts);
  }

  createDemonstration(body, opts) {
    return this.request('POST', '/api/v1/cognition/demonstrations', body, opts);
  }

  reproduceDemonstration(demonstrationId, body, opts) {
    return this.request(
      'POST',
      `/api/v1/cognition/demonstrations/${encodeURIComponent(demonstrationId)}/reproduce`,
      body,
      opts,
    );
  }
}

export function normalizeSelectionDelivery(result) {
  const status = String(result?.status || 'unknown');
  const delivery = {
    ok: true,
    availability: 'available',
    status,
    decision_id: result?.decision_id || null,
    selected: Array.isArray(result?.selected) ? result.selected : [],
    alternatives: Array.isArray(result?.alternatives) ? result.alternatives : [],
    evidence_refs: Array.isArray(result?.evidence_refs) ? result.evidence_refs : [],
    counterevidence_refs: Array.isArray(result?.counterevidence_refs) ? result.counterevidence_refs : [],
    applicability: result?.applicability || {},
    reason_codes: Array.isArray(result?.reason_codes) ? result.reason_codes : [],
    checks_complete: Boolean(result?.checks_complete),
    wrote_verified: false,
    budget_usage: result?.budget_usage || {},
    trace_id: result?.trace_id || null,
    raw: result,
  };
  if (status === 'partial' || status === 'unknown') {
    delivery.boundary = {
      not_top1_fact: true,
      labeled: true,
      message: status === 'partial'
        ? 'partial selection: candidates labeled, not definitive fact'
        : 'unknown: insufficient evidence or unsupported/budget; do not invent Top1 fact',
    };
  }
  return delivery;
}

export function normalizeRetrieval(result) {
  const raw = result && typeof result === 'object' ? result : {};
  const status = String(raw.status ?? '');
  const blocked = status === 'CONTEXT_UNAVAILABLE';
  const brief = blocked || raw.brief == null ? '' : String(raw.brief);
  const count = blocked || raw.count == null ? 0 : Number(raw.count);
  const tokenEstimate = blocked || raw.token_estimate == null ? 0 : Number(raw.token_estimate);
  return JSON.parse(JSON.stringify({
    ...raw,
    status,
    brief,
    count: Number.isFinite(count) ? count : 0,
    token_estimate: Number.isFinite(tokenEstimate) ? tokenEstimate : 0,
    items: blocked || !Array.isArray(raw.items) ? [] : raw.items,
    fragments: blocked || !Array.isArray(raw.fragments) ? [] : raw.fragments,
    retrieval_ready: blocked ? false : Boolean(raw.retrieval_ready),
    context_usable: blocked ? false : brief.length > 0,
    detail: blocked ? String(raw.detail ?? 'budget_insufficient') : raw.detail,
    context_status: blocked ? String(raw.context_status ?? 'unavailable') : raw.context_status,
  }));
}

export function unavailableSelection(err) {
  const status = err?.status || err?.statusCode || null;
  const message = String(err?.message || err || 'memory node unavailable');
  return {
    ok: false,
    availability: 'unavailable',
    status: 'unavailable',
    selected: [],
    alternatives: [],
    evidence_refs: [],
    reason_codes: ['node_unavailable'],
    wrote_verified: false,
    checks_complete: false,
    error: {
      http_status: status,
      message,
      kind: status === 503 || /timeout|abort|network|ECONN|503/i.test(message)
        ? 'transport_or_service_failure'
        : 'request_failed',
    },
    boundary: {
      not_top1_fact: true,
      not_evidence_absence: true,
      message: 'Node unavailable — do not treat as missing counterevidence or fall back to unlabeled Top1 search hit as fact',
    },
  };
}
