# WP11 delivery and CAE-14 peer events

WP11 uses an explicitly managed Bank pointer. The operator supplies the stopped baseline Bank path, an existing release workspace with a baseline pointer, an exact Python wheel, a local wheelhouse, and a hash-pinned dependency lock. Use a private workspace with access restricted to the release operator because backup packages retain Bank data and configuration. A baseline pointer contains format `wp11.pointer.v1`, absolute `bank_root` and `python` paths, and mode `read_only`. The managed host compares the installed program's complete migration IDs with the Bank before starting, including older programs that accept unknown schema versions. A managed Node host selects this pointer when `MNEMOSYNE_RELEASE_POINTER` is set.

Run `python service/scripts/reconstruction_release.py delivery <operation> <manifest.json>` with the checkout's service package on the Python path. Use `build` to produce the wheel, npm bundle and build manifest from a clean checkout. Use `preflight` for identity, capacity, exact migration prefix and matrix checks. Use `stage` to take a SQLite backup with committed WAL frames, hash the recovery package, restore to a new directory, install from the locked wheelhouse and rehearse the migration. Run `status --stage <directory>` to obtain the operation bindings. The stage receipt lists applied migration IDs, the schema digest and backup and candidate file hashes.

Keep the host stopped during pointer switches. `promote` and `rollback` each require `--stage`, `--approval` and `--approval-key`. The signed envelope includes `approval.binding` from status, an operator approval reference, `valid_from`, `expires_at`, and an HMAC-SHA256 of the canonical approval JSON. Treat the signing key as operator-controlled. After an unknown result run `reconcile` with the same stage and manifest. The pointer determines which Bank is selected. A changed Bank blocks rollback and preserves both generations for explicit reconciliation. For disaster recovery use `restore --stage <directory> --restore-to <new-directory>` to verify and extract the sealed Bank even if the source is unavailable. This command leaves the active pointer untouched. The default release path stays read-only. The separately approved phased path below can resume foreground writes. Managed hosts start without the dispatcher.

The compatibility declaration uses `new_reads_old`, `old_reads_new`, `old_client_new_server` and `new_client_old_server`, each with a status of `supported`, `reject` or `adapter_required` and a named evidence reference. Promote requires both forward paths to be supported. Reverse paths with unsupported schemas use the preserved baseline release and Bank. Do not apply a reverse schema migration to the promoted Bank.

To rehearse the flow with a clean checkout and synthetic 039/040 Banks, run `python service/scripts/accept-wp11-isolated.py <new-output-directory> <wheelhouse> <hash-lock>`. The output includes per-Bank manifests, recovery package hashes, journal states and the rollback receipt.

CAE-14 adds an authenticated directional mailbox at `/api/v1/events/peer`. Discover schema and capability support at `/contract?versions=2,1&require=notice,ack`. A peer client uses its own same-Bank agent grant to publish, poll, and acknowledge. Publication takes a sender-scoped delivery key, a recipient, a schema version and a finite notice code. Poll before acknowledgement can replay the same notice. A duplicate acknowledgement has no additional effect. A v1 poll receives a candidate notice with v2-only fields omitted. Unsupported input fails explicitly. The existing v1 SSE stream keeps its original public event types and directed notices stay out of that stream. A notice carries no authority to promote a Claim or cause an action.

## 分档发布与写入后回退

在发布清单里显式增加 rollout，提供 canary_grants（已有 Agent grant ID）及经审核的 backup_ms、restore_ms 上限。普通 promote 会拒绝该清单。以下步骤仍使用 reconstruction_release.py delivery，并传入相同 manifest 和 --stage。

1. 运行 mirror，提交该操作专属签批。用返回的镜像指针启动候选，只读比对既定 Bank 的检索样本和写入拒绝，并关闭镜像宿主。用 record-check --tier mirror --check <JSON> 登记正整数 queries、同值 matches 与 write_denied=true。此时正式指针保持原位。
2. 取得绑定了镜像回执的新签批，运行 canary。旧宿主应停机。候选是唯一受管写者，只有列出的现有有效 grant 可以通过正常 Bank 权限发布定向事件。受管宿主使用同一文件锁，第二个写者及被关闭的镜像无法启动。验收后停机，使用 record-check --tier canary --check <JSON> 登记 event_id、正整数 denied 与 second_writer_refused=true。
3. 取得绑定了灰度回执的新签批，运行 cutover，再从正式指针启动候选。核对 Schema、健康和权限。程序保持后台 dispatcher、WP07 执行入口与 U3 遥测关闭。当前默认路径继续保持只读。

在写者停机后运行 export。此命令生成新的完整补偿包目录及版本化 JSON 清单，包含最后一次一致性点的 SQLite、配置、库内媒体、文件摘要、逻辑摘要和活动指针。重新导出会保留旧版本，包中无运行态 token。核对新包，取得绑定该包的 export_rollback 签批后再执行回退。包损坏、候选新增写入或基线改变都会停止回退。成功仅切回未改动的旧库，保留候选和密封快照。新记录由人工审阅后按现有受治理入口重放，补偿包不自动回写旧 schema。发生未知提交时先运行 reconcile。

实测命令为 python service/scripts/accept-wp11-rollout.py <空输出目录> <wheelhouse> <hash-lock> <历史039版本离线虚拟环境的Python>。脚本从干净源码构建候选，默认生成 30,000 条记忆、四个逻辑 Bank、权限、全文索引和 16 MiB 合成附件。验收 JSON 分别记录备份、恢复、各档指针操作及宿主就绪耗时。合成演练阈值与结果不直接充当本机真实生产库的时限承诺。
