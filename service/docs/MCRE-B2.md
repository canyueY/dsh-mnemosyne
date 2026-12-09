# B2 原文召回

Core 的现有 MCRE 请求保持原有字段和默认行为。选择 B2 时，在 Node 服务进程设置以下变量，并用原有宿主或 SDK 调用 POST /api/v1/retrieve/mcre。

| 变量 | B2 配置 |
| --- | --- |
| MNEMOSYNE_MCRE_RETRIEVAL_MODE | b2，缺省为 legacy |
| MNEMOSYNE_MCRE_BGE_MODEL | bge-small-en-v1.5 或 bge-small-zh-v1.5，B2 缺省为英文 |
| MNEMOSYNE_MCRE_BGE_DIR | 所选模型的本地固定快照目录 |
| MNEMOSYNE_MCRE_TOKENIZER | 现有 MCRE 校验过的本地 Reader 分词器 |

Core 在已有 Bank、授权和任务范围内做 turn 级 BM25 和本地 BGE 召回，以 RRF k=60 融合。英文词法沿用 E7 闭集停词口径，中文模型使用 Core 的词法分词。每个请求复核授权和来源版本，应用既有任务范围的会话预算。编码仅发生在读时，文档侧复用按范围和版本隔离的有界缓存。

同一会话中有明确连续位置的 turn 可以进入相邻窗口。每段原文完整保留，重叠窗口共享同一个 Observation ID 和预算。B2 返回原有的正文、证据引用和字符跨度，并附加时间戳与角色。调用方可直接使用返回的 reader_prompt.system 和 reader_prompt.user。reader_prompt_tokens 计入两段消息和 128 Token 的封装预留，正文和总预算分别复检。调用方追加上下文时应重新核算最终 prompt。

模型或分词器资源缺失时沿用 MCRE 的服务不可用响应。任务范围内无可用 turn 时返回空上下文。可恢复配置时将模式设回 legacy。
