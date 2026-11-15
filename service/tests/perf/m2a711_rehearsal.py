# -*- coding: utf-8 -*-
"""Governed 037 rehearsal on a copy. Does not open the live database."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat

SERVICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE))
sys.path.insert(0, str(SERVICE / "src"))
sys.path.insert(0, str(SERVICE / "tests" / "unit"))

from cognitive_memory.storage.admitted_037 import APPLY_DIFF, PRODUCTION_PURPOSE, PRODUCTION_TRUST_REGISTRY, REHEARSAL_PURPOSE, ROLLBACK_DIFF
from cognitive_memory.storage.credential_custody import delete_seed, load_seed, store_seed
from cognitive_memory.storage.governed_037 import execute_governed_037
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import recover_production_037
from cognitive_memory.storage.production_guard import LIVE_PATH
from cognitive_memory.storage.trust_registry import register_anchor, set_lifecycle
_spec = importlib.util.spec_from_file_location("sign_037_governed", SERVICE / "scripts" / "sign_037_governed.py")
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
sign_main = _module.main
from test_cbcc_m2a711_trust import _anchor
from test_cbcc_m2a762_production import HEAD, _now, _permit, _seed

SOURCE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A77\copies\20261115T074702Z\memory.backup.db")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A711")
TABLES = ("events", "claims", "evidences", "memory_banks", "tms_beliefs", "outbox", "inbox")


def _sha(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _copy(source: Path, dest: Path) -> None:
    src = sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
            dst.execute("PRAGMA synchronous=FULL")
            dst.execute("PRAGMA journal_mode=WAL").fetchone()
            dst.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            dst.commit()
        finally:
            dst.close()
    finally:
        src.close()


def _counts(path: Path) -> dict:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        found = {}
        for table in TABLES:
            found[table] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        found["integrity"] = conn.execute("PRAGMA integrity_check").fetchone()[0]
        found["index"] = int(conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
        ).fetchone()[0])
        found["migration"] = int(conn.execute(
            "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
        ).fetchone()[0])
        return found
    finally:
        conn.close()


def _expect(db, operation, execution, registry, folder, code, commit=HEAD) -> str:
    before = db.stat().st_size
    try:
        execute_governed_037(
            db, operation, execution, registry_path=registry, observed_commit=commit,
            audit_path=folder / "reject.jsonl", ledger_path=folder / "reject-ledger.db",
        )
    except IsolatedMigrationError as exc:
        got = str(exc)
    else:
        raise SystemExit("authorization was accepted")
    if got != code or db.stat().st_size != before:
        raise SystemExit(f"{code} returned {got}")
    return got


def _sign(folder, permit, approval_id, diff_name, diff) -> tuple[dict, dict]:
    permit_path = folder / f"{approval_id}-permit.json"
    diff_path = folder / diff_name
    permit_path.write_text(json.dumps(permit), encoding="utf-8")
    diff_path.write_text(json.dumps(diff), encoding="utf-8")
    out = folder / approval_id
    sign_main([
        "--registry", str(folder / "registry.json"),
        "--permit", str(permit_path),
        "--out-dir", str(out),
        "--approver-anchor", "approver",
        "--executor-anchor", "executor",
        "--approval-id", approval_id,
        "--purpose", REHEARSAL_PURPOSE,
        "--authorized-at", _now(),
        "--valid-from", _now(-1),
        "--valid-until", _now(2),
        "--target-path", str(permit_path.parent.parent / "indexed.db"),
    ])
    # target path is corrected by the caller when the database is not indexed.db
    return json.loads((out / "operation-approval.json").read_text(encoding="utf-8")), json.loads((out / "execution-permit.json").read_text(encoding="utf-8"))


def main() -> None:
    if Path(SOURCE).resolve() == LIVE_PATH.resolve():
        raise SystemExit("source is the live database")
    OUT.mkdir(parents=True, exist_ok=True)
    folder = OUT / "copies" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    registry = folder / "registry.json"
    approver = Ed25519PrivateKey.generate()
    executor = Ed25519PrivateKey.generate()
    seeds = {
        "approver": approver.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()),
        "executor": executor.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()),
    }
    started = time.perf_counter()
    try:
        for name, seed in seeds.items():
            store_seed(REHEARSAL_PURPOSE, name, 1, seed)
        if load_seed(REHEARSAL_PURPOSE, "approver", 1) != seeds["approver"]:
            raise SystemExit("credential roundtrip failed")
        register_anchor(registry, _anchor("approver", approver, "operation_approver"), mode="Personal")
        register_anchor(registry, _anchor("executor", executor, "execution_permit"), mode="Personal")
        source_before = _sha(SOURCE)
        backup = folder / "memory.backup.db"
        target = folder / "indexed.db"
        _copy(SOURCE, backup)
        _copy(SOURCE, target)
        before_counts = _counts(target)
        permit, _ignored = _permit(target, backup, operation="APPLY_037")
        diff_path = folder / "apply-diff.json"
        diff_path.write_text(json.dumps(APPLY_DIFF), encoding="utf-8")
        permit_path = folder / "apply-permit-body.json"
        permit_path.write_text(json.dumps(permit), encoding="utf-8")
        sign_main([
            "--registry", str(registry), "--permit", str(permit_path), "--out-dir", str(folder / "apply"),
            "--approver-anchor", "approver", "--executor-anchor", "executor", "--approval-id", "apply-rehearsal",
            "--purpose", REHEARSAL_PURPOSE, "--authorized-at", _now(), "--valid-from", _now(-1),
            "--valid-until", _now(2), "--target-path", str(target.resolve()), "--expected-diff", str(diff_path),
        ])
        operation = json.loads((folder / "apply" / "operation-approval.json").read_text(encoding="utf-8"))
        execution = json.loads((folder / "apply" / "execution-permit.json").read_text(encoding="utf-8"))
        results = {}
        changed = json.loads(json.dumps(operation))
        changed["body"]["git_commit"] = "f" * 40
        results["modified_approval"] = _expect(target, changed, execution, registry, folder, "signature_rejected")
        results["wrong_commit"] = _expect(target, operation, execution, registry, folder, "git_commit_mismatch", commit="0" * 40)
        set_lifecycle(registry, "approver", 1, "REVOKED")
        results["revoked"] = _expect(target, operation, execution, registry, folder, "trust_anchor_revoked")
        set_lifecycle(registry, "approver", 1, "ACTIVE")
        past = json.loads(json.dumps(permit))
        past["maintenance_window"] = {"not_before": _now(-5), "not_after": _now(-4)}
        past_path = folder / "past-permit.json"
        past_path.write_text(json.dumps(past), encoding="utf-8")
        sign_main([
            "--registry", str(registry), "--permit", str(past_path), "--out-dir", str(folder / "past"),
            "--approver-anchor", "approver", "--executor-anchor", "executor", "--approval-id", "past-window",
            "--purpose", REHEARSAL_PURPOSE, "--authorized-at", _now(), "--valid-from", _now(-1),
            "--valid-until", _now(2), "--target-path", str(target.resolve()), "--expected-diff", str(diff_path),
        ])
        results["outside_window"] = _expect(
            target,
            json.loads((folder / "past" / "operation-approval.json").read_text(encoding="utf-8")),
            json.loads((folder / "past" / "execution-permit.json").read_text(encoding="utf-8")),
            registry, folder, "outside_maintenance_window",
        )
        original_size = target.stat().st_size
        with target.open("ab") as handle:
            handle.write(b"\x00")
        results["identity_changed"] = _expect(target, operation, execution, registry, folder, "identity_mismatch")
        with target.open("r+b") as handle:
            handle.truncate(original_size)
        wrong = json.loads(json.dumps(permit))
        wrong["backup_sha256"] = "a" * 64
        wrong_path = folder / "wrong-backup.json"
        wrong_path.write_text(json.dumps(wrong), encoding="utf-8")
        sign_main([
            "--registry", str(registry), "--permit", str(wrong_path), "--out-dir", str(folder / "wrong-backup"),
            "--approver-anchor", "approver", "--executor-anchor", "executor", "--approval-id", "wrong-backup",
            "--purpose", REHEARSAL_PURPOSE, "--authorized-at", _now(), "--valid-from", _now(-1),
            "--valid-until", _now(2), "--target-path", str(target.resolve()), "--expected-diff", str(diff_path),
        ])
        results["backup_mismatch"] = _expect(
            target,
            json.loads((folder / "wrong-backup" / "operation-approval.json").read_text(encoding="utf-8")),
            json.loads((folder / "wrong-backup" / "execution-permit.json").read_text(encoding="utf-8")),
            registry, folder, "backup_sha256_mismatch",
        )
        other = folder / "other-purpose.json"
        register_anchor(other, _anchor("approver", approver, "operation_approver", purpose=PRODUCTION_PURPOSE), mode="Personal")
        register_anchor(other, _anchor("executor", executor, "execution_permit", purpose=PRODUCTION_PURPOSE), mode="Personal")
        results["wrong_purpose"] = _expect(target, operation, execution, other, folder, "trust_anchor_not_admitted")
        applied = execute_governed_037(
            target, operation, execution, registry_path=registry, observed_commit=HEAD,
            audit_path=folder / "apply.jsonl", ledger_path=folder / "ledger.db",
        )
        results["apply"] = applied["permit_state"]
        results["repeat_apply"] = _expect(target, operation, execution, registry, folder, "identity_mismatch")
        rolled_permit, _ignored = _permit(target, backup, operation="ROLLBACK_037")
        roll_diff = folder / "rollback-diff.json"
        roll_diff.write_text(json.dumps(ROLLBACK_DIFF), encoding="utf-8")
        roll_body = folder / "rollback-permit-body.json"
        roll_body.write_text(json.dumps(rolled_permit), encoding="utf-8")
        sign_main([
            "--registry", str(registry), "--permit", str(roll_body), "--out-dir", str(folder / "rollback"),
            "--approver-anchor", "approver", "--executor-anchor", "executor", "--approval-id", "rollback-rehearsal",
            "--purpose", REHEARSAL_PURPOSE, "--authorized-at", _now(), "--valid-from", _now(-1),
            "--valid-until", _now(2), "--target-path", str(target.resolve()), "--expected-diff", str(roll_diff),
        ])
        rolled = execute_governed_037(
            target,
            json.loads((folder / "rollback" / "operation-approval.json").read_text(encoding="utf-8")),
            json.loads((folder / "rollback" / "execution-permit.json").read_text(encoding="utf-8")),
            registry_path=registry, observed_commit=HEAD,
            audit_path=folder / "rollback.jsonl", ledger_path=folder / "ledger.db",
        )
        results["rollback"] = rolled["permit_state"]
        results["repeat_rollback"] = _expect(
            target,
            json.loads((folder / "rollback" / "operation-approval.json").read_text(encoding="utf-8")),
            json.loads((folder / "rollback" / "execution-permit.json").read_text(encoding="utf-8")),
            registry, folder, "identity_mismatch",
        )
        after = _counts(target)
        small = folder / "small.db"
        small_backup = folder / "small-backup.db"
        _seed(small, rows=2)
        from test_cbcc_m2a762_production import _freeze_backup
        _freeze_backup(small, small_backup)
        small_permit, _ignored = _permit(small, small_backup)
        small_diff = folder / "small-diff.json"
        small_diff.write_text(json.dumps(APPLY_DIFF), encoding="utf-8")
        small_body = folder / "small-permit.json"
        small_body.write_text(json.dumps(small_permit), encoding="utf-8")
        sign_main([
            "--registry", str(registry), "--permit", str(small_body), "--out-dir", str(folder / "small"),
            "--approver-anchor", "approver", "--executor-anchor", "executor", "--approval-id", "small-unknown",
            "--purpose", REHEARSAL_PURPOSE, "--authorized-at", _now(), "--valid-from", _now(-1),
            "--valid-until", _now(2), "--target-path", str(small.resolve()), "--expected-diff", str(small_diff),
        ])
        saved = small.read_bytes()

        def corrupt() -> None:
            small.write_bytes(b"not a database")

        try:
            execute_governed_037(
                small,
                json.loads((folder / "small" / "operation-approval.json").read_text(encoding="utf-8")),
                json.loads((folder / "small" / "execution-permit.json").read_text(encoding="utf-8")),
                registry_path=registry, observed_commit=HEAD,
                audit_path=folder / "small-audit.jsonl", ledger_path=folder / "small-ledger.db", after_claim=corrupt,
            )
        except Exception:
            pass
        try:
            recover_production_037(small, folder / "small-ledger.db", small_permit["permit_id"], folder / "small-recover.jsonl")
            unknown = "accepted"
        except IsolatedMigrationError as exc:
            unknown = str(exc)
        small.write_bytes(saved)
        recovered = recover_production_037(small, folder / "small-ledger.db", small_permit["permit_id"], folder / "small-recover.jsonl")
        results["commit_unknown"] = unknown
        results["commit_unknown_replay"] = recovered["state"]
        results["commit_unknown_executed"] = recovered["executed"]
        report = {
            "live_sqlite_opened": False,
            "live_path_accessed": False,
            "production_registry_exists": PRODUCTION_TRUST_REGISTRY.exists(),
            "source_unchanged": _sha(SOURCE) == source_before,
            "results": results,
            "before": before_counts,
            "after_rollback": after,
            "counts_match": {key: before_counts[key] == after[key] for key in before_counts},
            "seconds": round(time.perf_counter() - started, 3),
            "copy_folder": str(folder),
            "source_sha256": source_before,
        }
        destination = OUT / "rehearsal-result.json"
        destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(destination)
    finally:
        delete_seed(REHEARSAL_PURPOSE, "approver", 1)
        delete_seed(REHEARSAL_PURPOSE, "executor", 1)


if __name__ == "__main__":
    main()
