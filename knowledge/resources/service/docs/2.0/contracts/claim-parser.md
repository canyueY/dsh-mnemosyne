# Contract: Claim Parser

> 原文档 [`service/docs/2.0/contracts/claim-parser.md`](../../../../../../service/docs/2.0/contracts/claim-parser.md)。以下内容由原文档索引而来，正文仍以原文件为准。

# Contract: Claim Parser

**Version：** claim.parser.v1  

Pipeline: Raw → Rule Parser → (optional model) → AST Validator → Parse Confidence → Candidate.

Parse confidence ≠ evidence confidence. Illegal AST must not persist as normal Claim. Unexpressible → Unresolved.
