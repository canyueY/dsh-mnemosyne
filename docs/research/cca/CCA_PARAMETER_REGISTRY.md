# CCA 参数登记

下列为既有只读基线记录及隔离候选。凡待批项默认值为 null，不是算法默认。版本以源码摘要和资源摘要绑定，隔离候选采用 CCA-H1，获得审批前无运行配置。

- retrieval.weights（语义，retrieval/scoring.py）。类型 Map[str,float]，各项无量纲非负，生产基线 R/T/S/E=.45/.20/.20/.15。来源 DEFAULT_WEIGHTS。校准暂无，冻结兼容。
- retrieval.kitchen.alpha（语义，resources/retrieval-scenes.json）。float [0,1]，无量纲，沿用 kitchen-v1 的 .10。历史场景矩阵；显式配置，仅排序。未校准。max_candidates 为正整数候选数，既有 200。
- feedback.confidence_delta（语义，cognition/feedback_learning.py）。float，允许集合 {0.0}，单位为置信度增量，既有治理冻结，无校准。
- shallow.lifecycle（治理策略，resources/shallow-memory.json）。有序非负整天边界 80/120/200，既有唯一配置源。沿用，不转为 CCA 概率阈值。
- lineage.max_nodes/max_depth（工程保护，CCA-1）。正整数，分别节点数与边数，null。用深链、宽图和撤销延迟试验定边界，待批准。
- temporal.interval_convention（语义，CCA-1）。枚举 closed_open 或既有契约兼容方式，UTC 时间戳，null。先增量审查现有边界，再用迟到、同瞬时版本用例决定，待批准。
- replay.weights/penalty（学习，CCA-3）。有限向量及非负系数，无量纲；null。开发集调优，冻结集验证。公平份额和任务上限另作预算，待批准。
- bocpd.hazard（统计先验，CCA-2/3）。概率函数 (0,1)，null。合成模式与开发分组估计，待批准。
- calibration.beta_prior（统计先验，CCA-4）。两个正实数，伪计数，null。按任务族和版本估计，待批准。
- retrieval.rrf_k/graph_alpha（语义，CCA-2）。正秩偏置与 [0,1] 阻尼概率，候选 null。现有 RRF 实现留用既有值，E1 校准，待批准。
- experiments.budget/noninferiority_margin（资源与风险，CCA-8）。CPU 秒、MiB、磁盘、查询样本数和指标特定区间，null。试测后用户确认，再冻结测试集。
