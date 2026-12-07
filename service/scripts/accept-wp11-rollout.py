"""Rehearse phased release recovery using generated SQLite Banks and a historical wheel."""
from contextlib import closing
from hashlib import shake_256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import perf_counter
import argparse
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys

from cognitive_memory.identity.grants import hash_token
from cognitive_memory.release import delivery, rollout
from cognitive_memory.storage.migrations import MIGRATIONS

BANKS = ("personal", "projects", "knowledge", "shared")
STAMP = "2026-01-03T00:00:00Z"
SCRIPTS = Path(__file__).resolve().parent
SPEC = spec_from_file_location("wp11_fixture", SCRIPTS / "accept-wp11-isolated.py")
fixture = module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)


def populate(source, count, agents, media_mib):
    db = fixture.make_bank(source, 39)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("DELETE FROM agent_grants WHERE id='fixture'")
        conn.executemany(
            """INSERT INTO memory_banks(id,name,created_at,updated_at) VALUES(?,?,?,?)""",
            [(bank, bank, STAMP, STAMP) for bank in BANKS],
        )
        for name, token in agents.items():
            permissions = ["memory.read", "memory.write"]
            conn.execute(
                """INSERT INTO agent_grants(id,agent_id,token_hash,permissions_json,banks_json,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,?)""",
                ("fixture-" + name, name, hash_token(token), json.dumps(permissions),
                 json.dumps(["personal"]), STAMP, STAMP),
            )
        for offset in range(0, count, 1000):
            rows = []
            for i in range(offset, min(offset + 1000, count)):
                bank = BANKS[i % len(BANKS)]
                content = "wp11row" + str(i) + " " + shake_256(str(i).encode()).hexdigest(350)
                rows.append((f"fixture-{i}", bank, f"evidence-{i}", content))
            conn.executemany(
                """INSERT INTO observations(id,source_kind,content,occurred_at,created_at)
                   VALUES(?,'synthetic',?,?,?)""", [(obs, content, STAMP, STAMP) for _, _, obs, content in rows],
            )
            conn.executemany(
                """INSERT INTO memories(id,type,status,bank_id,content,created_at,updated_at,source_ids_json)
                   VALUES(?,'episodic','candidate',?,?,?,?,?)""",
                [(ref, bank, content, STAMP, STAMP, json.dumps([obs])) for ref, bank, obs, content in rows],
            )
            conn.executemany(
                """INSERT INTO memory_evidence(memory_id,observation_id,relation,created_at)
                   VALUES(?,?,'supports',?)""", [(ref, obs, STAMP) for ref, _, obs, _ in rows],
            )
            conn.executemany(
                """INSERT INTO memories_fts(memory_id,content,type,status) VALUES(?,?,'episodic','candidate')""",
                [(ref, content) for ref, _, _, content in rows],
            )
        conn.execute("""INSERT INTO memory_versions(memory_id,version,snapshot_json,created_at)
                        SELECT id,version,json_object('id',id,'version',version,'content',content),created_at
                        FROM memories WHERE id='fixture-1'""")
    media = source / "data/media"
    media.mkdir()
    for i in range(media_mib):
        (media / f"fixture-{i}.bin").write_bytes(shake_256(f"media {i}".encode()).digest(1024 * 1024))
    return db


def measure(fn, *args, **kwargs):
    start = perf_counter()
    value = fn(*args, **kwargs)
    return value, round((perf_counter() - start) * 1000, 3)


