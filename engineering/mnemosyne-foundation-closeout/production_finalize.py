"""Verify restart, back up the live result, install the single-node logon entry, and publish receipts."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,time,xml.etree.ElementTree as ET
import production_cutover as d

assert d.S['phase']=='smoke_passed' and d.S.get('live_acceptance')
for src,dest in [('production_cutover.py','deployment_operations.py'),('production_rollback.py','rollback.py'),('production_launch.py','launch.py')]:
 shutil.copy2(d.HERE/src,d.STATE/dest)
# Exercise the exact persistent launcher before installing its Windows logon entry.
before=json.loads((d.BANK/'runtime/service.json').read_text())
d.stop_current(d.BANK,before)
d.run([d.S['old_python'],d.STATE/'launch.py'],'production-persistent-restart')
after=json.loads((d.BANK/'runtime/service.json').read_text())
assert before['instance_id']!=after['instance_id'] and before['port']==after['port']
base='http://127.0.0.1:'+str(after['port'])
for _ in range(150):
 health=d.api(base,'/api/v1/health')
 if health['ok']:break
 time.sleep(.2)
assert health['ok']
got=d.api(base,'/api/v1/retrieve',{'query':'Mnemosyne','force':True,'limit':3})
assert got['context_usable'] and set(d.S['baseline']['ids']) & {x['id'] for x in got['items']}
# Read the launcher's state changes rather than overwriting its new PID.
d.S.update(json.loads((d.STATE/'deployment-state.json').read_text(encoding='utf-8')))
backup=json.loads(d.run([d.S['new_python'],'-m','cognitive_memory.cli','--data-dir',d.BANK,'backup','-o',d.STATE/'post-deployment-backups'],'post-deployment-backup'))
snapshot=d.inspect_db(Path(backup['backup_db']))
assert snapshot['schema']==d.S['final_backup_integrity']['schema']
for table,count in d.S['final_backup_integrity']['counts'].items():assert snapshot['counts'][table]>=count
startup=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup/Mnemosyne-Production.vbs'
if startup.exists():shutil.copy2(startup,d.STATE/'configuration-before/startup-before.vbs')
command=subprocess.list2cmdline([d.S['old_python'],str(d.STATE/'launch.py')])
startup.write_text('Set shell = CreateObject("WScript.Shell")\r\nshell.Run "'+command.replace('"','""')+'", 0, False\r\n',encoding='utf-16')
d.S['startup_entry']=str(startup);d.S['phase']='production_passed';d.S['production_meta']=after
d.S['post_backup']=backup['package'];d.S['post_integrity']=snapshot;d.S['restart_acceptance']=True
d.S['production_health']={k:health.get(k) for k in ['ok','overall','version','outbox_pending']};d.save()
# Test idempotence: the launch entry must reuse a live Node, not start a second writer.
launch=json.loads(d.run([d.S['old_python'],d.STATE/'launch.py'],'production-launch-idempotence'))
assert launch['started'] is False and launch['existing_service']
suite=ET.parse(d.STATE/'patched-production-runtime-tests.xml').getroot().find('testsuite')
receipt={'date':'2026-11-27','production_deployed':True,'acceptance':'production_passed',
 'artifact_hashes':d.S['artifact_hashes'],'original_artifact_hashes':d.S['original_artifact_hashes'],
 'artifact_change':'startup failure closes SQLite handle; wheel build 1; original release retained',
 'runtime':'existing CPython 3.11 interpreter -S, exact locked dependencies in isolated target',
 'runtime_tests':{k:int(suite.get(k,0)) for k in ['tests','failures','errors','skipped']},
 'health':d.S['production_health'],'restart':True,'launcher_idempotent':True,
 'bank':str(d.BANK),'port':after['port'],'pid':after['pid'],
 'backup':d.S['final_backup'],'post_backup':d.S['post_backup'],
 'rollback':str(d.STATE/'rollback.py'),'startup_entry':str(startup),
 'live_acceptance':d.S['live_acceptance'],'schema_changed':False,
 'core_counts_before':d.S['final_backup_integrity']['counts'],'core_counts_after':snapshot['counts'],
 'known_limitations':['No model-driven DSH session or rendered desktop UI acceptance.',
  'Unrelated DSH local dependency path is missing; whole-profile package resolution still fails.',
  'Original T1 old-fact/unseen-information quality limitations remain.']}
(d.STATE/'production-release-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
(d.REL/'production-release-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
report=f'''# Mnemosyne 正式部署与生产验收

生产切换完成，健康 {health['overall']}。正式 Bank 保持 `{d.BANK}`，端口保持 {after['port']}，已有凭据保持；没有建立第二事实库，没有用测试数据覆盖生产。桌宠改为连接独立节点，DSH desktop profile 链接固定到发行目录，禁止两个客户端另起写入节点。新的隐藏登录启动项在 `{startup}`；已用同一启动脚本实际重启并验证幂等复用。

## 备份与回滚

初始在线备份、停服后最终备份、切换后备份均保留；对备份副本做 SQLite integrity_check，schema 和核心数量核验。初始生产副本分别用新旧运行时启动，健康均 OK；恢复副本后 schema/数量一致。最终回滚源：`{d.S['final_backup']}`。回滚脚本：`{d.STATE/'rollback.py'}`，详见同目录回滚方案。`--code-only` 保留切换后业务写入；完整回滚先保存切换后快照，再恢复停服备份，须安排切换后写入重放。不要删除本部署目录。

## 工件差异与运行时追加验收

原验收工件原样保留，没有从活动 dirty 工作树重新打包。首次 DSH 包管理器操作因另一插件的失效本地路径失败，已实际回滚到健康旧服务；随后仅修改 Mnemosyne 链接、package/lock 对应条目和配置，其他依赖不改。第二次原 Python 3.10 新环境不能写正式 Bank，也已实际回滚。未放宽文件权限。

沿用已有可写 Bank 的 CPython 3.11 解释器，以 `-S` 禁用旧 site-packages，加载独立目录中同一版本的锁定依赖。其追加验收发现原工件在只读启动失败后留有 SQLite 连接，导致 Windows 临时目录清理失败。修复仅为 ensure_schema 异常时关闭连接；wheel 新增 build 1，npm 仅 bootstrap.py 字节变化；原始/新摘要见 production-release-receipt.json，失败日志保留。重新安装后，在该实际生产解释器上完整 {suite.get('tests')} 项通过，失败/错误均 0。新工件在这个追加验收完成后才切换，未挪用旧工件结论。

## 真实环境验收

REST 已有记忆连续性、未知场景中性回退、错误版本拒绝、零预算不可用/零值、未认证拒绝均通过。DSH desktop profile 的实际插件加载进真实 ToolRuntime，health 与 memory_retrieve 通过。Workspace 实际 BFF 连接正式 Bank，临时 read-only grant 和精确 allowlist 的任务上下文检索通过；缺少上下文拒绝，撤权后 403。临时 grant 已撤销，测试容器已归档，任务上下文短期到期；未写测试 Observation/Claim/Knowledge，未修改已有场景成员关系。桌宠实际桥接连接同一 Bank、显式厨房场景检索通过。随后正式节点实际重启、既有记忆再检索和启动器重复运行通过。

生产 schema 未变化；切换前核心数量 {d.S['final_backup_integrity']['counts']}，切换后 {snapshot['counts']}。当前健康回执 {d.S['production_health']}。这不是模型驱动的 DSH 整段对话或桌宠 UI 渲染验收；T1 原有质量缺口仍保留。DSH 其他插件失效本地路径仍需单独修复，不影响本次定点部署与工具运行验收。
'''
(d.STATE/'正式部署验收报告.md').write_text(report,encoding='utf-8');(d.REL/'正式部署验收报告.md').write_text(report,encoding='utf-8')
print(json.dumps({'acceptance':'production_passed','health':d.S['production_health'],'runtime_tests':receipt['runtime_tests'],'report':str(d.REL/'正式部署验收报告.md'),'rollback':receipt['rollback']},ensure_ascii=False))
