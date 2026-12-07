"""Exercise offline build, migration, host cutover and rollback using synthetic Banks."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import argparse
import hmac
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys

from cognitive_memory.release import delivery
from cognitive_memory.storage import migrations


def grant(plan, work, operation, root, key):
    clock = datetime.now(timezone.utc)
    body = {
        "binding": delivery.status(plan, work)[operation + "_binding"],
        "approval_ref": "synthetic-isolation-approval",
        "valid_from": clock.isoformat(),
        "expires_at": (clock + timedelta(minutes=10)).isoformat(),
    }
    path = root / (operation + "-approval.json")
    delivery._atomic(path, {"approval": body, "signature": hmac.new(
        key.read_bytes(), delivery._encode(body), "sha256").hexdigest()})
    return path


def make_bank(source, edition):
    db_path = source / "data" / "memory.db"
    db_path.parent.mkdir(parents=True)
    all_migrations = migrations.MIGRATIONS
    try:
        migrations.MIGRATIONS = [row for row in all_migrations if int(row[0][:3]) <= edition]
        with closing(sqlite3.connect(db_path)) as conn:
            migrations.apply_migrations(conn)
            conn.execute("""INSERT INTO memories(id,type,status,content,created_at,updated_at)
                            VALUES('sample','episodic','candidate','isolated mnemonic','2020-01-01','2020-01-02')""")
            conn.execute("""INSERT INTO observations(id,source_kind,content,occurred_at,created_at)
                            VALUES('observed','synthetic','fixture','2019-12-31','2020-01-01')""")
            conn.execute("""INSERT INTO memory_evidence(memory_id,observation_id,relation,created_at)
                            VALUES('sample','observed','supports','2020-01-03')""")
            conn.execute("""INSERT INTO agent_grants(id,agent_id,token_hash,permissions_json,banks_json,created_at,updated_at)
                            VALUES('fixture','synthetic-agent','fixture-hash','["memory.read"]','["personal"]',
                                   '2020-01-01','2020-01-02')""")
            conn.execute("""INSERT INTO memories_fts(memory_id,content,type,status)
                            VALUES('sample','isolated mnemonic','episodic','candidate')""")
            conn.commit()
    finally:
        migrations.MIGRATIONS = all_migrations
    (source / "node-config.json").write_text('{"fixture":true}', encoding="utf-8")
    return db_path


def authority_receipt(db_path):
    queries = {
        "objects_and_time": """SELECT id,content,status,created_at,updated_at FROM memories WHERE id='sample'""",
        "references": """SELECT e.memory_id,o.id,o.occurred_at,e.relation FROM memory_evidence e JOIN observations o
                         ON o.id=e.observation_id WHERE e.memory_id='sample'""",
        "permissions": """SELECT agent_id,permissions_json,banks_json,expires_at,revoked_at FROM agent_grants
                          WHERE id='fixture'""",
        "search_index": """SELECT memory_id FROM memories_fts WHERE memories_fts MATCH 'mnemonic'""",
    }
    with closing(delivery._ro(db_path)) as conn:
        results = {name: conn.execute(query).fetchall() for name, query in queries.items()}
    if any(not rows for rows in results.values()):
        raise RuntimeError("missing authority or index fixture")
    return results


def launch_host(repo, pointer):
    script = """
