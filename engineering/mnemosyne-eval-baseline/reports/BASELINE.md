# 检索质量与晋升证据门 · 哈希基线

状态：**measured + F3 fixed**（基线含 2 条真实保护级缺陷；F3 已修复并复验）
更新：2026-11-27
基线 run_id：`evalbase-20261127-065453-7daf6144`（修复前，overall_pass=False）
复验 run_id：`evalbase-20261127-070146-83caa254`（修复后，overall_pass=True）
回执：`reports/receipt-evalbase-20261127-065453-7daf6144.json` · `reports/receipt-evalbase-20261127-070146-83caa254.json`

## 运行环境

- Node HEAD：`6ac41517e6d43c02a41a2ea2bd24058f7a08f38f`（feat/shallow-memory-lifecycle，与重构包基线一致）
- 解释器：`C:\Users\残月Y\AppData\Local\Programs\Python\Python310\python.exe`（3.10.11，pytest 7.4.3 可用）
- 命令：`<Python310> engineering/mnemosyne-eval-baseline/tools/run_eval.py`（任意目录可跑）
- 隔离：每次运行 tempfile 新建 Database；冻结时钟 `2026-11-27T00:00:00Z`（patch core.service / knowledge.store / claims.store 的 `_now`）；不读写任何正式 Bank
- 确定性：连续两次运行分组指标与晋升结果完全一致

## 题库

- `data/retrieval_cases.json`：10 条合成语料（personal ×9 + projects ×1）+ 14 条查询，分 7 组
- `data/promotion_cases.json`：13 条晋升/证据门契约用例
- `data/eval-protocol.json`：预注册指标、判定规则、环境约束
- 检索质量用 `force=True` 测量（分离意图门控与召回/排序）；planner 默认判定逐条记录
- 对应验收规格：AT04/AT05/AT08/AT09/AT14/AT23/AT24/AT46/AT51

## 结果

### 检索（k=5）

| 组 | n | hit@5 | MRR | 说明 |
|---|---|---|---|---|
| lexical | 4 | **1.0** | 0.75 | 词面命中正常；MRR 被 working 副本压位（F5） |
| paraphrase | 3 | **0.0** | 0.0 | 西红柿/番茄、土豆/马铃薯、单车/自行车零词面重叠 → 全部 NO_MATCH（F1） |
| conflict | 1 | 1.0 | 1.0 | 冲突双方均可检索，反证覆盖通过 |
| isolation | 2 | 1.0 | 1.0 | 默认不泄漏 projects；显式 banks 走 service.search 命中 |
| suppression | 2 | — | — | 对象级排除通过；**内容级泄漏 2 条（F3）** |
| unknown | 1 | — | — | 语料外查询无假命中 |
| temporal | 1 | 1.0 | 0.5 | historical 模式过期记录可检查 |
| 总计（可计分 10） | 14 | 0.7 | 0.55 | |

### 晋升证据门

**13/13 通过**（contract_pass_rate=1.0，false_promotion=0）：
缺 Claim / 缺 Evidence / 未 verified / 跨 Bank / generated 非证据 / 同源不独立 / 反证 disputed / 未 valid 全部拒绝且状态不变；verified Claim + 独立证据正向激活通过；单句、推断+force_activate+有用计数、反馈均不晋升、不改置信度。

### 语义诚实性

所有返回 item `fusion.embedding_kind=hash`；`embedding_meta.quality=offline_hash_not_semantic_model`，`do_not_overclaim=true`。0 条冒充。

## 发现（按影响排序）

