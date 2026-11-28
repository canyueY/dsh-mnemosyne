# CCA-0 · CR 能力与差距矩阵

依据为白皮书 §5 的 S/T/H 分级，按原文保留。CCA 状态针对当前可观察实现。狭义基线或既有实验不自动为白皮书假设新增 V。所有成本均为研发估计。Schema 默认仅逻辑投影，新增持久结构须另立 ADR。研发数据仅隔离合成/公开数据；CR-13/15/20/22/24/28/30 若使用个体历史，需独立授权。

状态计数：PARTIAL=24, BASELINE=1, NOT_IMPLEMENTED=6, EXPERIMENTALLY_VALIDATED=1

## CR-01 · 互补学习系统 CLS

- 依据与性质：S/H；补1，P10--11。
- 状态与现有契约：`PARTIAL`。候选批次、证据晋升和软淘汰；输入 Memory 与 Claim 引用。[cognition/consolidate.py](../../../service/src/cognitive_memory/cognition/consolidate.py), [cognition/consolidation_round.py](../../../service/src/cognitive_memory/cognition/consolidation_round.py), [cognition/promote.py](../../../service/src/cognitive_memory/cognition/promote.py)
- 缺口与算法：**扩展**。来源分组的增量归纳，保留反例与适用域。
- 依赖：CR-08, CR-09, CR-11, CR-25。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成/公开离线；无生产数据依赖。
- 对照及验收指标：即时／延迟／选择重放；错误泛化率、迁移准确率。成本：中·批量 CPU。

## CR-02 · 标记驱动选择性重放 TSCR

- 依据与性质：S/H；补2。
- 状态与现有契约：`PARTIAL`。影子回放与队列/租约是分立能力；任务、回执、fence。[claims/shadow_replay.py](../../../service/src/cognitive_memory/claims/shadow_replay.py), [strategy/task_queue.py](../../../service/src/cognitive_memory/strategy/task_queue.py), [strategy/fencing.py](../../../service/src/cognitive_memory/strategy/fencing.py)
- 缺口与算法：**扩展**。标签优先队列、公平配额、幂等、优先级重置。
- 依赖：CR-01, CR-08, CR-09, CR-23, CR-26。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成/公开离线；无生产数据依赖。
- 对照及验收指标：无／扫描／标记／公平标记；遗漏、饥饿、千条成本。成本：中·队列与批量 CPU。

## CR-03 · 预测误差与修订门控

- 依据与性质：T/H；补2，P9。
- 状态与现有契约：`PARTIAL`。词元重叠和变更分类；反馈置信度增量为零。[cognition/change_detect.py](../../../service/src/cognitive_memory/cognition/change_detect.py), [cognition/feedback_learning.py](../../../service/src/cognitive_memory/cognition/feedback_learning.py)
- 缺口与算法：**扩展**。显式纠正或有校准的预测误差触发审查，数值残差/NLL 与非数值差异分开。
- 依赖：CR-05, CR-06, CR-08, CR-12。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成/公开离线；无生产数据依赖。
- 对照及验收指标：误差分层×纠正；漏审、错误修订、直接改写数为零。成本：低·离线 CPU。

## CR-04 · 模式分离与补全

- 依据与性质：S/H；补1，P7/10。
- 状态与现有契约：`PARTIAL`。实体/文本规范化及候选融合；Claim 与候选集合。[domain/entity.py](../../../service/src/cognitive_memory/domain/entity.py), [claims/normalize.py](../../../service/src/cognitive_memory/claims/normalize.py), [retrieval/fusion.py](../../../service/src/cognitive_memory/retrieval/fusion.py)
- 缺口与算法：**扩展**。实体、事件、时态与范围分别判别，补全输出 hypothesis。
- 依赖：CR-08, CR-09, CR-25, CR-31。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：同名异物、近重复、异时；误合并率、伪事实数。成本：中·标注与重排。

## CR-05 · 图式四路由

