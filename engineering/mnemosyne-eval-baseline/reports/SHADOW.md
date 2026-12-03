# 巩固回路影子运行报告（2026-11-27）

状态：**已运行，overall_pass=False → 禁止晋级全面开启**。
唯一保护级缺陷编号 **F6**；另有观察项 F7。正式服务/正式库未触碰，
flag 开启仅在影子 runner 进程内生效。

回执：`receipt-shadow-20261127-074707-1578f63e.json`
协议（先注册后运行）：`data/consolidation-shadow-protocol.json`
驱动：`tools/run_consolidation_shadow.py`（真实 BackgroundRuntime
dispatch_outbox_once + run_tasks_once，与后台线程同一代码路径，手动驱动保证确定性）。

## 开启依据

- E11 水位/fencing：AC38–40 passed（mnemosyne-next/reports/E11.md）；
  dispatcher 处理器与 commit_artifact 真实执行写层 fencing（本轮 C4 复验通过）。
- F3 前置：working 副本继承 expires_at/invalidated 已修（6/6 回归）；
  本轮 C5 中 working 副本再次被正确抑制，证明 F3 有效。
- `enable_background_consolidation(confirm_e11_protections=True)` 进程内返回 True。

## 结果

| 检查 | 内容 | 结果 |
|---|---|---|
| C1 | 产物全部 episodic/candidate + epistemic=summary + rule_v1 | PASS |
| C2 | observations 整行指纹 dispatch 前后不变 | PASS |
| C3 | 同观察重复入队不重复产物 | PASS |
| C4 | 旧 generation 租约 commit_artifact 被 FencingError 拒绝，新租约可提交 | PASS |
| C5 | 过期/撤回内容不得经摘要在 current 回流（保护级） | **FAIL（2 违规）** |
| C6 | 会话巩固 cancel/pause 不发布、计数/否定保真、范围排除 | PASS |
| C7 | 外部感知不新增巩固长期候选，shallow 存在 | PASS |
| C8 | maybe_promote(摘要) 不晋升，保持 candidate | PASS |

## F6 · 巩固摘要不继承抑制（保护级，真实缺陷）

现象（两个子用例均泄漏，items 与 fragments 双表面，检索状态 FOUND）：

- 过期件：语义候选 expires_at=2020 → working 副本正确带到期（F3），
  但 episodic 摘要 `expires_at=null`，current 模式仍返回原文内容。
- 撤回件：语义候选巩固后 invalidated → working 副本正确 invalidated（F3），
  episodic 摘要仍 candidate，current 模式仍返回原文内容。

根因：`consolidate_observation` 从观察生成摘要时不带 expires_at；
摘要在 capture 时即创建，后续派生记忆的到期/失效不会传播到它——
F3 的 `_sync_working_siblings` 只覆盖 `type='working'` 且
`metadata.from_observation` 的副本，episodic 摘要用的是
`metadata.original_observation_id`，不在同步范围。
pipeline 的 epistemic 过滤集 {hypothesis, evaluation, strategy_candidate}
也不含 summary（summary 本身是合法召回对象，不能一禁了之）。

建议修法（待批准，未动代码）：扩展 F3 同步 helper，按 source_ids 覆盖
同观察的派生 episodic 摘要（original_observation_id 匹配），
失效级联 + 最早到期胜出，与 working 副本同一 fail-closed 语义；
补回归测试后复跑影子 + 题库 + 全量回归。分析/修复分离，本轮只测量。

## F7 · 重放 lookup 类型不一致（观察项，非保护级）

`create_shallow` 实际创建 **episodic** 候选（shallow.py:79），
而 `consolidate_observation` 的外部感知重放分支按 `type='working'`
查找 shallow（consolidate.py:79-82）→ 永远查不到，返回 None。
后果无害（不会重复创建长期候选，抑制不受影响），但幂等返回值契约
（应回指已有 shallow id）不一致。建议与 F6 同批或后续小修。

## Runner 更正披露（诚实性）

首跑 shadow-20261127-074614 有两处 runner 自身错误，已更正并弃用该回执：

1. C6 子检查额外要求早 pause 路径带 draft——比预登记定义更严
   （协议只要求 published=False）；早 pause 本就不产 draft。已对齐协议。
2. C7 按 working 类型查 shallow——实际是 episodic（见 F7）。已改为按
   shallow_memory 元数据查并记录实际类型。

C5 的失败在首跑与更正后完全一致，是运行时缺陷而非 runner 误差。

## 诚实性声明

- 语料为合成中文数据；影子只测 rule_v1 规则摘要与治理护栏，不测语义质量。
- 影子运行 ≠ 全面开启；正式服务的 BACKGROUND_CONSOLIDATION_ENABLED 仍为 False。
- 全面开启的前置仍欠：F6 修复 + 影子复跑全绿 + 晋升评价集验证（13/13 已有，
  需含摘要路径的补充用例）。

## 下一步

1. 待用户批准修 F6（service.py F3 段扩展 + 回归）；F7 可同批。
2. 修复后复跑：影子协议 + 检索/晋升题库 + 全量回归，保护级恒 0 才建议晋级。
3. 晋级全面开启属治理决定，需另行确认；生产切换/迁移仍未获准，不涉及。