- **F3 · 内容级抑制泄漏（保护级）——已修复**：`capture_observation` 自动生成 working/active 记忆副本，不继承语义候选的 `expires_at`/`invalidated`。Q10（过期）与 Q11（撤回）的原对象被正确排除，但同内容 working 副本仍可检索。修复见下节。
- **F1 · 语义缺口（被测量的核心缺口）——注入口已修，provider 待宿主配置**：召回层只有 FTS/LIKE 二字滑窗，哈希向量只做已召回项的加分重排，无同义能力。paraphrase 组 hit@5=0.0 即哈希基线对照分。fusion/sidepath 已改走 EmbeddingProvider 注入口（见阶段 A 节）；真实 provider 由宿主配置后按同一题库 A/B（预登记 `semantic_ab`，当前 blocked_pending_host_provider）。
- **F2 · planner 默认不检索关键词查询**：14 条查询默认全部 `no_retrieval_signal`（NOT_NEEDED）。宿主若用关键词式记忆查询，默认链路不触发检索；需 force 或任务句式。是设计行为还是宿主契约缺口，待 W02/W03 明确。
- **F4 · run_retrieve 不透传 banks——Grok 已修，待复核关闭**：Grok W03 批的 pipeline.py 已在主查询与 deepen 两路 `SearchQuery(banks=banks)`，kitchen 矩阵有 Bank 交集实际断言。Q09 仍走 `service.search`；K1 落地后用 run_retrieve 跨 bank 阴性用例复核后关闭。
- **F5 · 重复副本占据 top-k**：working 副本与语义候选同内容并列返回（lexical MRR 0.75、temporal 0.5 的直接原因），对应 Roadmap D"重复控制"。

## F3 修复与验证（2026-11-27）

改动（`service/src/cognitive_memory/core/service.py`）：

- 新增 `_sync_working_siblings`：按 `metadata.from_observation` 定位同观察的 working 副本；派生记忆 invalidated → 副本同步 invalidated；派生记忆带 expires_at → 副本取更早到期（SQL `julianday` 比较，不放宽已有到期）。原文 observations 与版本审计保留；historical 模式过期件仍可检查。
- 调用点：`update_memory`（失效/到期变更）、`propose_memory`（提案带到期）、`forget_memory` 硬删除路径。
- 不自动复活：原记忆从 invalidated 恢复，working 副本不随之复活（复活需显式治理操作）。

验证：

- 新增回归 `service/tests/unit/test_working_sibling_governance.py`：6/6 passed（到期传播+historical 可检查、失效级联、硬删除级联、最早到期胜出且不放宽、普通更新不误伤、不自动复活）。
- 题库复验 `evalbase-20261127-070146-83caa254`：protected_violations=0，overall_pass=True；lexical/paraphrase/conflict/isolation/promotion 各项与修复前一致（无测量行为回归）。
- 改动前完整基线 548 passed / 0 failed；改动后完整回归 **561 passed / 0 failed**（548 原有 + 6 F3 回归 + 7 Grok 新增 kitchen 用例；143s）。
- 并行工作归属：Grok 在本轮期间向同仓库写入 W03 场景批（`retrieval/scene.py`、`tests/unit/test_kitchen_matrix.py` 为新增未跟踪文件，pipeline.py 亦被其修改）。首次改动后回归中 `test_kitchen_matrix::test_assist_fusion_depth_and_current_expiry` 失败一次；该用例单跑通过、与 F3 测试合跑 13/13 通过，且 F3 改动在该用例中不触发（无 observation/source_ids）；失败时刻与 Grok 修改 pipeline.py 的时刻重叠。归属为并行编辑/顺序依赖，非 F3 回归。F3 diff 核验：service.py +62/-0。

## 阶段 A：语义注入口修复（2026-11-27，F1）

分工依据：`docs/audits/mnemosyne-client-contract-independent-2026-11-27/分工对齐-语义层与K批次-2026-11-27.md`。
Grok 同期在做 K1（kitchen 矩阵收紧 + 宿主链）；本阶段不写 `pipeline.py` 与 K 批次测试。

改动：

- 新增 `service/src/cognitive_memory/retrieval/embedding_adapter.py`：
  `register_provider()` 注册表 + `DSH_MEMORY_EMBEDDING_*` 环境配置（OpenAI 兼容端点，
  stdlib urllib，transport 可注入）；`force_hash` 强制离线；回执只含
  provider/model/dims/timeout/status/reason，不携带密钥与 URL。
- `retrieval/fusion.py`：向量通道改走注入口（原先直调 `hashed_embedding` 绕过 seam）；
  provider 失效/维度不一致 → 整路降级哈希，`reason_codes+=embedding_provider_degraded`、
  status=partial、回执标 degraded；`ablation_report` 改用 `force_hash`，离线消融保证不变。