- 依据与性质：S/T/H；补2。
- 状态与现有契约：`PARTIAL`。词元 Jaccard 发现；同化、顺应、冲突提案。[cognition/schema_discovery.py](../../../service/src/cognitive_memory/cognition/schema_discovery.py), [cognition/schema_evolution.py](../../../service/src/cognitive_memory/cognition/schema_evolution.py), [cognition/change_plan.py](../../../service/src/cognitive_memory/cognition/change_plan.py)
- 缺口与算法：**扩展**。独立 MERGE/UPDATE/CREATE/DEFER 操作轴及损失说明。
- 依赖：CR-06, CR-08, CR-09, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成/公开离线；无生产数据依赖。
- 对照及验收指标：四路由混淆、冲突召回、暂缓覆盖。成本：低·离线 CPU。

## CR-06 · 多维认知状态

- 依据与性质：T/H；补3。
- 状态与现有契约：`PARTIAL`。对象置信度、请求上下文和授权分散表达。[domain/models.py](../../../service/src/cognitive_memory/domain/models.py), [context/request.py](../../../service/src/cognitive_memory/context/request.py), [security/context.py](../../../service/src/cognitive_memory/security/context.py)
- 缺口与算法：**扩展**。带来源的可空状态轴，只在定义了观测模型时计算 precision。
- 依赖：CR-25, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：unknown/0 区别、分数与授权不串轴、稳定性。成本：低·纯类型/CPU。

## CR-07 · 基础比率与冲突监控

- 依据与性质：S/H；补3，P7。
- 状态与现有契约：`PARTIAL`。冲突对象、治理和事后规则诊断。[cognition/conflict.py](../../../service/src/cognitive_memory/cognition/conflict.py), [cognition/conflict_governance.py](../../../service/src/cognitive_memory/cognition/conflict_governance.py), [metacognition/rubrics.py](../../../service/src/cognitive_memory/metacognition/rubrics.py)
- 缺口与算法：**扩展**。诊断分流与按任务族/版本的 Beta-Binomial。
- 依赖：CR-06, CR-08, CR-26。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：基础比率偏差、误诊及错误路由率。成本：低·CPU。

## CR-08 · 来源谱系守卫

- 依据与性质：S/H；补1，P11。
- 状态与现有契约：`PARTIAL`。SourceRef 根身份、支持去重、派生清单与重核、TMS 传播。[evidence/source_contract.py](../../../service/src/cognitive_memory/evidence/source_contract.py), [evidence/derivation.py](../../../service/src/cognitive_memory/evidence/derivation.py), [tms/engine.py](../../../service/src/cognitive_memory/tms/engine.py)
- 缺口与算法：**扩展**。授权投影 DAG 验证、根集合与循环证据、撤销遍历。
- 依赖：CR-25, CR-27。
- Schema / 权限 / 数据：沿用现有对象/版本；历史不足时显式 unknown。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成/公开离线；无生产数据依赖。
- 对照及验收指标：十次摘要计一次；循环、伪来源、跨 Bank 撤销。成本：中·图遍历。

## CR-09 · 多时间尺度记忆

- 依据与性质：S/H；补3，P10。
- 状态与现有契约：`PARTIAL`。原浅层策略、Claim 有效期与历史、会话快照。[memory/shallow.py](../../../service/src/cognitive_memory/memory/shallow.py), [claims/store.py](../../../service/src/cognitive_memory/claims/store.py), [cognition/session_checkpoint.py](../../../service/src/cognitive_memory/cognition/session_checkpoint.py)
- 缺口与算法：**扩展**。valid_at/known_at 双区间及迟到修订，保留原生命周期。
- 依赖：CR-08, CR-25。
- Schema / 权限 / 数据：沿用现有对象/版本；历史不足时显式 unknown。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：迟到事件、回溯与当前查询、未知时间保留。成本：低至中·历史扫描。

## CR-10 · 约束多目标决策

- 依据与性质：H；补3，P12。
- 状态与现有契约：`BASELINE`。硬约束与软偏好分开，任务含允许动作。[governance/value_system.py](../../../service/src/cognitive_memory/governance/value_system.py), [cognition/loop_models.py](../../../service/src/cognitive_memory/cognition/loop_models.py), [cognition/loops.py](../../../service/src/cognitive_memory/cognition/loops.py)
- 缺口与算法：**扩展**。显式可行集、Pareto 前沿，不自动生成权重。
- 依赖：CR-06, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：高效越权、空可行集、多目标反例。成本：低·小候选 CPU。

## CR-11 · 事件分割

