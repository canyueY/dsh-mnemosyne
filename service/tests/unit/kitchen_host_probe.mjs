import { MnemosyneClient } from "../../sdk-ts/dist/index.js";
import { MemoryClient } from "../../../src/memory-client.js";
import { apply } from "../../../src/index.js";

const base = process.env.K1_BASE_URL;
const token = process.env.K1_TOKEN;
const agentId = process.env.K1_AGENT;
const agentToken = process.env.K1_AGENT_TOKEN;
const taskId = process.env.K1_TASK;
const out = { ok: false };

const ts = new MnemosyneClient({ baseUrl: base, token, agentId, agentToken });
const found = await ts.retrieve("宿主记录", {
  force: true,
  limit: 1,
  scene_id: "kitchen",
  scene_version: "kitchen-v1",
  task_context_id: taskId,
});
const blocked = await ts.retrieve("宿主记录", {
  force: true,
  limit: 1,
  scene_id: "kitchen",
  task_context_id: taskId,
  token_budget: 0,
});

const dsh = new MemoryClient({ baseUrl: base, token });
dsh.timeoutMs = 5000;
const original = dsh.request.bind(dsh);
dsh.request = async (method, path, body, opts) => {
  out.dsh_body = body;
  const headers = {
    Authorization: `Bearer ${token}`,
    "X-Agent-Id": agentId,
    "X-Agent-Token": agentToken,
    "Content-Type": "application/json",
    Accept: "application/json",
  };
  const response = await fetch(`${base}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(`HTTP ${response.status}`);
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
};
const viaClient = await dsh.retrieve({
  query: "宿主记录",
  force: true,
  limit: 1,
  scene_id: "kitchen",
  scene_version: "kitchen-v1",
  task_context_id: taskId,
});

const registered = [];
const dispose = await apply({
  tools: { register(tool) { registered.push(tool); return () => {}; } },
  get() { return null; },
}, {
  auto_start: false,
  base_url: base,
  token,
});
const tool = registered.find((item) => item.name === "memory_retrieve");
const viaTool = await tool.execute({
  query: "宿主记录",
  force: true,
  limit: 1,
  scene_id: "kitchen",
  scene_version: "kitchen-v1",
  task_context_id: taskId,
}, {});
if (typeof dispose === "function") dispose();

out.ok = true;
out.ts = {
  brief: found.brief,
  count: found.count,
  context_usable: found.context_usable,
  blocked_status: blocked.status,
  blocked_brief: blocked.brief,
  blocked_count: blocked.count,
  blocked_tokens: blocked.token_estimate,
  blocked_usable: blocked.context_usable,
};
out.dsh = {
  brief: viaClient.brief,
  task_context_id: out.dsh_body.task_context_id,
  scene_id: out.dsh_body.scene_id,
  scene_version: out.dsh_body.scene_version,
};
out.tool = { brief: viaTool.brief, count: viaTool.count, status: viaTool.status };
console.log(JSON.stringify(out));
