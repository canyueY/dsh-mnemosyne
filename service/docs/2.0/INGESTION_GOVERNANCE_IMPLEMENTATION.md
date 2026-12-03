# Mnemosyne 2.0 录入治理实现说明

## 当前接入点

所有 REST `POST /api/v1/observations` 请求仍然进入既有 `ObservationIn ->
ingest_observation() -> MemoryService.capture_observation()` 链路。新增门禁位于
归一化之后、Observation 持久化之前，不改变 Observation、Evidence、Claim、Knowledge
或 Truth Maintenance 的生命周期。

流程为：

```text
输入 -> Identity/工作区授权 -> 威胁扫描 -> Profile/内容类型策略
     -> IngestionDecision -> quarantine 或原 Observation 链路
     -> 持久化结果回写审计 -> 检索阶段二次安全过滤
```

普通内容仍由原有服务创建 working/shallow 记忆和 consolidation task；治理层不会把
Observation 自动提升为长期 ACTIVE。高风险内容只进入隔离表，人工批准也不会直接写
Observation，必须由调用方重新走原入口。

## 新增模型和表

- `ingestion_profiles`：版本化策略档案；内置 `general`、`agent_development`、`roleplay`。
- `ingestion_rules`：为后续细粒度规则保留版本/优先级/启用状态。
- `ingestion_decisions`：来源、profile/version、内容类型、命中规则、威胁等级、动作、结果和 Observation 关联。
- `ingestion_quarantine`：原始隔离载荷与人工复核状态。

迁移名为 `024_ingestion_governance_v1`。治理模块还带有旧数据库兼容性的
`CREATE TABLE IF NOT EXISTS`，因此升级不会要求迁移 Memory Bank 内容。

## API

- `GET /api/v1/ingestion/profiles`
- `POST /api/v1/ingestion/profiles`：仅 Node/用户管理员可创建或保存新版本
- `GET /api/v1/ingestion/profiles/{profile_id}/versions`
- `POST /api/v1/ingestion/simulate`：只评估，不写决策、不写记忆。
- `GET /api/v1/ingestion/decisions?quarantine_only=true`
- `POST /api/v1/ingestion/quarantine/{quarantine_id}/review`

以上接口复用既有 Node/Agent access grant；策略写入还要求 Node/用户管理员，避免 Agent
把普通记忆或自身输出升级成全局规则。Workspace 已接入 `/api/ws/ingestion/*` 代理，
提供策略编辑、隔离复核、只读模拟和批量模拟。

## 安全边界

检测覆盖提示词覆盖、中文指令注入、持久化注入、外泄/凭据索取、工具/命令执行、
隐藏 Unicode，以及可疑 Base64 编码指令。检测只做分类，不解码执行内容。来源可信度、
事实状态、风险等级和指令权限仍是独立字段；风险内容在召回阶段再次排除。

## 验证

`tests/unit/test_ingestion_governance.py` 覆盖：策略差异、情绪内容、注入隔离、审计关联、
模拟无副作用、隔离复核不绕过 Observation。完整服务测试结果：461 passed，1 个既有
TestClient/httpx 弃用警告。

## 当前边界

规则编辑、版本快照、隔离复核、只读模拟和批量模拟已经接入 Workspace；复杂 OCR/ASR
多轮检测仍沿用来源类型与文本安全门禁，后续可在同一 `evaluate_ingestion()` 扩展专用
分析器，不改变 Observation/TMS 契约。默认仍是分级授权，未自动打开全量长期记忆。