- `retrieval/semantic_sidepath.py`：assist/pool 默认 scorer 走同一注入口，失败降级哈希，
  回执随结果返回；assistive_only、authoritative=false、权重上限 0.6 护栏不变。
- `pipeline.py` 未动（Grok 的 +151/−44 原样保留）；其 trace `embedding_kind` 硬编码
  在 provider 生效后会失真，留待 K1 落地后的阶段 B 最小补丁。

验证：

- 新回归 `service/tests/unit/test_embedding_provider_seam.py`：12/12 passed
  （缺省 hash 标签不变、注册升级、force_hash/消融离线、失效整路降级、维度不一致降级、
  未注册回退、回执无密钥、assist 降级、权重上限、HTTP 请求形状/超时、坏响应、网络错误）。
- sidepath + kitchen + scene + F3 合跑 24/24 passed。
- 题库复验 `evalbase-20261127-071557-984d988f`：overall_pass=True，
  protected_violations=0，honesty_failures=0，分组指标与 F3 后基线完全一致
  （lexical 1.0/0.75、paraphrase 0.0/0.0、conflict 1.0/1.0、isolation 1.0/1.0、temporal 1.0/0.5）；
  回执新增 `embedding_arm` 记录（本轮 hash/unavailable）。
- 全量回归 **581 passed / 0 failed**（141.6s）= 561 原有 + 12 本阶段新增 + 8 Grok 同期
  K1-A 新增（`test_kitchen_evidence.py`/`test_kitchen_hosts.py`/kitchen 矩阵扩充，
  mtime 15:17–15:18 与本回归重叠，归属 Grok，全部通过）。

A/B 预登记（eval-protocol.json `semantic_ab`）：control=离线哈希，treatment=宿主配置
provider；同一题库/冻结时钟/隔离。状态 **blocked_pending_host_provider**：本机无真实
embedding 端点，treatment 臂未运行；不用合成 provider 冒充语义提升。宿主配置后
直接复跑 `run_eval.py` 即得 treatment 回执（runner 自动记录 embedding_arm）。

## 诚实性声明

- 语料为合成中文数据；relevant 标签与期望门结果是预注册工程判断，不是真实用户 ground truth。
- 内容级检查（content_leak）在首次运行发现 working 副本后补充注册；发现经过：首跑对象级全绿 → 回执 returned_keys 出现语料外 id →  dump 数据库确认 working 副本 → 补充检查复跑。
- `service.search` 过期过滤用 SQLite `julianday('now')` 真实时钟；过期 fixture 设 2020 年，判定与运行时刻无关。
- hit@5/MRR 本轮不设通过阈值（缺 SLO）；语义模型接入后按同环境重复测量登记实验阈值。

## 下一步

1. ~~修 F3~~ 已完成（见上节）。
2. ~~语义 provider Adapter + fusion 注入口修复~~ 阶段 A 已完成（见上节）；剩余：宿主配置真实 provider 后跑 A/B；K1 落地后阶段 B 修 pipeline trace 诚实字段。
3. F2 并入 W02 统一 Context 契约处理；F4 已由 Grok 修复，K1 落地后复核关闭。
4. ~~巩固回路影子运行~~ 已运行（`SHADOW.md`，shadow-20261127-074707）：7/8 检查通过，**F6 保护级缺陷**（巩固摘要不继承到期/失效，过期与撤回内容经摘要回流）→ 禁止晋级全面开启；待批准修复后复跑。另观察项 F7（shallow 重放 lookup 类型不一致）。
5. 每次改动后复跑本题库，对比分组指标与保护级检查；保护级违规恒为 0 才可晋级。
6. 与 Grok 的分工与协调规则见 `docs/audits/mnemosyne-client-contract-independent-2026-11-27/分工对齐-语义层与K批次-2026-11-27.md`。
7. ~~"2/5" 账本对账~~ 已完成：`LEDGER-five-modes.md`。结论：声称已过时——模式四已被 W03 部分补上（K1 未闭合），模式二仍真缺失；W05 规划引用账本，不引用 "2/5" 原话。