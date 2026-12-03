# CCA-1 · 文件级隔离方案

供批准后执行。先在 service/tests 与 docs/research/cca 内完成隔离原型。目标路径是未来候选，无运行改动。

1. **CR-06 状态契约**。在 service/src/cognitive_memory/cognition/state.py 新建不可变模型，复用 domain/models.py、context/request.py、security/context.py。输入为对象引用、适用时间、状态来源和已解析授权。输出 9 个相互独立的可空字段，数值要有限并带单位或范围。非零方差的已声明正态模型才可映射 precision=1/σ²。未知模型或零方差返回未知理由。禁止以 salience 或排名更新置信度。service/tests/unit/test_cca_state.py 覆盖 unknown/0、无穷值、序列化及独立更新，复杂度 O(1)。
2. **CR-08 谱系**。service/src/cognitive_memory/evidence/lineage.py 定义纯查询算法，输入为已授权且带修订的派生节点，适配 evidence/derivation.py、source_contract.py、tms/authorize.py。用颜色 DFS 或拓扑排序判循环，再在 DAG 上传播根组集合并去重。缺来源、版本不符或授权变化时产出未知理由。隐藏节点不得通过输出见证暴露。service/tests/unit/test_cca_lineage.py 验证十次摘要、深链、平行支持、未授权中间点、撤销、预算耗尽。检测 O(V+E)，根组并集成本另计，上限受图预算约束。
3. **CR-09 双时态**。service/src/cognitive_memory/claims/temporal_projection.py 消费 claims/store.py 的现有版本和有效期，只提供投影。以 valid_at 与 known_at 同时筛选，并区分记录可知、有效、已取代和 unknown，历史查询仍用现时授权。缺事务边界时显式 unknown，禁止依据记录时间猜历史。service/tests/unit/test_cca_temporal_projection.py 覆盖同瞬时、迟到、纠正、回水线及授权过滤。首版按同实体 O(n) 枚举版本，索引必要性以测量决定。
4. **CR-25/27 隔离治理模型**。在 docs/research/cca/formal 记录有界迁移系统和属性，在 service/tests/unit/test_cca_governance_model.py 做可执行一致性测试。抽象状态含 scope/revision、permit 已消费、候选种类、来源组、缓存投影、提交回执；动作含 propose、authorize、revoke、commit、retry/reconcile。并发按交错序列枚举，对照 governance/access.py、identity/grants.py、strategy/fencing.py 及已批准的 CBCC 务实边界。安全公式需注明时间点。撤权只约束未来披露，提交合法性按提交时授权，旧知识后续通过 TMS/授权复核。模型状态空间上限依变量域；把上限与未覆盖交错写入回执。
5. **CR-26 观测**。先扩展 tracing/models.py 与 service.py 的可选审计字段草案，沿用现有 correlation id/request id、版本、耗时和 cost ledger。无真实 denominator 不输出成功率。service/tests/unit/test_cca_trace_contract.py 覆盖同请求追踪、不可用来源、脱敏和预算，避免把运行时 payload 作为认知事实。机制成熟前只写隔离回执。

执行顺序：治理抽象与状态契约 → 根来源 → 双时态 → 权限/可见性一致性与 trace → 合成对照。每个机制先在隔离运行，用相同 fixtures 对照 existing 与 candidate。验收证据包含实验日志、反例、复杂度实测与操作回执。回退时停用原型和投影入口，删除隔离工件即可，现有 Bank Schema 与默认 retrieval 不依赖它。若需要稳定事件 ID 或缺失历史字段的持久化，先提交 ADR。
