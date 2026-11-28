# CCA-1 有界治理参考模型

范围为单一主体、目标 Bank、单张 Permit、两个 grant revision、一个缓存版本与一次提交结果。测试枚举深度 0–5 的可达前态，每个前态应用八种动作。支持充足与模拟标记组成四种固定世界。状态在每层去重，共检查 1728 个状态／动作组合，最深后态深度为 6。

- Issue 只在授权有效时绑定当前修订。
- Revoke 增加修订并使旧 Permit 和缓存失配。撤权后的读操作不返回数据。
- Commit 和 LostAck 在写入时核对当前权限、Permit、修订和支持，模拟候选不得变成有效支持。FailedCommit 消费本模型的单张 Permit，业务状态不提交。
- Reconcile 查询已存在结果并清除未知标记。它不重发写操作。
- 独立来源由实现级 DAG 测试验证。同一根通过十层派生和多个路径只计一次，隐藏中间节点使整体结果不可用。

实现对照分两部分。test_cca_contract_integration.py 通过真实 ClaimStore、SourceRef 与临时 Bank 的 grant 撤销检验原型适配。现有 test_tms_propagate_authz.py 验证跨 Bank 投影及没获授权的传播，test_activation_reclassification_guard.py 验证携带修改时不能沿用旧支持，现有 worker fencing 测试覆盖租约代次。

参考模型没有运行 TLC，也没有覆盖多主体、Permit 过期、真实数据库事务、授予后重新授权、网络重试、进程崩溃或任意深度交错。领取后事务失败的真实恢复应以现有 Permit 账本回执为准。本模型只是可执行的 CCA-1 设计验证。后续实现级并发/故障注入和形式化工具选型需独立记录。

复现：从 service 目录执行 `.venv/Scripts/python.exe -m pytest tests/unit/test_cca_governance_model.py -q`。