def expect_gate(code, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except delivery.Gate as error:
        if error.code == code:
            return str(error)
        raise
    raise AssertionError(f"expected gate {code}")


def probe(mode, pointer, config, other=None):
    cmd = [shutil.which("node"), str(SCRIPTS / "accept-wp11-rollout.mjs"), mode, str(pointer)]
    if other:
        cmd.append(str(other))
    return json.loads(subprocess.check_output(cmd, input=json.dumps(config), encoding="utf8", timeout=60))


def verify_ledger(path, expected, event_id=None):
    with closing(delivery._ro(path)) as conn:
        old = conn.execute("""SELECT count(*) FROM memories
                              WHERE id GLOB 'fixture-[0-9]*'""").fetchone()[0]
        links = conn.execute("""SELECT count(*) FROM memory_evidence WHERE memory_id GLOB 'fixture-[0-9]*'
                                AND observation_id GLOB 'evidence-[0-9]*'""").fetchone()[0]
        assert old == links == expected
        new = conn.execute("""SELECT id,content FROM memories WHERE content IN ('wp11new words','wp11late words')
                              ORDER BY content""").fetchall()
        revised = conn.execute("SELECT version,content FROM memories WHERE id='fixture-1'").fetchone()
        event = conn.execute("SELECT count(*) FROM events WHERE event_id=?", (event_id,)).fetchone()[0]
        counts = {"memories": conn.execute("SELECT count(*) FROM memories").fetchone()[0],
                  "banks": conn.execute("SELECT count(DISTINCT bank_id) FROM memories").fetchone()[0],
                  "grants": conn.execute("SELECT count(*) FROM agent_grants").fetchone()[0],
                  "fts_rows": conn.execute("SELECT count(*) FROM memories_fts").fetchone()[0],
                  "observations": conn.execute("SELECT count(*) FROM observations").fetchone()[0]}
        versions = conn.execute("SELECT version,snapshot_json FROM memory_versions WHERE memory_id='fixture-1'").fetchall()
        return counts, dict(new), revised, event, versions


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("output", type=Path)
    args.add_argument("wheelhouse", type=Path)
    args.add_argument("hash_lock", type=Path)
    args.add_argument("baseline_python", type=Path, help="isolated Python with the historical 039 wheel")
    args.add_argument("--rows", type=int, default=30_000)
    args.add_argument("--media-mib", type=int, default=16)
    arguments = args.parse_args()
    if arguments.rows < 32 or arguments.media_mib < 0:
        args.error("at least 32 rows and nonnegative media")
    repo = SCRIPTS.parents[1]
    root = arguments.output.resolve()
    delivery._distinct(repo, root)
    root.mkdir()
    os.environ["DSH_HOME"] = str(root / "dsh-home")
    workspace = root / "managed"
    workspace.mkdir()
    source, lock = root / "baseline", arguments.hash_lock.resolve(strict=True)
    agent_tokens = {key: secrets.token_urlsafe(24) for key in ("pilot", "reader")}
    db, populate_ms = measure(populate, source, arguments.rows, agent_tokens, arguments.media_mib)
    db_hash = delivery._sha(db)
    old_counts, _, old_version, _, _ = verify_ledger(db, arguments.rows)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    built, build_ms = measure(delivery.build, {
        "checkout": str(repo), "output": str(root / "artifacts"), "git_sha": sha, "dependency_lock": str(lock),
    })
    wheel = next((root / "artifacts").glob("*.whl"))
    pointer = workspace / "active.json"
    baseline = {"format": "wp11.pointer.v1", "bank_root": str(source), "mode": "read_only",
                "python": str(arguments.baseline_python.resolve(strict=True))}
    delivery._atomic(pointer, baseline)
    approved_budgets = {"backup_ms": 120_000, "restore_ms": 120_000}
    plan = {
        "source": str(source), "workspace": str(workspace), "pointer": str(pointer),
        "wheel": str(wheel), "wheel_sha256": delivery._sha(wheel), "dependency_lock": str(lock),
        "dependency_lock_sha256": delivery._sha(lock), "git_sha": sha, "api_version": "v1+peer/2",
        "profile": "isolated_phased_rollout", "source_schema": delivery.inspect_bank(source)["schema"],
        "target_schema": sorted(mid for mid, _ in MIGRATIONS), "schema_sha256": delivery._digest(MIGRATIONS),
        "wheelhouse": str(arguments.wheelhouse.resolve(strict=True)), "min_free_bytes": 700_000_000,
        "compatibility": {key: {"status": state, "evidence": "prior_isolated_compatibility_and_this_mirror"}
                          for key, state in zip(delivery.DIRECTIONS, ("supported", "reject", "supported", "reject"))},
        "rollout": {"canary_grants": ["fixture-pilot"], **approved_budgets},
    }
    delivery._atomic(root / "manifest.json", plan)
    staged, stage_ms = measure(delivery.stage, plan)
    work = Path(staged["workspace"])
    restore, restore_ms = measure(delivery.restore, plan, work, root / "baseline-restored")
    assert restore_ms <= approved_budgets["restore_ms"]
    assert verify_ledger(root / "baseline-restored/data/memory.db", arguments.rows)[0] == old_counts
    key = root / "approval.key"
    key.write_bytes(secrets.token_bytes(32))

    def approve(action):
        return fixture.grant(plan, work, action, root, key)

    def advance(action):
        return measure(rollout.advance, plan, work, action, approve(action), key)

    skip_gate = expect_gate(60, delivery.switch, plan, work, approve("promote"), key)
    assert "canary_binding" not in delivery.status(plan, work)
    mirror, mirror_ms = advance("mirror")
    assert delivery._read(pointer) == baseline
    query_indexes = [min(arguments.rows - 1, i * arguments.rows // 32) for i in range(32)]
    # Ensure every logical bank and the row chosen for versioned update are represented.
    query_indexes = sorted(set(query_indexes) | {1, 2, 3})
    config = {"nodeToken": secrets.token_urlsafe(24), "agents": agent_tokens, "updateId": "fixture-1",
              "queries": [{"query": f"wp11row{i}", "banks": [BANKS[i % len(BANKS)]], "limit": 3}
                          for i in query_indexes]}
    baseline_probe = probe("baseline", pointer, config)
    restored_pointer = root / "restored.json"
    delivery._atomic(restored_pointer, {**baseline, "bank_root": str(root / "baseline-restored")})
    recovered, restored_host_ms = measure(probe, "baseline", restored_pointer, config)
    assert recovered["results"] == baseline_probe["results"]
    assert restore_ms + restored_host_ms <= approved_budgets["restore_ms"]
    mirror_path = Path(mirror["mirror_pointer"])
    mirror_probe = probe("mirror", mirror_path, config)
    matches = sum(a == b for a, b in zip(baseline_probe["results"], mirror_probe["results"]))
    rollout.record_check(plan, work, "mirror", {
        "queries": len(config["queries"]), "matches": matches, "write_denied": mirror_probe["write_denied"],
    })
    _, canary_ms = advance("canary")
    assert "cutover_binding" not in delivery.status(plan, work)
    canary = probe("canary", pointer, config, mirror_path)
    rollout.record_check(plan, work, "canary", canary)
    _, cutover_ms = advance("cutover")
    cutover = probe("cutover", pointer, config)
    direct_gate = expect_gate(70, delivery.switch, plan, work, approve("rollback"), key, rollback=True)
    first_export = rollout.export(plan, work)
    old_approval = approve("export_rollback")
    late = probe("late", pointer, config)
    stale_gate = expect_gate(70, rollout.advance, plan, work, "export_rollback", old_approval, key)
    rollback_started = perf_counter()
    exported = rollout.export(plan, work)
    assert exported["package"] != first_export["package"]
    _, rollback_ms = advance("export_rollback")
    assert delivery._sha(db) == db_hash
    assert delivery._read(pointer) == baseline
    reverted = probe("baseline", pointer, config)
    rollback_observed_ms = round((perf_counter() - rollback_started) * 1000, 3)
    assert reverted["results"] == baseline_probe["results"]
    assert rollback_observed_ms <= approved_budgets["restore_ms"]
    package = work / exported["package"]
    candidate = work / "candidate"
    preserved = verify_ledger(package / "data/memory.db", arguments.rows, canary["event_id"])
    assert preserved == verify_ledger(candidate / "data/memory.db", arguments.rows, canary["event_id"])
    counts, new, revised, event, versions = preserved
    assert new == {cutover["memory_id"]: "wp11new words", late["memory_id"]: "wp11late words"}
    assert revised == (2, "wp11amended revision") and old_version[0] == 1
    previous_content = [(version, json.loads(snapshot)["content"]) for version, snapshot in versions]
    assert event == 1 and previous_content == [(1, old_version[1]), (2, "wp11amended revision")]
    assert verify_ledger(db, arguments.rows)[0] == old_counts
    receipt = {
        "build": built, "source_rows": old_counts, "export_rows": counts, "media_mib": arguments.media_mib,
        "source_db_bytes": db.stat().st_size,
        "backup_bytes": sum((work / "backup" / name).stat().st_size for name in staged["backup"]),
        "source_sha256_before_after": db_hash, "mirror_queries": len(config["queries"]), "mirror_matches": matches,
        "canary": canary, "cutover": cutover, "late": late,
        "prior_memory_version_preserved": True, "candidate_equals_export": True,
        "approved_budgets_ms": approved_budgets, "package": str(package),
        "export_receipt": str(work / (exported["package"] + ".json")),
        "refusals": {"skipped_tiers": skip_gate, "direct_rollback": direct_gate, "stale_export": stale_gate},
        "timing_ms": {
            "populate": populate_ms, "build": build_ms, "stage_total": stage_ms, **staged["timing_ms"],
            "restore_package": restore_ms, "restored_package_host_and_probe": restored_host_ms,
            "restore_to_validated_service": round(restore_ms + restored_host_ms, 3),
            "mirror_pointer_and_validation": mirror_ms,
            "baseline_ready": baseline_probe["ready_ms"], "mirror_ready": mirror_probe["ready_ms"],
            "canary_switch_and_validation": canary_ms, "canary_ready": canary["ready_ms"],
            "cutover_and_validation": cutover_ms, "cutover_ready": cutover["ready_ms"],
            "export": exported["elapsed_ms"], "export_rollback_and_validation": rollback_ms,
            "export_to_validated_baseline_service": rollback_observed_ms,
        },
    }
    delivery._atomic(root / "acceptance.json", receipt)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
