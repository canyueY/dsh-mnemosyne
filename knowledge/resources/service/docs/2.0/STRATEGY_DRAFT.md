# P5 Strategy / Experience Draft

> 原文档 [`service/docs/2.0/STRATEGY_DRAFT.md`](../../../../../service/docs/2.0/STRATEGY_DRAFT.md)。以下内容由原文档索引而来，正文仍以原文件为准。

# P5 Strategy / Experience Draft

**Status：** first-class tables + propensity + gated offline eval  
**Date：** 2026-10-31

## Package

`cognitive_memory/strategy/`

| Module | Role |
|---|---|
| `experience_store` | create/list Experience |
| `strategy_store` | propose/list/retire Strategy + StrategyLog |
| `propensity` | overlap & propensity (no training) |
| `offline_eval` | gated evaluation report |
| `metacontroller` | schedule reflect/reevaluate only |

## Migration

`012_strategy_v1` → `experiences` / `strategies` / `strategy_logs`

## Non-goals (still forbidden)

- Online RL policy weight updates
- Auto ACTIVE without `RL_POLICY_DEPLOYMENT`
- Unbounded MetaController autonomy

## Completed bounds

- MetaController schedule actions including recommend/retire/batch reevaluate
- Online A/B metrics under `BANDIT_EXPERIMENT` (`013_ab_v1`)
