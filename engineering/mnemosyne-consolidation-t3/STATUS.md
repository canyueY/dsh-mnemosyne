# T3 · 巩固回路现状与待决事项

检查日期 2026-11-27。F6 已通过隔离验收，D5 的晋升批次通过预演、执行与回滚演练。只使用临时 Bank，未更改生产配置。

## 当前入口与运行边界

- [服务入口](../../service/src/cognitive_memory/main.py) 默认启动通用 dispatcher，`--no-dispatcher` 或只读启动可抑制它。[Dispatcher](../../service/src/cognitive_memory/jobs/dispatcher.py) 默认每次轮询间隔为 200 ms，最多选择 16 条待处理任务，按任务类型调用不同处理器。现有错误重试使用指数退避，默认第 5 次失败后进入 `dead`。租约、水位和 fencing 已接入。
- [观察巩固](../../service/src/cognitive_memory/cognition/consolidate.py) 把有出处的观察整理成 episodic/Candidate 规则摘要。重复观察任务幂等，保留原观察。以默认 `BACKGROUND_CONSOLIDATION_ENABLED=false` 直接驱动 worker，仍创建了 1 条 Candidate。该标志出现在会话摘要的回执中，没有被 dispatcher 用来判断是否消费观察巩固任务。这个探针没有读取正式运行实例。
- [晋升入口](../../service/src/cognitive_memory/cognition/promote.py) 独立检查当前有效的已核验 Claim 和证据。普通 `epistemic=summary` 明确被拒绝。会话摘要的暂停和取消属于另一条路径。
- [现有 ChangePlan](../../service/src/cognitive_memory/cognition/change_plan.py) 有显式确认和部分状态变更的沙箱检查。它没有巩固批次的晋升计划类型、可按轮恢复的完整快照或失败后整轮隔离。当前 worker 也没有单轮 dry-run、连续失败熔断和按轮审计的接口。

## 复验记录

修复前的影子复验共 8 项，7 项通过。C5 失败，复现 F6 的 2 条保护违规：语义记录到期与撤回后，`current` 检索仍通过同源 episodic 摘要返回内容，且 `items` 和 `fragments` 均可见。同源 working 副本已受到现有抑制。F7 仍属于外部感知重放返回值的兼容观察。

[修复前影子回执](receipt-shadow-20261127-134446-8d19d9ca.json)

## D4 · F6 修复与验收

[服务层](../../service/src/cognitive_memory/core/service.py)把已有到期、撤回约束扩展到同一 Bank 中、通过观察证据关联的 `rule_v1` 摘要。先限制后巩固在摘要写事务内继承限制，先巩固后限制同步更新摘要及其版本快照和检索索引。旧摘要在读取时核验来源；检索加深及关系上下文也受限。只读检查不会回写旧摘要，已到期记录在历史模式仍可审阅。普通情节记忆和跨 Bank 的规则摘要不纳入新级联。

- 影子协议 **8/8**，C5 从 2 项保护违规降到 0。[修复后影子回执](receipt-shadow-20261127-135033-ba71363d.json)
- F6 新增测试 8 项先在旧代码复现失败，修复后与既有 working、会话巩固及来源契约合跑 **21 项通过**。桌宠桥接与客户端 **25 项通过**。
- T1 的 **158 条**查询逐题排序、分数与汇总一致。独立晋升契约 **13/13** 通过，未修改晋升、淘汰、反馈或后台开关。[检索与晋升回执](receipt-evalbase-20261127-135058-62c1c976.json)
- Node 服务全量回归 **604 项通过**（210.72 秒）。

## D5 · 晋升批次编排与演练

[操作入口](../../service/src/cognitive_memory/cognition/consolidation_round.py) 提供手动预演、定时预演、确认执行、回滚和历史查询。预演使用 SQLite 只读连接，报告写在 Bank 外。定时入口只产生预演候选。显式指定 Bank、单轮上限、时间预算、连续失败上限和重试上限。

执行需要确认预演的轮次 ID，并核对内容摘要、目标库、Bank、记忆版本、Claim 版本和支持证据。已有的晋升证据门在事务内重新执行。写入及对应进度以既有 ChangePlan 持久化。单条失败可独立续跑，连续失败会停止当前轮。每轮与同一 Bank 文件上的其他批次互斥。时间预算到达后不启动新条目，正在提交的事务完整结束。

轮前快照由既有记忆版本提供；按轮回滚使用提交后版本作为前置条件，出现变更冲突时整轮不写。恢复业务字段并保留单调增长的版本号、更新时间及审计事件。回滚不会回退 Bank 在该轮之外的更新。

[命令行演练回执](round-rehearsal.json) 核对了以下结果：

- 预演前后临时 SQLite 主文件的 SHA-256 完全一致。
- 个人 Bank 预演检查 2 条，晋升 1 条已核验候选，跳过 1 条无核验候选；项目 Bank 的候选未被选中。
- 确认执行后，目标候选进入 ACTIVE。回滚恢复其全部业务字段，同时追加了版本 3。其余样本的业务字段保持一致。
- 定时只预演、失败重试与熔断、版本冲突、证据撤回、并发锁及超时通过自动化测试。[批次测试](../../service/tests/unit/test_consolidation_round.py)
- 最终 Node 服务全量 **621 项通过**，桌宠桥接与客户端 **25 项通过**，独立晋升契约 **13/13 通过**。影子协议 **8/8 通过**，保护违规 **0 条**。[影子回执](receipt-shadow-20261127-140038-2d24e0d1.json) · [晋升回执](receipt-evalbase-20261127-140105-ce9c8f0a.json)

临时库操作示例，需先通过 Node 测试夹具建好目标 Bank：

```powershell
$env:PYTHONPATH = 'service/src'
py -3.10 -m cognitive_memory.cognition.consolidation_round --db $stagingDb --reports $receipts preview --bank personal --limit 16 --timeout 20 --fail-limit 3 --max-attempts 3
py -3.10 -m cognitive_memory.cognition.consolidation_round --db $stagingDb --reports $receipts apply --plan $previewPath --confirm $roundId
py -3.10 -m cognitive_memory.cognition.consolidation_round --db $stagingDb --reports $receipts rollback --round-id $roundId --confirm $roundId
py -3.10 -m cognitive_memory.cognition.consolidation_round --db $stagingDb --reports $receipts history --limit 5
```

换成 `watch` 并传 `--interval <秒>` 可定时生成预演，`--rounds <次数>` 可限制演练轮数。命令要求明确指定系统临时目录内的已有 Bank。它不会启动原有 dispatcher。

## 仍待确认的范围

该段原有“淘汰未接入”状态已由本次用户授权的基础补强更新：批次现复用既有浅层生命周期归档决策，将到归档阶段的非正式长期Candidate软转为superseded。计划保留来源与策略摘要；确认执行重查版本与策略；失败重试/熔断与晋升共享；按轮回滚恢复业务字段并保留单调版本，不触发硬删除或Evidence/Claim撤销。没有增加淘汰阈值，也未开启生产运行。

新增淘汰与原批次测试12通过；独立只读预演校验和不变、执行淘汰1条、回滚业务字段完全恢复。演练脚本/回执和本次完整交付见 [基础补强交付](../mnemosyne-foundation-closeout/交付与验收.md)。生产发布与常开仍未纳入本轮验收。
