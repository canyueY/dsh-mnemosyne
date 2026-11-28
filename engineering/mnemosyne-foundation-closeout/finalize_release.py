"""Collect completed independent test and isolated-release evidence; never opens a Bank."""
from pathlib import Path
import hashlib
import json
import re
import socket
import tarfile
import zipfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'release'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def junit(path):
    tree = ET.parse(path).getroot()
    suites = [tree] if tree.tag == 'testsuite' else list(tree.findall('testsuite'))
    result = {k: sum(int(s.get(k, 0)) for s in suites)
              for k in ('tests', 'failures', 'errors', 'skipped')}
    assert result['failures'] == result['errors'] == 0, (path, result)
    return result

source = junit(HERE / 'release-full-tests.xml')
assert source['tests'] >= 670
wheel = junit(OUT / 'wheel-tests.xml')
host = junit(OUT / 'host-tests.xml')
receipt = json.loads((OUT / 'release-receipt.json').read_text(encoding='utf-8'))
assert receipt['release_acceptance'] == 'isolated_passed'
assert receipt['worker_enabled_health']['overall'] == 'OK'
plugin = (OUT / 'plugin-tests.log').read_text(encoding='utf-8-sig', errors='replace')
if '\x00' in plugin:
    plugin = (OUT / 'plugin-tests.log').read_text(encoding='utf-16')
def count(name):
    match = re.search(r'(?:#|ℹ) ' + name + r' (\d+)', plugin)
    assert match, name
    return int(match.group(1))
plugin_counts = {k: count(k) for k in ('pass', 'fail', 'skipped')}
assert plugin_counts['fail'] == 0
ports = sorted(set(int(p) for p in re.findall(r'DSH_MEMORY_BOUND 127\.0\.0\.1:(\d+)',
    (OUT / 'stage.log').read_text(encoding='utf-8', errors='replace'))))
for port in ports:
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=.2):
            raise AssertionError(f'isolated port remains open: {port}')
    except OSError:
        pass
manifest = json.loads((OUT / 'source-manifest.json').read_text(encoding='utf-8'))
eol_changes = []
with zipfile.ZipFile(next((OUT / 'artifacts').glob('*.whl'))) as wheel_archive, \
        tarfile.open(next((OUT / 'artifacts').glob('*.tgz'))) as npm_archive:
    for relative, expected_hash in manifest.items():
        current = (ROOT / relative).read_bytes()
        if hashlib.sha256(current).hexdigest() == expected_hash:
            continue
        if relative.startswith('service/src/'):
            original = wheel_archive.read(relative.removeprefix('service/src/'))
        else:
            original = npm_archive.extractfile('package/' + relative).read()
        assert hashlib.sha256(original).hexdigest() == expected_hash
        assert original.replace(b'\r\n', b'\n') == current.replace(b'\r\n', b'\n'), relative
        eol_changes.append({'path': relative, 'artifact_sha256': expected_hash,
                            'current_sha256': hashlib.sha256(current).hexdigest(),
                            'change': 'LF_to_CRLF_only'})
comparison = json.loads((HERE / 't4-comparison.json').read_text(encoding='utf-8'))
assert comparison['all_queries_equal'] and comparison['metrics_equal']
audit = json.loads((HERE / 't5-document-audit.json').read_text(encoding='utf-8'))
assert all(digest(ROOT / p) == h for p, h in audit['source_hashes'].items()), 'T5 document drift'
result = {'date': '2026-11-27', 'acceptance': 'isolated_passed',
    'source_tests': source, 'installed_wheel_tests': wheel, 'host_tests': host,
    'plugin_tests': plugin_counts, 'plugin_syntax_check': 'passed',
    'closed_isolated_ports': ports, 'source_files_verified': len(manifest),
    'post_build_line_ending_changes': eol_changes,
    'artifacts': receipt['artifacts'], 'runtime_lock': 'runtime-requirements.lock',
    't4_queries_exactly_equal': comparison['query_count'],
    't5_source_documents_unchanged': True,
    'production_accessed': False, 'production_deployed': False,
    'limitations': receipt['limitations'] + [
        'Constructed retrieval benchmark retains original old-fact and unseen-information failures.',
        'T5 is a conservative line inventory plus focused review, not proof of every documented capability.',
        'Plugin test skip remains explicitly recorded; no model-driven DSH session was run.']}
