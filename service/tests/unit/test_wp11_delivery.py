from contextlib import closing
from datetime import datetime, timedelta, timezone
import hmac
import sqlite3
import sys

import pytest

from cognitive_memory.release import delivery
from cognitive_memory.storage import migrations


@pytest.fixture
def sandbox(tmp_path):
    return tmp_path


def release(root, edition, monkeypatch):
    source, workspace = root / "bank", root / "release"
    (source / "data").mkdir(parents=True)
    workspace.mkdir()
    database = source / "data" / "memory.db"
    migrations_snapshot = list(migrations.MIGRATIONS)
    with monkeypatch.context() as scoped, closing(sqlite3.connect(database)) as conn:
        scoped.setattr(migrations, "MIGRATIONS", [row for row in migrations_snapshot if int(row[0][:3]) <= edition])
        migrations.apply_migrations(conn)
        conn.execute("INSERT INTO memories(id,type,status,content,created_at,updated_at) VALUES('memo','episodic','candidate','legacy memory','2020','2020')")
        conn.commit()
    (source / "data" / "source.png").write_bytes(b"fixture source")
    pointer = workspace / "current.json"
    previous = {"format": "wp11.pointer.v1", "bank_root": str(source), "mode": "read_only", "python": sys.executable}
    delivery._atomic(pointer, previous)
    wheel, lock = root / "fixture.whl", root / "lock.txt"
    wheel.write_bytes(b"unit fixture")
    lock.write_text("unit fixture", encoding="utf-8")
    source_schema = delivery.inspect_bank(source)["schema"]
    plan = {"source": str(source), "workspace": str(workspace), "pointer": str(pointer), "wheel": str(wheel),
            "wheel_sha256": delivery._sha(wheel), "dependency_lock": str(lock),
            "dependency_lock_sha256": delivery._sha(lock), "git_sha": "a" * 40, "api_version": "v1",
            "profile": "U4", "source_schema": source_schema, "target_schema": sorted(row[0] for row in migrations_snapshot),
            "schema_sha256": delivery._digest(migrations_snapshot), "min_free_bytes": 0,
            "compatibility": {direction: {"status": status, "evidence": "isolated_fixture"} for direction, status in zip(
                delivery.DIRECTIONS, ("supported", "reject", "supported", "adapter_required"))}}
    monkeypatch.setattr(delivery, "_migrate", lambda python, dest, plan: delivery.installed_verify(dest, plan["target_schema"]))
    return plan, previous, database


def approve(plan, stage, action, root):
    current = datetime.now(timezone.utc)
    binding = delivery.status(plan, stage)[action + "_binding"]
    body = {"binding": binding, "approval_ref": "sandbox-human-approval",
            "valid_from": (current - timedelta(minutes=1)).isoformat(), "expires_at": (current + timedelta(minutes=10)).isoformat()}
    key, approval = root / "local.key", root / "approval.json"
    key.write_bytes(b"X" * 32)
    delivery._atomic(approval, {"approval": body, "signature": hmac.digest(key.read_bytes(), delivery._encode(body), "sha256").hex()})
    return approval, key


@pytest.mark.parametrize("edition", [39, 40])
def test_isolated_stage_rollback_preserves_original_bytes_and_index(sandbox, monkeypatch, edition):
    plan, previous, db = release(sandbox, edition, monkeypatch)
    original = db.read_bytes()
    staged = delivery.stage(plan, install=lambda *_: sys.executable)
    work = staged["workspace"]
    state = delivery.status(plan, work)
    assert state["phase"] == "baseline"
    assert state["active"] == previous
    assert staged["installed_receipt"]["read_only_host"]
    assert any(mid.startswith("044_") for mid in staged["installed_receipt"]["applied"])
    assert (delivery.Path(work) / "candidate" / "data" / "source.png").read_bytes() == b"fixture source"
    approval, key = approve(plan, work, "promote", sandbox)
    assert delivery.switch(plan, work, approval, key)["phase"] == "committed"
    assert delivery.status(plan, work)["phase"] == "candidate"
    with pytest.raises(delivery.Gate, match="approval_invalid"):
        delivery.switch(plan, work, approval, key, rollback=True)
    approval, key = approve(plan, work, "rollback", sandbox)
    assert delivery.switch(plan, work, approval, key, rollback=True)["phase"] == "committed"
    assert delivery.status(plan, work)["phase"] == "baseline"
    assert db.read_bytes() == original
    assert delivery.inspect_bank(db.parents[1]) == staged["source"]
    assert delivery.status(plan, work)["journal"]["rollback"] == "committed_by_pointer"
    approval, key = approve(plan, work, "promote", sandbox)
    with pytest.raises(delivery.Gate, match="rolled_back_stage_requires_new_stage"):
        delivery.switch(plan, work, approval, key)
    db.parents[1].rename(sandbox / "unavailable-bank")
    restored = sandbox / "restored-bank"
    receipt = delivery.restore(plan, work, restored)
    assert receipt["phase"] == "restored" and receipt["files"] == staged["backup"]
    assert delivery.inspect_bank(restored) == staged["source"]
    with pytest.raises(delivery.Gate, match="restore_requires_new_directory"):
        delivery.restore(plan, work, restored)


