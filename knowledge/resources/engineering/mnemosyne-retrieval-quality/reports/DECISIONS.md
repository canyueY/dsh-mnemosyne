# DECISIONS

> 原文档 [`engineering/mnemosyne-retrieval-quality/reports/DECISIONS.md`](../../../../../engineering/mnemosyne-retrieval-quality/reports/DECISIONS.md)。以下内容由原文档索引而来，正文仍以原文件为准。

# DECISIONS

- 复用 mnemosyne-next 已落地的 AnswerSelection / fusion / budget / ledger / fencing，不造平行库。
- 本地哈希通道显式 `semantic_model=unavailable`；`candidate_similarity` 不作事实。
- 巩固输出补 `consolidation_level=derived_summary`；神经 Dream 标 disabled。
- 预算信封增加 `tools_descriptions`/`memory_tags` 契约别名；无准确 tokenizer 不宣称硬上限。