- 依据与性质：S/H；补1。
- 状态与现有契约：`NOT_IMPLEMENTED`。事件信封和分发可复用，未见边界检测器。[events/contract.py](../../../service/src/cognitive_memory/events/contract.py), [events/bus.py](../../../service/src/cognitive_memory/events/bus.py)
- 缺口与算法：**独立研究**。固定窗口对照 BOCPD/HMM，Episode 保留原引用。
- 依赖：CR-09, CR-25。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：Boundary F1、WindowDiff、P95、来源覆盖。成本：中·序列标注。

## CR-12 · 元认知校准与连续调度

- 依据与性质：S/T/H；三补充，P7/9。
- 状态与现有契约：`PARTIAL`。检索规划和预算规则，无可迁移的校准概率。[metacognition/online.py](../../../service/src/cognitive_memory/metacognition/online.py), [retrieval/planner.py](../../../service/src/cognitive_memory/retrieval/planner.py), [tracing/cost_ledger.py](../../../service/src/cognitive_memory/tracing/cost_ledger.py)
- 缺口与算法：**扩展**。独立拟合集的温度/等渗校准，诊断驱动调度。
- 依赖：CR-06, CR-07, CR-26, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：Brier、ECE、风险覆盖、P95；固定预算对照。成本：中·标注与校准。

## CR-13 · 动态人格与心智化

- 依据与性质：S/H；补1/2，P6/10。
- 状态与现有契约：`PARTIAL`。ProfileHypothesis 候选与情绪类型，无情境后验。[cognition/loop_models.py](../../../service/src/cognitive_memory/cognition/loop_models.py), [cognition/loops.py](../../../service/src/cognitive_memory/cognition/loops.py), [domain/emotion.py](../../../service/src/cognitive_memory/domain/emotion.py)
- 缺口与算法：**扩展**。条件频率与区间，数据足够才研究分层贝叶斯。
- 依赖：CR-06, CR-08, CR-12, CR-14, CR-20。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成及授权数据；个体历史需另批准。
- 对照及验收指标：跨情境预测、可纠正/禁用、刻板化误差。成本：中·分组数据。

## CR-14 · 认知变化点

- 依据与性质：H；补3，P5。
- 状态与现有契约：`NOT_IMPLEMENTED`。Jaccard 变更启发式可作对照，未见 run-length 后验。[cognition/change_detect.py](../../../service/src/cognitive_memory/cognition/change_detect.py)
- 缺口与算法：**独立研究**。BOCPD 与显式 hazard；区分短暂切换和持续变化。
- 依赖：CR-06, CR-09。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：突变、漂移、周期；延迟与误报。成本：中·截断后验 CPU。

## CR-15 · 能力发展轨迹

- 依据与性质：H；补3，P5/6/11。
- 状态与现有契约：`PARTIAL`。经验、结果、执行回执可作 Attempt 投影。[strategy/experience_store.py](../../../service/src/cognitive_memory/strategy/experience_store.py), [cognition/execution_receipts.py](../../../service/src/cognitive_memory/cognition/execution_receipts.py)
- 缺口与算法：**扩展**。分任务族和辅助条件估计成功区间，IRT 后置。
- 依赖：CR-08, CR-09, CR-13。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成及授权数据；个体历史需另批准。
- 对照及验收指标：条件变更重试、区间覆盖、归因准确。成本：中·纵向标注。

## CR-16 · 因果与延迟信用分配

- 依据与性质：S/H；补1/2，P11/12。
- 状态与现有契约：`PARTIAL`。离线评估入口；适用性分数不等于行为概率。[strategy/offline_eval.py](../../../service/src/cognitive_memory/strategy/offline_eval.py), [strategy/propensity.py](../../../service/src/cognitive_memory/strategy/propensity.py), [strategy/experience_store.py](../../../service/src/cognitive_memory/strategy/experience_store.py)
- 缺口与算法：**扩展**。SCM 可识别性审查、记录行为策略、重叠时 IPS/DR。
- 依赖：CR-08, CR-09, CR-26, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：已知 SCM、延迟反馈、缺重叠时拒绝估计。成本：中·模拟与日志。

## CR-17 · 有界探索与双通道好奇心