import { pathToFileURL } from 'node:url';
const { MemoryProcessHost } = await import(pathToFileURL(process.argv[1]));
const host = new MemoryProcessHost({ releasePointer: process.argv[2] });
try {
  const info = await host.start();
  const headers = { 'X-Memory-Token': info.token };
  const res = await fetch(info.baseUrl + '/api/v1/health', { headers });
  const health = await res.json();
  const rejected = await fetch(info.baseUrl + '/api/v1/events/peer', {
    method: 'POST', headers, body: '{}'
  });
  if (!res.ok || health.startup_read_only !== true || rejected.status !== 403) {
    throw new Error('managed host read-only check failed: ' + res.status + '/' + rejected.status);
  }
  console.log(JSON.stringify({ health: res.status, write_denial: rejected.status }));
} finally {
  host.stop();
}
"""
    node = shutil.which("node")
    if not node:
        raise RuntimeError("node unavailable")
    return json.loads(subprocess.check_output(
        [node, "--input-type=module", "-e", script, str(repo / "src/memory-process.js"), str(pointer)],
        encoding="utf-8", timeout=45,
    ))


def exercise(repo, root, bundle, lock, wheelhouse, commit, edition):
    root.mkdir()
    source, workspace = root / "bank", root / "managed"
    workspace.mkdir()
    db = make_bank(source, edition)
    original_hash = delivery._sha(db)
    original_authority = authority_receipt(db)
    pointer = workspace / "current.json"
    baseline = {"format": "wp11.pointer.v1", "bank_root": str(source), "mode": "read_only",
                "python": sys.executable}
    delivery._atomic(pointer, baseline)
    wheel = next(bundle.glob("*.whl"))
    plan = {
        "source": str(source), "workspace": str(workspace), "pointer": str(pointer),
        "wheel": str(wheel), "wheel_sha256": delivery._sha(wheel), "dependency_lock": str(lock),
        "dependency_lock_sha256": delivery._sha(lock), "git_sha": commit, "api_version": "v1+peer/2",
        "profile": "isolated_read_only", "source_schema": delivery.inspect_bank(source)["schema"],
        "target_schema": sorted(mid for mid, _ in migrations.MIGRATIONS),
        "schema_sha256": delivery._digest(migrations.MIGRATIONS), "min_free_bytes": 500_000_000,
        "wheelhouse": str(wheelhouse),
        "compatibility": {
            "new_reads_old": {"status": "supported", "evidence": "backup_restore_then_exact_schema_migration"},
            "old_reads_new": {"status": "reject", "evidence": "baseline_pointer_never_opens_candidate_bank"},
            "old_client_new_server": {"status": "supported", "evidence": "existing_v1_health_contract_only"},
            "new_client_old_server": {"status": "reject", "evidence": "peer_endpoint_requires_peer_aware_server"},
        },
    }
    delivery._atomic(root / "manifest.json", plan)
    staged = delivery.stage(plan)
    work = staged["workspace"]
    assert delivery._read(pointer) == baseline
    assert delivery._sha(db) == original_hash
    key = root / "approval.key"
    key.write_bytes(secrets.token_bytes(32))
    approval = grant(plan, work, "promote", root, key)
    assert delivery.switch(plan, work, approval, key)["phase"] == "committed"
    active_db = Path(delivery._read(pointer)["bank_root"]) / "data" / "memory.db"
    assert authority_receipt(active_db) == original_authority
    managed = launch_host(repo, pointer)
    approval = grant(plan, work, "rollback", root, key)
    assert delivery.switch(plan, work, approval, key, rollback=True)["phase"] == "committed"
    assert delivery._read(pointer) == baseline
    assert delivery._sha(db) == original_hash
    assert delivery.inspect_bank(source) == staged["source"]
    assert authority_receipt(db) == original_authority
    return {
        "edition": edition, "migration": staged["installed_receipt"]["applied"], "bank_sha256": original_hash,
        "stage_unchanged": True, "managed_host": managed, "rollback_bytes_and_logical_equal": True,
        "preserved_authority_checks": sorted(original_authority),
        "journal": delivery.status(plan, work)["journal"], "compatibility": plan["compatibility"],
        "stage_receipt": str(Path(work) / "stage.json"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new isolated directory")
    parser.add_argument("wheelhouse", type=Path)
    parser.add_argument("hash_lock", type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    output = args.output.resolve()
    delivery._distinct(repo, output)
    output.mkdir()
    os.environ["DSH_HOME"] = str(output / "dsh-home")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    bundle = output / "artifacts"
    lock = args.hash_lock.resolve(strict=True)
    built = delivery.build({"checkout": str(repo), "output": str(bundle),
                            "git_sha": commit, "dependency_lock": str(lock)})
    results = [exercise(repo, output / str(edition), bundle, lock, args.wheelhouse.resolve(), commit, edition)
               for edition in (39, 40)]
    delivery._atomic(output / "acceptance.json", {"build": built, "banks": results})
    print(json.dumps(results, ensure_ascii=False))


if __name__ == "__main__":
    main()
