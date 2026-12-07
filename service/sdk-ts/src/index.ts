/** Minimal Mnemosyne Node REST client (Python SDK parity subset). */

export type MnemosyneClientOptions = {
  baseUrl: string;
  token: string;
  agentId?: string;
  agentToken?: string;
  fetchImpl?: typeof fetch;
};

export type PeerVersion = 1 | 2;
export type PeerCapability = "notice" | "ack" | "review_status";
export type PeerNotice = {
  bank_id: string;
  recipient: string;
  delivery_key: string;
} & (
  { schema_version: 1; code: "candidate" } |
  { schema_version: 2; code: "candidate" | "needs_review" | "deferred"; correlation_id?: string }
);
export type PeerContract = {
  schema_version: PeerVersion;
  capabilities: PeerCapability[];
  delivery: "at_least_once_until_ack";
  effect: "notification_only";
};
export type PeerReceipt = { event_id: string; duplicate: boolean; state: "accepted" | "acknowledged" };

export type WritePermitGrant = { agentId: string; grantId: string; agentToken: string };
export type WritePermit = WritePermitGrant & { permitId: string; permitToken: string };

function permitHeaders(grant: WritePermitGrant, permit?: WritePermit): Record<string, string> {
  return {
    "X-Permit-Agent-Id": grant.agentId,
    "X-Permit-Grant-Id": grant.grantId,
    "X-Permit-Agent-Token": grant.agentToken,
    ...(permit ? { "X-Write-Permit-Id": permit.permitId, "X-Write-Permit-Token": permit.permitToken } : {}),
  };
}

export class MnemosyneClientError extends Error {
  status: number;
  body: unknown;
  constructor(message: string, status: number, body: unknown) {
    super(message);
    this.name = "MnemosyneClientError";
    this.status = status;
    this.body = body;
  }
}

export class MnemosyneClient {
  private baseUrl: string;
  private token: string;
  private agentId?: string;
  private agentToken?: string;
  private fetchImpl: typeof fetch;

  constructor(opts: MnemosyneClientOptions) {
    this.baseUrl = opts.baseUrl.replace(/\/$/, "");
    this.token = opts.token;
    this.agentId = opts.agentId;
    this.agentToken = opts.agentToken;
    this.fetchImpl = opts.fetchImpl ?? fetch;
  }

  private headers(extra?: Record<string, string>): Record<string, string> {
    const h: Record<string, string> = {
      Authorization: `Bearer ${this.token}`,
      "Content-Type": "application/json",
      ...extra,
    };
    if (this.agentId && this.agentToken) {
      h["X-Agent-Id"] = this.agentId;
      h["X-Agent-Token"] = this.agentToken;
    }
    return h;
  }