def test_wal_snapshot_and_rollback_conflict(sandbox, monkeypatch):
    plan, _, db = release(sandbox, 40, monkeypatch)
    with closing(sqlite3.connect(db)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        writer.execute("UPDATE memories SET content='committed WAL content' WHERE id='memo'")
        writer.commit()
        assert db.with_name("memory.db-wal").stat().st_size > 0
        staged = delivery.stage(plan, install=lambda *_: sys.executable)
    work = staged["workspace"]
    with closing(sqlite3.connect(delivery.Path(work) / "backup" / "data" / "memory.db")) as restored:
        assert restored.execute("SELECT content FROM memories WHERE id='memo'").fetchone()[0] == "committed WAL content"
    approval, key = approve(plan, work, "promote", sandbox)
    delivery.switch(plan, work, approval, key)
    with sqlite3.connect(delivery.Path(work) / "candidate" / "data" / "memory.db") as target:
        target.execute("UPDATE memories SET content='new write' WHERE id='memo'")
    target.close()
    approval, key = approve(plan, work, "rollback", sandbox)
    with pytest.raises(delivery.Gate, match="bank_changed") as err:
        delivery.switch(plan, work, approval, key, rollback=True)
    assert err.value.code == 70 and delivery.status(plan, work)["phase"] == "candidate"


def test_missing_matrix_and_refused_forward_direction(sandbox, monkeypatch):
    plan, _, _ = release(sandbox, 40, monkeypatch)
    missing = dict(plan, compatibility={})
    with pytest.raises(delivery.Gate, match="four_way"):
        delivery.preflight(missing)
    plan["compatibility"]["old_client_new_server"]["status"] = "reject"
    staged = delivery.stage(plan, install=lambda *_: sys.executable)
    approval, key = approve(plan, staged["workspace"], "promote", sandbox)
    with pytest.raises(delivery.Gate, match="forward_compatibility") as error:
        delivery.switch(plan, staged["workspace"], approval, key)
    assert error.value.code == 10 and delivery.status(plan, staged["workspace"])["phase"] == "baseline"


def test_atomic_switch_unknown_commit_reconcile(sandbox, monkeypatch):
    plan, _, _ = release(sandbox, 40, monkeypatch)
    staged = delivery.stage(plan, install=lambda *_: sys.executable)
    work = staged["workspace"]
    approval, key = approve(plan, work, "promote", sandbox)
    original = delivery._atomic
    def crash(path, body):
        original(path, body)
        if path.name == "current.json":
            raise OSError("synthetic lost response")
    with monkeypatch.context() as patch:
        patch.setattr(delivery, "_atomic", crash)
        with pytest.raises(delivery.Gate, match="commit_unknown") as error:
            delivery.switch(plan, work, approval, key)
    assert error.value.code == 60
    assert delivery.status(plan, work)["journal"]["promote"] == "committed_by_pointer"
    with pytest.raises(delivery.Gate, match="reconcile_required"):
        delivery.switch(plan, work, approval, key)
    assert delivery.reconcile(plan, work)["journal"]["promote"] == "committed_by_pointer"
    assert delivery.switch(plan, work, approval, key)["phase"] == "already_applied"
