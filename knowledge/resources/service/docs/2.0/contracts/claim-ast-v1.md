# Contract: Claim AST v1

> 原文档 [`service/docs/2.0/contracts/claim-ast-v1.md`](../../../../../../service/docs/2.0/contracts/claim-ast-v1.md)。以下内容由原文档索引而来，正文仍以原文件为准。

# Contract: Claim AST v1

**Version：** claim.ast.v1  
**Phase：** P0.5 / P1  

## Shapes

```text
Atom(subject, predicate, arguments[], modality?)
Negation(target)
Temporal(interval=[start,end), target)
Conditional(condition, consequence)
Unresolved(raw_text, missing_fields, parse_attempts[], reason_codes[])
```

## Rules

- AST version required on envelope.
- Unexpressible logic → Unresolved (never force Atom).
- Normalization is deterministic; no LLM in normalize path.
- Parser upgrade must not silently rewrite historical Claim AST rows (future persistence).
