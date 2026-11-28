# CCA-5 个体认知隔离验收

2026-11-28。阶段状态 **CONDITIONALLY_READY**。七项机制均已完成合成数据下的隔离实现与定向验证。输出保持为只读投影、候选解释或治理预案。

## 独立复核

CR-13 情境偏好与 CR-15 能力轨迹的复核与修复见 [独立复核](CCA5_INDEPENDENT_REVIEW.md)。15 项定向用例通过。两条投影链都在聚合前接受可信治理提供的根来源撤回，同源副本不会因记录 ID 不同再次进入投影。补测还覆盖了纠正分叉、迟到记录、绝对时间、完全一致的条件与交付前撤权。

## 五项补完

- **CR-28 个体化可供性。** 以主体、Bank、情境及对象—动作—结果为边界，把同一物品在不同条件下的用途分开。支持和反例按独立根计算。同根重复只有一票，同时支持和反驳的根从支持集合剔除。输出带来源引用和假设标记。公共分类仍由原有对象模型管理。[实现](../../../service/src/cognitive_memory/cognition/affordance_projection.py)
- **CR-22 叙事身份。** 分开使用事件时间与记录时间。历史视图只包含当时可知的事件，时间未知的事件保持未知。候选解释、本人确认解释与被替代的解释分别呈现。修订保留反例和前版本，分叉作为未决冲突呈现。[实现](../../../service/src/cognitive_memory/cognition/narrative_projection.py)
- **CR-20 表达与内容分离。** 存在状态、置信度、可提取性、表达策略与授权各有独立的输入。主动提及与明确询问分别判定。删除预案以 Bank、记录和修订为键，检查授权及完整的逆向依赖闭包，输出受影响版本清单。闭包未知、版本冲突、撤权或超预算时拒绝交付。执行仍由已有 Forget、派生谱系及 TMS 治理负责。[实现](../../../service/src/cognitive_memory/cognition/expression_policy.py)
- **CR-24 协同认知差异。** 保留用户陈述、Agent 判断与外部证据。共同理解要求绑定的两方确认同一含义与同一确认引用。修订仅在同一主体、角色的严格递增版本上生效，旧观点保留供追溯。当前反对或修订分叉留下未决分歧。[实现](../../../service/src/cognitive_memory/cognition/perspective_projection.py)
- **CR-30 跨文化语义与视角转换。** 原话、来源视角、目标视角和解释规则来源同时保留。显式情境仅在足以排除竞争含义时得到单一解释候选。上下文不足时请求澄清，无匹配规则时保持未知。规则及情境由上游显式提供。[实现](../../../service/src/cognitive_memory/cognition/perspective_projection.py)

## 验收回执

- CCA-5 合计 24 项定向测试通过，其中 9 项为本轮新增用例。新增覆盖五项机制、授权重验、修订、扫描边界、反例和来源。[用例](../../../service/tests/unit/test_cca5_remaining.py) · [定向 JUnit](cca5-closeout-targeted.xml)
- 64 组确定性合成参数分别对照五个机制，共 320 次判定，全部匹配预设标签。五个简化对照合计匹配 120/320。对照代表有意省略某些信息的规则，用于验证机制在这些受控输入上的行为。真实人群表现、校准与文化适配性仍需独立验证。[复现脚本](benchmark_cca5_remaining.py) · [对照回执](cca5-closeout-experiment.json)
- 默认检索的构造基准 158 条查询逐题结果和指标与 T1 一致。Recall@5 为 88.97%，MRR@5 为 0.8348。历史错误代理指标也原样保留。[对照回执](cca5-closeout-default-comparison.json)
- 当前工作树的服务全量回归 775 项通过，零失败、零跳过，耗时 218.62 秒。保留一条现有 Starlette TestClient 弃用提示。[全量 JUnit](cca5-closeout-junit.xml) · [运行日志](cca5-closeout-regression.log) · [源码摘要](cca5-closeout-source-receipt.json)

## 隔离边界

测试使用临时用户目录、临时 Bank 和合成记录。五项新机制由隔离调用方显式调用。Bank、来源权限、撤回、授权快照和传播依赖由可信加载器提供。真正的跨链删除仍须由已有治理路径执行。项目内未接入默认检索、在线画像、持久化投影、客户端或生产发布。

撤回此阶段可使用两个阶段提交的反向代码变更，无配套数据库迁移。CCA-6 属于后续阶段。