  private async request<T>(
    method: string,
    path: string,
    body?: unknown,
    extraHeaders?: Record<string, string>,
  ): Promise<T> {
    const res = await this.fetchImpl(`${this.baseUrl}${path}`, {
      method,
      headers: this.headers(extraHeaders),
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail =
        typeof data === "object" && data && "detail" in data
          ? JSON.stringify((data as { detail: unknown }).detail)
          : res.statusText;
      throw new MnemosyneClientError(detail || res.statusText, res.status, data);
    }
    return data as T;
  }

  negotiatePeerEvents(versions: PeerVersion[] = [2, 1], required: PeerCapability[] = ["notice", "ack"]) {
    const query = new URLSearchParams({ versions: versions.join(","), require: required.join(",") });
    return this.request<PeerContract>("GET", "/api/v1/events/peer/contract?" + query);
  }

  publishPeerEvent(notice: PeerNotice) {
    return this.request<PeerReceipt>("POST", "/api/v1/events/peer", notice);
  }

  pollPeerEvents(bankId: string, version: PeerVersion, limit = 32) {
    const query = new URLSearchParams({ bank_id: bankId, version: String(version), limit: String(limit) });
    return this.request<{ schema_version: PeerVersion; events: unknown[] }>(
      "GET", "/api/v1/events/peer?" + query);
  }

  ackPeerEvent(bankId: string, eventId: string) {
    const query = new URLSearchParams({ bank_id: bankId });
    return this.request<PeerReceipt>("POST",
      "/api/v1/events/peer/" + encodeURIComponent(eventId) + "/ack?" + query);
  }

  issueWritePermit(grant: WritePermitGrant, operation: string, targetId: string,
                   payload: Record<string, unknown> = {}) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/write-permits",
      { operation, target_id: targetId, payload }, permitHeaders(grant));
  }

  readWritePermit(permit: WritePermit) {
    return this.request<Record<string, unknown>>("GET",
      `/api/v1/write-permits/${encodeURIComponent(permit.permitId)}/receipt`,
      undefined, permitHeaders(permit, permit));
  }

  writeAgentGrant(agentId: string, payload: Record<string, unknown>, permit: WritePermit) {
    return this.request<Record<string, unknown>>("POST", `/api/v1/agents/${encodeURIComponent(agentId)}/grants`,
      payload, permitHeaders(permit, permit));
  }

  revokeAgentGrant(agentId: string, reason: string, permit: WritePermit) {
    return this.request<Record<string, unknown>>("POST", `/api/v1/agents/${encodeURIComponent(agentId)}/revoke`,
      { reason }, permitHeaders(permit, permit));
  }

  health() {
    return this.request<Record<string, unknown>>("GET", "/api/v1/health");
  }

  captureSenseNow(payload: Record<string, unknown>) {
    if (!this.agentId || !this.agentToken) throw new Error("agent_credentials_required");
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/sensenow/captures", payload);
  }

  contract() {
    return this.request<Record<string, unknown>>("GET", "/api/v1/contract");
  }

  node() {
    return this.request<Record<string, unknown>>("GET", "/api/v1/node");
  }

  observe(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/observations", payload);
  }

  propose(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/memories", payload);
  }

  search(query: string, extra: Record<string, unknown> = {}) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/memories/search", {
      query,
      ...extra,
    });
  }

  retrieveMcre(query: string, bankId: string, taskContextId: string, tokenBudget = 4096) {
    if (!this.agentId || !this.agentToken) throw new Error("MCRE requires an agent grant");
    return this.request<Record<string, unknown>>("POST", "/api/v1/retrieve/mcre",
      { query, bank_id: bankId, task_context_id: taskContextId, token_budget: tokenBudget });
  }

  async retrieve(query: string, extra: Record<string, unknown> = {}) {
    const body: Record<string, unknown> = { query };
    for (const key of ["limit", "mode", "token_budget", "scene_id", "scene_version", "force", "domain", "task_context_id"]) {
      const value = extra[key];
      if (value !== undefined && value !== null && value !== "") body[key] = value;
    }
    const result = await this.request<Record<string, unknown>>("POST", "/api/v1/retrieve", body);
    return normalizeRetrieval(result);
  }

  feedback(memoryId: string, opts: { useful?: boolean; incorrect?: boolean; note?: string; feedbackKind?: string }) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/feedback", {
      memory_id: memoryId,
      useful: opts.useful,
      incorrect: opts.incorrect,
      note: opts.note ?? "",
      producer: "mnemosyne-ts-sdk",
      feedback_kind: opts.feedbackKind ?? "unclassified",
    });
  }

  selectAnswer(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/answers/select", payload);
  }

  recordSessionMessage(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/sessions/messages", payload);
  }

  recordSessionDelivery(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/sessions/deliveries", payload);
  }

  saveSessionCheckpoint(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/sessions/checkpoints", payload);
  }

  getSessionCheckpoint(checkpointId: string) {
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/v1/cognition/sessions/checkpoints/${encodeURIComponent(checkpointId)}`,
    );
  }

  resumeSessionCheckpoint(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/sessions/checkpoints/resume", payload);
  }

  recordUsageReceipt(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/usage/receipts", payload);
  }

  usageReport(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/usage/report", payload);
  }

  planExecution(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/executions/plan", payload);
  }

  executionSave(proposalId: string) {
    return this.request<Record<string, unknown>>(
      "POST",
      `/api/v1/cognition/executions/${encodeURIComponent(proposalId)}/save`,
    );
  }

  executionAdopt(proposalId: string, permit?: WritePermit) {
    return this.request<Record<string, unknown>>(
      "POST",
      `/api/v1/cognition/executions/${encodeURIComponent(proposalId)}/adopt`,
      undefined, permit ? permitHeaders(permit, permit) : undefined,
    );
  }

  executionConfirm(proposalId: string) {
    return this.request<Record<string, unknown>>(
      "POST",
      `/api/v1/cognition/executions/${encodeURIComponent(proposalId)}/confirm`,
    );
  }

  executionObserve(proposalId: string, payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>(
      "POST",
      `/api/v1/cognition/executions/${encodeURIComponent(proposalId)}/observe`,
      payload,
    );
  }

  runCognitiveTask(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/tasks/run", payload);
  }

  registerValidationSuite(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/validation-suites", payload);
  }

  recordCognitiveResult(runId: string, payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", `/api/v1/cognition/tasks/${encodeURIComponent(runId)}/feedback`, payload);
  }

  proposeLearningUpdate(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/learning-updates", payload);
  }

  evaluateLearningUpdate(updateId: string) {
    return this.request<Record<string, unknown>>("POST", `/api/v1/cognition/learning-updates/${encodeURIComponent(updateId)}/evaluate`);
  }

  applyLearningUpdate(updateId: string, confirm = false, permit?: WritePermit) {
    return this.request<Record<string, unknown>>("POST",
      `/api/v1/cognition/learning-updates/${encodeURIComponent(updateId)}/apply?confirm=${confirm}`,
      undefined, permit ? permitHeaders(permit, permit) : undefined);
  }

  rollbackLearningUpdate(updateId: string, confirm = false, permit?: WritePermit) {
    return this.request<Record<string, unknown>>("POST", `/api/v1/cognition/learning-updates/${encodeURIComponent(updateId)}/rollback?confirm=${confirm}`,
      undefined, permit ? permitHeaders(permit, permit) : undefined);
  }

  recordProfileHypothesis(payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/cognition/profile-hypotheses", payload);
  }
}

export type RetrievalResult = {
  status: string;
  brief: string;
  count: number;
  token_estimate: number;
  items: unknown[];
  fragments: unknown[];
  retrieval_ready: boolean;
  context_usable: boolean;
  detail?: string;
  context_status?: string;
};

export function normalizeRetrieval(result: Record<string, unknown> | null | undefined): RetrievalResult {
  const raw = result ?? {};
  const status = String(raw.status ?? "");
  const blocked = status === "CONTEXT_UNAVAILABLE";
  const brief = blocked || raw.brief == null ? "" : String(raw.brief);
  const count = blocked || raw.count == null ? 0 : Number(raw.count);
  const tokenEstimate = blocked || raw.token_estimate == null ? 0 : Number(raw.token_estimate);
  return {
    ...raw,
    status,
    brief,
    count: Number.isFinite(count) ? count : 0,
    token_estimate: Number.isFinite(tokenEstimate) ? tokenEstimate : 0,
    items: blocked || !Array.isArray(raw.items) ? [] : raw.items,
    fragments: blocked || !Array.isArray(raw.fragments) ? [] : raw.fragments,
    retrieval_ready: blocked ? false : Boolean(raw.retrieval_ready),
    context_usable: blocked ? false : brief.length > 0,
    detail: blocked ? String(raw.detail ?? "budget_insufficient") : raw.detail as string | undefined,
    context_status: blocked ? String(raw.context_status ?? "unavailable") : raw.context_status as string | undefined,
  };
}