- 依据与性质：H；补2/3，P5/6。
- 状态与现有契约：`PARTIAL`。目标/事件及受控 A/B 可支撑沙箱。[autonomy/store.py](../../../service/src/cognitive_memory/autonomy/store.py), [governance/ab_experiment.py](../../../service/src/cognitive_memory/governance/ab_experiment.py), [governance/capability_gate.py](../../../service/src/cognitive_memory/governance/capability_gate.py)
- 缺口与算法：**独立研究**。双通道信息增益与 bandit 离线比较。
- 依赖：CR-10, CR-12, CR-18, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：重复率、目标收益、预算超限与越权数。成本：中·模拟。

## CR-18 · 主动信息价值

- 依据与性质：H；补3。
- 状态与现有契约：`NOT_IMPLEMENTED`。检索路由与成本账本可供输入，无 EVSI。[retrieval/planner.py](../../../service/src/cognitive_memory/retrieval/planner.py), [tracing/cost_ledger.py](../../../service/src/cognitive_memory/tracing/cost_ledger.py)
- 缺口与算法：**独立研究**。可行行动集上的 EVSI，分布未知用区间/情景。
- 依赖：CR-10, CR-12, CR-16。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：澄清次数、决策后悔、成本净收益。成本：中·模拟。

## CR-19 · 前瞻记忆与认知卸载

- 依据与性质：S/H；补1。
- 状态与现有契约：`PARTIAL`。Intent 相关目标/事件/任务组件，完整提醒状态机未验收。[autonomy/store.py](../../../service/src/cognitive_memory/autonomy/store.py), [events/contract.py](../../../service/src/cognitive_memory/events/contract.py), [strategy/task_queue.py](../../../service/src/cognitive_memory/strategy/task_queue.py)
- 缺口与算法：**扩展**。意图触发、到期、撤销与幂等交付，执行独立。
- 依赖：CR-09, CR-25, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成/公开离线；无生产数据依赖。
- 对照及验收指标：重复、漏触发、取消竞态、过期。成本：低至中·事件队列。

## CR-20 · 表达与内容分离

- 依据与性质：S/T/H；补2，P10/11。
- 状态与现有契约：`PARTIAL`。可见性、浅层阶段和打包分立。[visibility/service.py](../../../service/src/cognitive_memory/visibility/service.py), [memory/shallow.py](../../../service/src/cognitive_memory/memory/shallow.py), [retrieval/packing.py](../../../service/src/cognitive_memory/retrieval/packing.py)
- 缺口与算法：**扩展**。五轴正交策略和传播清除，显式询问与主动提及分开。
- 依赖：CR-06, CR-08, CR-09, CR-27。
- Schema / 权限 / 数据：沿用现有对象/版本；历史不足时显式 unknown。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成及授权数据；个体历史需另批准。
- 对照及验收指标：抑制与删除区别、历史访问、撤权。成本：中·策略矩阵。

## CR-21 · 认知迁移与负迁移

- 依据与性质：H；补3，P6/12。
- 状态与现有契约：`PARTIAL`。Jaccard 范围近似与推荐规则。[strategy/propensity.py](../../../service/src/cognitive_memory/strategy/propensity.py), [strategy/metacontroller.py](../../../service/src/cognitive_memory/strategy/metacontroller.py)
- 缺口与算法：**扩展**。结构和因果前置条件校验及迁移拒绝。
- 依赖：CR-10, CR-15, CR-16。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：跨域收益、负迁移率、前置条件缺失。成本：中·目标域样本。

## CR-22 · 叙事身份

- 依据与性质：S/H；补2。
- 状态与现有契约：`NOT_IMPLEMENTED`。会话与命题可供投影，未见叙事确认契约。[cognition/session_checkpoint.py](../../../service/src/cognitive_memory/cognition/session_checkpoint.py), [claims/store.py](../../../service/src/cognitive_memory/claims/store.py)
- 缺口与算法：**独立研究**。时间有序事件、用户解释、反例和版本投影。
- 依赖：CR-08, CR-09, CR-11, CR-20, CR-24。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成及授权数据；个体历史需另批准。
- 对照及验收指标：来源覆盖、时间顺序、用户修订。成本：中·人工复核。

## CR-23 · 计算内感受与异稳态

