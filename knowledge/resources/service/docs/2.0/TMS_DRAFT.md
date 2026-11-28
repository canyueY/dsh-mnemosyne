# P4 TMS Draft

> 原文档 [`service/docs/2.0/TMS_DRAFT.md`](../../../../../service/docs/2.0/TMS_DRAFT.md)。以下内容由原文档索引而来，正文仍以原文件为准。

# P4 TMS Draft

**Status：** engine + Claim wiring (in-memory + optional persist)  
**Date：** 2026-10-31

## Package

`cognitive_memory/tms/`

| Module | Role |
|---|---|
| `models` | Justification, Edge, Belief |
| `scc` | Tarjan SCC |
| `engine` | add/retract justification, propagate with budget |
| `store` | optional SQLite persistence (`011_tms_v1`) |

## Claim wiring

- `submit_verified` → AND-justification from evidence refs
- `transition(disputed|rejected|superseded)` → retract / invalidate
- `redirect` → dependent claims reevaluate (OUT or alternate)

## API

- `POST /tms/justifications`
- `POST /tms/propagate`
- `GET /tms/belief/{node_id}`
