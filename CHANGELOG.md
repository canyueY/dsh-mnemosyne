# Changelog

## Standalone 2.0.0 — 2026-11-03

- **Standalone 独立分发**：新增 `standalone/`，发布 `dsh-mnemosyne-standalone-2.0.0.tgz`（DSH 适配层 + 内嵌 Node + runtime/setup 脚本）。
- 独立 Memory Bank 与独立 Python venv；并发启动锁、60s 冷启动预算、崩溃自动重启、跨 DSH 重启接管 Node。
- `standalone/` 自带 README / CHANGELOG / RELEASE_NOTES / BENCHMARK；Monorepo 根目录结构不变。
- 在桌宠 59,303 条记忆的只读副本上完成回归：`quick_check=ok`，search 14.4 ms，recall@10 83.3%，context 445.5 tokens。

## Unreleased

- **AT61 求解与独立验证（2026-11-28）**：新增固定版本本地 Qwen3-VL-2B 多图/网格适配、输入/答案隔离、预测封存与独立评分，完成 39 条尝试及独立算法对照。守恒 6/12、变换 6/12、组合 0/8，能力门槛未通过，验收仍 `blocked`；实现剖面为 `operationalized_with_limits`。补充训练排除来源审查及公开题资源失败回执，详见 `docs/AT61_SOLVER_ACCEPTANCE.md`。

- **认知接口补齐（2026-11-28）**
  - 感知超过预算或显式 defer 时返回 202，自动感知保持关闭
  - 幂等键包含操作者、操作和客户端键；重复提交返回原回执
  - 严重预测误差排队下一次预测，不改写已密封的概率
  - `GET /cognition/scenes` 只读返回已知场景，不接受可执行场景配置
  - 检索响应回显 `request_id`
  - 真实视觉、示范帧、工具收据、多模态模型和物理标定仍未验收
- **真实依赖隔离验收（2026-11-28，版本保持 2.0.0）**：补充真实截图 OCR、固定版本 CLIP 图文/变换对照、真实视频时段与单模态消融、宿主复制结果回执、公开双目标定误差和物理/抽象任务材料。七条形成有明确范围限制的隔离回执；AT61 缺求解适配与训练排除证据，仍 blocked。未部署正式节点，详见 `docs/REAL_DEPENDENCY_ACCEPTANCE.md`。
- 动作复现不再接受自报收据即成功：需可信宿主 resolver 核验任务、操作和结果；Node 工具增加 `task_id` 转发。联网预算标记、`real_media`、模型元数据、自报物理误差及 `held` 标记均不能独立证明执行或能力。

- **DSH 0.2.2-rc.1 实机适配验证（2026-11-09）**
  - 以 desktop profile 从最新源码安装 bundle，`memory_*` 工具在 0.2.2 Host 中注册成功
  - `memory_health` 返回 `overall=OK`；`memory_search` 正常返回检索结果
  - 继续保留 `engines.dsh >=0.2.1-0 <0.3.0`，不无故切断 0.2.1 用户
- **DSH 0.2.2-rc.1 宿主接口兼容**（仍锁 `engines.dsh >=0.2.1-0 <0.3.0`）
  - `dsh.plugin.json` 增加 `contributes.tools` / `contributes.skills` 与 `main`，供 0.2.2 插件管理器编目
  - 继续不导出 `Config`（0.2.1-rc.5 至 0.2.2-rc.1 对 `null` Config 会在 `settings.describe` 崩溃）
- **DSH 0.2.1 宿主接口兼容**
  - `engines.dsh: >=0.2.1-0 <0.3.0`（含 rc；准入以 `engines.dsh` 为准）
  - `dsh.manifestVersion: 1`；peer `@deepseek-ai/dsh-tools` 对齐 0.2.1
  - tool `output.schema` 使用 `{ type: 'object', additionalProperties: true }`（`type:json` / 空 `{}` 会被 0.2.1 `defineTool` 拒绝）
  - `execute(args, exec)` 转发 `exec.signal` 到 MemoryClient
  - 以 `@deepseek-ai/dsh-tools@0.2.1-rc.5` 实机校验全部 memory_* 工具可注册

## 2.0.0

- 合并 `canyueY/mnemosyne` 2.0 Node 到 `canyueY/dsh-mnemosyne`，建立 2.0 单一权威仓
- 根目录保留 DSH 插件适配层；Node / Core / Memory Bank 位于 `service/`
- 旧 DSH 插件完整归档到 `legacy/dsh-plugin/`，并保留 tag `legacy/dsh-plugin-0.2.0`
- 数据目录统一为 `%LOCALAPPDATA%\Mnemosyne Memory Bank`
- Python / npm 版本同步到 `2.0.0`
- 原 2.0 历史见 `service/CHANGELOG.md` 与原 `canyueY/mnemosyne` 仓库