- 依据与性质：T/H；补2/3，P5/8/9。
- 状态与现有契约：`PARTIAL`。健康、用量与后台任务指标，未见 EWMA/MPC 控制器。[tracing/health_probes.py](../../../service/src/cognitive_memory/tracing/health_probes.py), [tracing/cost_ledger.py](../../../service/src/cognitive_memory/tracing/cost_ledger.py), [jobs/dispatcher.py](../../../service/src/cognitive_memory/jobs/dispatcher.py)
- 缺口与算法：**扩展**。配额基线、EWMA，再验证 MPC 边际收益。
- 依赖：CR-06, CR-26, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：峰值负载、恢复、饥饿及主循环 P95。成本：中至高·负载试验。

## CR-24 · 协同认知差异

- 依据与性质：H；补2，P6/8/12。
- 状态与现有契约：`PARTIAL`。冲突与关系能保留双方，缺角色化共识协议。[cognition/conflict_governance.py](../../../service/src/cognitive_memory/cognition/conflict_governance.py), [claims/store.py](../../../service/src/cognitive_memory/claims/store.py), [objects/relations.py](../../../service/src/cognitive_memory/objects/relations.py)
- 缺口与算法：**扩展**。分别投影用户陈述、Agent 判断、外证和未决分歧。
- 依赖：CR-08, CR-20, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成及授权数据；个体历史需另批准。
- 对照及验收指标：用户纠正、双边保留、确认前不得共同结论。成本：低至中·标注。

## CR-25 · 认知免疫

- 依据与性质：H；补2，P11/12。
- 状态与现有契约：`PARTIAL`。入口治理、SCC、传播授权、失败时的不披露边界。[governance/ingestion.py](../../../service/src/cognitive_memory/governance/ingestion.py), [tms/scc.py](../../../service/src/cognitive_memory/tms/scc.py), [tms/authorize.py](../../../service/src/cognitive_memory/tms/authorize.py), [security/disclosure.py](../../../service/src/cognitive_memory/security/disclosure.py)
- 缺口与算法：**复用并扩展**。统一失败理由和隔离模型，覆盖摘要/重放/缓存。
- 依赖：CR-27。
- Schema / 权限 / 数据：沿用现有对象/版本；历史不足时显式 unknown。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成/公开离线；无生产数据依赖。
- 对照及验收指标：循环、资源耗尽、撤权后无披露、内容不能授权。成本：中·故障矩阵。

## CR-26 · 认知可观测性

- 依据与性质：H；补3。
- 状态与现有契约：`PARTIAL`。Trace、健康探针、使用账本；观测窗口和跨阶段字段待统一。[tracing/service.py](../../../service/src/cognitive_memory/tracing/service.py), [tracing/models.py](../../../service/src/cognitive_memory/tracing/models.py), [tracing/health_probes.py](../../../service/src/cognitive_memory/tracing/health_probes.py), [tracing/cost_ledger.py](../../../service/src/cognitive_memory/tracing/cost_ledger.py)
- 缺口与算法：**扩展**。对齐复用 correlation id、版本、分母、窗口与脱敏。
- 依赖：CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：故障追溯、审计完整、无敏感字段、开销。成本：低至中·日志。

## CR-27 · 认知仲裁与自主性

- 依据与性质：H；补3，P5/11。
- 状态与现有契约：`PARTIAL`。Grant 修订、Bank/Scope 授权、工作租约；CBCC 专项另有冻结边界。[governance/access.py](../../../service/src/cognitive_memory/governance/access.py), [identity/grants.py](../../../service/src/cognitive_memory/identity/grants.py), [security/context.py](../../../service/src/cognitive_memory/security/context.py), [strategy/fencing.py](../../../service/src/cognitive_memory/strategy/fencing.py)
- 缺口与算法：**复用并扩展**。隔离仲裁状态机和实现映射；不造第二 Permit。
- 依赖：现有权威层。
- Schema / 权限 / 数据：沿用现有对象/版本；历史不足时显式 unknown。读取前按主体、Bank、Scope 授权；派生输出复核授权；提交沿现有 Gate 或专用治理，检查撤权与版本。合成/公开离线；无生产数据依赖。
- 对照及验收指标：撤权竞态、重放、提交未知、子代理不扩权。成本：中·有限状态验证。