(OUT / 'release-manifest.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
report = f'''# T3–T6 独立复核与隔离发布验收

2026-11-27。结论：T3 剩余淘汰、T4 配置兼容、T5 文档审计、T6 行为守卫按当前约定通过复核；隔离安装、运行、恢复与发布工件验收通过。正式 Bank 未访问，未切换生产、未向包仓库发布，版本保持 2.0.0，未提交工作树。

## 复核发现及修复

1. 激活校验可能认可修改前的已验证命题，同时提交新正文或 generated 元数据。现在核对核验时正文及最终认识状态；两项独立反例验证均拒绝写入。证据：service/tests/unit/test_activation_reclassification_guard.py。
2. 恢复到用过的目录时，单独复制主数据库可能被目标残留 WAL 覆盖。恢复及恢复前快照改用 SQLite backup API；新测试验证恢复值及含旧 WAL 的安全快照。证据：service/tests/unit/test_restore_existing_wal.py。完整轮次重新构建工件并复跑，未沿用旧 wheel。

## 验收范围与结果

- 源码全量：{source['tests']} 项，失败 {source['failures']}，错误 {source['errors']}，跳过 {source['skipped']}；release-full-tests.xml/txt 在上级目录。
- 清洁 venv 中安装 wheel 后，禁用源码 pythonpath 的定向运行：{wheel['tests']} 项，失败/错误均 0。包含 T3/T6、厨房、REST 契约、WAL 恢复及迁移/只读启动。
- Host 本次独立重跑客户端、兼容和 Workspace 服务三个文件：{host['tests']} 项通过；此前 47 项记录是另一组测试，不混算为本次结果。
- 插件：{plugin_counts['pass']} 通过、{plugin_counts['fail']} 失败、{plugin_counts['skipped']} 跳过；npm run check 通过。跳过项仍保留原外部条件限制。
- 并发运行时，插件本地安装测试曾因 pnpm 遍历到服务测试随后删除的临时 WAL 路径失败；保留 plugin-tests-concurrent-failure.log。完整服务测试结束后串行重跑插件套件，最终结果以上条及 plugin-tests.log 为准。发行工件使用冻结目录，未从含临时 Bank 的活动源码目录直接打包；本地 file: 安装与并发测试的目录竞争仍是已知限制。
- T3：复用原淘汰策略，有界计划、重核、软淘汰、历史及版本回滚；预演无 DB 写入。证据：上级 t3-discard-rehearsal.json、轮次与淘汰测试。
- T4：158 条 T1 查询的状态、排序、分数及评估字段逐题一致；场景只由显式输入启用，非法配置整段中性回退。证据：上级 t4-comparison.json。
- T5：README 和能力矩阵 89 小节、874 行保守清单及重点人工复核已核对。相关代码定位不等于每句能力已获实验证明；没有擅改能力措辞。
- T6：六组行为各至少五例，另有配置反例；反馈冻结和无证据激活的临时副本变异均确实使守卫变红。证据：上级 mutation-receipt.json。

## 隔离发布链

实际构建 wheel 和 npm tgz，安装至独立 venv；核对导入来自 site-packages，核对源码/资源与工件一致。npm 从冻结的发行目录打包，排除测试 Bank、运行 token 与 venv。工件 SHA256 见 release-manifest.json；依赖实际锁定在 runtime-requirements.lock，离线 wheelhouse 保留。

真实 HTTP 验证厨房 top-1 与 brief、预算耗尽零值及不可用契约。发行 tgz 在实际 DSH ToolRuntime 中注册并执行 memory_retrieve；Workspace 实际 BFF 路由接同一隔离节点，合法上下文通过，缺失上下文拒绝。此处验证宿主工具运行时集成，未运行模型驱动的完整 DSH 对话。

初始无 dispatcher 的检索测试节点 health=PENDING，与后台任务未执行一致，不拿它冒充健康通过。随后备份、恢复到独立目录、启用 worker，健康明确为 OK、outbox_pending=0，原 ID/brief 与授权仍保持。无效路径启动退出码 1，恢复正常配置后重启与检索通过。已独立检查本轮日志内 {len(ports)} 个隔离端口均关闭；核对 {len(manifest)} 个源码文件，最终有 {len(eol_changes)} 个文件出现 LF→CRLF 变化，逐字节对照发行包确认仅换行不同，业务内容一致。原始及当前摘要保留在 release-manifest.json，未覆盖原始源码快照，也未回写这些文件。

运行目录：{receipt['work']}。只含合成测试数据。回执：release-receipt.json；日志和 JUnit 保留，不用开发阶段失败记录替代最终结果。

## 结论边界与后续

隔离发布验收可以关闭。本结论不包含正式切换、持续运行效果、任意 schema 降级或 T2 语义效果。T1 原有旧事实及未存信息两组代理误率仍各 10/10；本轮要求保持基线，没有通过改题或改阈值消除它们。后续质量改善需单独立项并以该基准比较。

若推进生产，应使用此工件摘要及依赖锁，在明确生产目标和备份/恢复窗口后单独执行切换。当前不设置 ready_for_production=true，也不将 T5 中部分支持的能力改写成完成。
'''
(OUT / '发布验收报告.md').write_text(report, encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
