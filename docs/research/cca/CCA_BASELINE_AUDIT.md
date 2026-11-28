# CCA-0 · 现有系统与基线

Node 独立 Git 仓库在桌宠仓内，以 dsh-mnemosyne 兼容入口指向 Mnemosyne项目集/projects/dsh-mnemosyne。Node HEAD 6ac41517e6d43c02a41a2ea2bd24058f7a08f38f，分支 feat/shallow-memory-lifecycle，采集时 194 条 porcelain 状态。Host HEAD 7247888ba17c874cbede0fdf1bc24708b32eb831，分支 feat/admin-live-data。两边均有未提交工作。冻结使用[源码与测试摘要](baseline-snapshot.json)，提交号不能代替工作树摘要。

- 权威层：Node 的 storage/db.py 与 storage/migrations.py 管理 SQLite 和 schema，core/service.py 管业务操作。claims/store.py、evidence/object_store.py、knowledge/store.py 分离命题、证据和知识。展示投影不作为权威。
- 调用链：桌宠 cognitive_memory_bridge.py 与 Workspace tools/amadeus_workspace_server.py/mnemosyne_client.py 走 Node REST。DSH 插件在 src/index.js 与 src/memory-client.js 接入同一节点。MCP 和 SDK 各有传输入口。检索的授权上下文、排序与打包分布在 api/app.py、context/request.py、retrieval/pipeline.py、retrieval/fusion.py、retrieval/packing.py。关系和检索分数不表达命题真实性。
- 状态链：TMS 支持集合、SCC 和传播授权在 tms/；证据根身份和派生修订在 evidence/。Claim 有效期、版本和状态可作为双时态输入，历史可用性须逐记录证明。当前不能普遍声称可按任意 known_at 重建快照。
- 治理链：governance/access.py 与 security/context.py 约束主体与 Bank。identity/grants.py 管撤销及修订，strategy/fencing.py 管 worker 代次。现有 worker 租约和 CBCC 生产审批 Permit 是不同层次的约束。
- 事件与学习：events/contract.py、events/bus.py 是事件协议和分发；jobs/dispatcher.py、strategy/watermarks.py 是运行基础；巩固、图式、归因反馈等分别已有实现，暂未形成白皮书的统一重放机制。反馈结果的 confidence_delta 仍为 0.0。

基础补强复核：

1. **T1** 已具备 158 条构造查询和 23 个基准来源用例。本轮重跑 158 条查询全部逐题一致。Recall@5 0.8897058824，MRR@5 0.8348039216。旧事实误召回与未存信息候选返回分别 10/10，后者是误答代理而非生成模型实际误答。见[对照结果](baseline-comparison.json)。
2. **T2** 已有版本化 Provider、离线回填及本地 BGE A/B。历史结果是 MRR 0.8348→0.8407，两类对抗缺口仍在，在线仅词法候选即时编码重排。默认仍为哈希，此轮未重跑 BGE。见[T2 验收](../../../engineering/mnemosyne-retrieval-benchmark-v1/T2-PROVIDER.md)。
3. **T3** 已有临时 Bank 批次预演、晋升、软淘汰、回滚、预算、重试与熔断。定时入口仅预演。生产批次常开和 TSCR 各缺独立证据。见[T3 记录](../../../engineering/mnemosyne-consolidation-t3/STATUS.md)。
4. **T4** 显式 kitchen 源于打包资源。排序在融合后应用场景增量，原证据分数不被重写。基准逐题等价，厨房专项覆盖另有记录。
5. **T5** 审计覆盖 89 小节、874 行，另有重点人工抽查。定位是保守清单，逐句实验支持未建立。原 README 与 Capability Matrix 的未改动核验见历史回执。
6. **T6** 现行六组核心案例加配置反例，共 38 项。历史变异回执覆盖冻结和激活；图式 dry-run 未见独立变异变红回执，本轮定向套件覆盖其正常断言。历史生产解释器全量 670 项，当前重跑的是 80 项。见[基础补强记录](../../../engineering/mnemosyne-foundation-closeout/交付与验收.md)。

治理与生产一览：历史 K2 记录现有部署及 038。后续正式回执记录 build 1（2cf69051…）、服务写入模式与启用 worker 的验收。白皮书所谓生产只读是本阶段工作权限，和历史运行配置存在差异，不能据此推定服务当前进入只读或擅自关闭已有服务。本轮只读代码和回执，未探测当前生产运行。旧 R1 清单 36 项的证据混合且仍标隔离，单次生产链路验收也不能替代该清单。037 的 180/181 记录有过对特定窗口的用户许可，执行因窗口、签名及执行器未满足停止。后续候选的许可不能继承。035/036/037 不进入 CCA 执行；另行核对独立 Gate。见[正式部署回执](../../../engineering/mnemosyne-foundation-closeout/release/production-release-receipt.json)。