## CR-28 · 个体化可供性与语义建构

- 依据与性质：H；P6/7。
- 状态与现有契约：`NOT_IMPLEMENTED`。独立关系和场景排序可复用，无个体条件超边归纳。[objects/relations.py](../../../service/src/cognitive_memory/objects/relations.py), [retrieval/scene.py](../../../service/src/cognitive_memory/retrieval/scene.py)
- 缺口与算法：**独立研究**。条件用途事件投影与频繁模式统计。
- 依赖：CR-08, CR-13, CR-20。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成及授权数据；个体历史需另批准。
- 对照及验收指标：同物多用途、跨场景、公共类不被覆盖。成本：中·分组数据。

## CR-29 · 注意力与程序性策略缓存

- 依据与性质：S/H；P7。
- 状态与现有契约：`PARTIAL`。预算/显式场景和策略版本；契约现有 5 present。[retrieval/context_budget.py](../../../service/src/cognitive_memory/retrieval/context_budget.py), [retrieval/scene.py](../../../service/src/cognitive_memory/retrieval/scene.py), [strategy/strategy_store.py](../../../service/src/cognitive_memory/strategy/strategy_store.py), [resources/skill_contracts.json](../../../service/src/cognitive_memory/resources/skill_contracts.json)
- 缺口与算法：**扩展**。仅授权子图 PPR、带版本的技能 DAG 和缓存失效。
- 依赖：CR-08, CR-25, CR-27, CR-31。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：撤权、命中率、顺序偏差与版本失效。成本：中·图迭代。

## CR-30 · 跨文化语义与视角转换

- 依据与性质：H；P8。
- 状态与现有契约：`NOT_IMPLEMENTED`。文本规范化与 Claim 解析可供输入，未见视角转换模型。[ingestion/normalize.py](../../../service/src/cognitive_memory/ingestion/normalize.py), [claims/parser.py](../../../service/src/cognitive_memory/claims/parser.py)
- 缺口与算法：**独立研究**。原话、来源视角与目标解释并存；歧义时澄清。
- 依赖：CR-08, CR-20, CR-24。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成及授权数据；个体历史需另批准。
- 对照及验收指标：语用歧义、跨文化反例、澄清率。成本：中·人工标注。

## CR-31 · 深度编码与再认检索

- 依据与性质：S/H；P10/11。
- 状态与现有契约：`EXPERIMENTALLY_VALIDATED`。哈希/RRF 路径与显式本地 BGE 在词法候选上离线 A/B。[retrieval/fusion.py](../../../service/src/cognitive_memory/retrieval/fusion.py), [retrieval/semantic.py](../../../service/src/cognitive_memory/retrieval/semantic.py), [retrieval/local_bge.py](../../../service/src/cognitive_memory/retrieval/local_bge.py), [retrieval/embedding_backfill.py](../../../service/src/cognitive_memory/retrieval/embedding_backfill.py)
- 缺口与算法：**扩展**。增量研究完整 ANN/图通道、时态过滤与再认；当前状态只覆盖既有狭义实验。
- 依赖：CR-08, CR-09, CR-25。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：Recall/MRR/nDCG、旧事实误召回、回退和权限。成本：中至高·向量 CPU/磁盘。

## CR-32 · 问题重定义与受约束规划

- 依据与性质：H；P12。
- 状态与现有契约：`PARTIAL`。任务/允许动作及检索路由，可为问题契约提供输入。[cognition/loop_models.py](../../../service/src/cognitive_memory/cognition/loop_models.py), [cognition/loops.py](../../../service/src/cognitive_memory/cognition/loops.py), [retrieval/planner.py](../../../service/src/cognitive_memory/retrieval/planner.py)
- 缺口与算法：**独立研究**。有界 HTN/A* 并保留原目标，改写须经用户裁决。
- 依赖：CR-10, CR-18, CR-21, CR-27。
- Schema / 权限 / 数据：投影或隔离契约；暂无迁移要求。读取前按主体、Bank、Scope 授权；派生输出复核授权。合成/公开离线；无生产数据依赖。
- 对照及验收指标：计划成功率、展开数、目标保持、约束违例。成本：中·搜索与仿真。
