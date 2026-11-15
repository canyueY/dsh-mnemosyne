# -*- coding: utf-8 -*-
"""712 trust rehearsal on a copy. New rehearsal keys. Does not open the live database."""
from __future__ import annotations

import hashlib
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
sys.path.insert(0, str(SERVICE / "src"))
sys.path.insert(0, str(SERVICE / "tests" / "unit"))

from cognitive_memory.storage.admitted_037 import APPLY_DIFF, PRODUCTION_TRUST_REGISTRY, REHEARSAL_PURPOSE, ROLLBACK_DIFF
from cognitive_memory.storage.credential_custody import delete_seed, load_seed, store_seed
from cognitive_memory.storage.governed_037 import execute_governed_037
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_guard import LIVE_PATH
from cognitive_memory.storage.trust_registry import load_registry, register_anchor, rotate_anchor, set_lifecycle
from test_cbcc_m2a711_trust import _anchor
from test_cbcc_m2a762_production import HEAD, _now, _permit

SOURCE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A77\copies\20261115T074702Z\memory.backup.db")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A712")
APPROVER = "m2a712-approver"
PERMIT = "m2a712-permit"


def _sign_module():
    spec = importlib.util.spec_from_file_location("sign_037_governed", SERVICE / "scripts" / "sign_037_governed.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main


def _sha(path: Path) -> str:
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


def _expect(db, operation, execution, registry, folder, code) -> str:
    before = db.stat().st_size
    try:
        execute_governed_037(
            db, operation, execution, registry_path=registry, observed_commit=HEAD,
            audit_path=folder / "reject.jsonl", ledger_path=folder / "reject-ledger.db",
        )
    except IsolatedMigrationError as exc:
        got = str(exc)
    else:
        raise SystemExit("authorization was accepted")
    if got != code or db.stat().st_size != before:
        raise SystemExit(f"{code} returned {got}")
    return got


def _sign(sign_main, registry, permit, folder, approval_id, diff, target) -> tuple[dict, dict]:
    body = folder / f"{approval_id}-body.json"
    diff_path = folder / f"{approval_id}-diff.json"
    body.write_text(json.dumps(permit), encoding="utf-8")
    diff_path.write_text(json.dumps(diff), encoding="utf-8")
    out = folder / approval_id
    sign_main([
        "--registry", str(registry), "--permit", str(body), "--out-dir", str(out),
        "--approver-anchor", APPROVER, "--executor-anchor", PERMIT, "--approval-id", approval_id,
        "--purpose", REHEARSAL_PURPOSE, "--authorized-at", _now(), "--valid-from", _now(-1),
        "--valid-until", _now(2), "--target-path", str(target.resolve()), "--expected-diff", str(diff_path),
    ])
    return (
        json.loads((out / "operation-approval.json").read_text(encoding="utf-8")),
        json.loads((out / "execution-permit.json").read_text(encoding="utf-8")),
    )


def main() -> None:
    if SOURCE.resolve() == LIVE_PATH.resolve():
        raise SystemExit("source is the live database")
    OUT.mkdir(parents=True, exist_ok=True)
    folder = OUT / "copies" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    approver = Ed25519PrivateKey.generate()
    executor = Ed25519PrivateKey.generate()
    seeds = {
        APPROVER: approver.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()),
        PERMIT: executor.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()),
    }
    started = time.perf_counter()
    try:
        for name, seed in seeds.items():
            store_seed(REHEARSAL_PURPOSE, name, 1, seed)
        if load_seed(REHEARSAL_PURPOSE, APPROVER, 1) != seeds[APPROVER]:
            raise SystemExit("credential roundtrip failed")
        registry = folder / "registry.json"
        register_anchor(registry, _anchor(APPROVER, approver, "operation_approver"), mode="Personal")
        register_anchor(registry, _anchor(PERMIT, executor, "execution_permit"), mode="Personal")
        source_before = _sha(SOURCE)
        backup = folder / "memory.backup.db"
        target = folder / "indexed.db"
        _copy(SOURCE, backup)
        _copy(SOURCE, target)
        sign_main = _sign_module()
        permit, _ignored = _permit(target, backup, operation="APPLY_037")
        operation, execution = _sign(sign_main, registry, permit, folder, "apply", APPLY_DIFF, target)
        results = {}
        before = target.stat().st_size
        try:
            execute_governed_037(
                target, operation, execution, registry_path=registry, observed_commit="0" * 40,
                audit_path=folder / "commit.jsonl", ledger_path=folder / "commit-ledger.db",
            )
        except IsolatedMigrationError as exc:
            results["wrong_commit"] = str(exc)
        if results["wrong_commit"] != "git_commit_mismatch" or target.stat().st_size != before:
            raise SystemExit("wrong commit was not rejected")
        set_lifecycle(registry, APPROVER, 1, "SUSPENDED")
        results["suspended"] = _expect(target, operation, execution, registry, folder, "trust_anchor_suspended")
        set_lifecycle(registry, APPROVER, 1, "ACTIVE")
        side = folder / "side-registry.json"
        side.write_bytes(registry.read_bytes())
        Path(str(side) + ".seal").write_text(Path(str(registry) + ".seal").read_text(encoding="ascii"), encoding="ascii")
        snapshot = side.read_bytes()
        snapshot_seal = Path(str(side) + ".seal").read_text(encoding="ascii")
        set_lifecycle(side, APPROVER, 1, "REVOKED")
        results["revoked"] = _expect(target, operation, execution, side, folder, "trust_anchor_revoked")
        try:
            load_registry(side)
            results["revoked_registry_still_readable"] = True
        except IsolatedMigrationError as exc:
            results["revoked_registry_still_readable"] = str(exc)
        side.write_bytes(snapshot)
        Path(str(side) + ".seal").write_text(snapshot_seal, encoding="ascii")
        try:
            load_registry(side)
            results["restored_old_registry"] = "accepted"
        except IsolatedMigrationError as exc:
            results["restored_old_registry"] = str(exc)
        rotated = folder / "rotated.json"
        rotated.write_bytes(registry.read_bytes())
        Path(str(rotated) + ".seal").write_text(Path(str(registry) + ".seal").read_text(encoding="ascii"), encoding="ascii")
        rotate_anchor(rotated, APPROVER, _anchor(APPROVER, Ed25519PrivateKey.generate(), "operation_approver"))
        results["old_revision"] = _expect(target, operation, execution, rotated, folder, "anchor_revision_mismatch")
        rotated.write_bytes(b"replaced")
        try:
            load_registry(rotated)
            results["registry_replaced"] = "accepted"
        except IsolatedMigrationError as exc:
            results["registry_replaced"] = str(exc)
        delete_seed(REHEARSAL_PURPOSE, APPROVER, 1)
        try:
            load_seed(REHEARSAL_PURPOSE, APPROVER, 1)
            results["credential_missing"] = "present"
        except IsolatedMigrationError as exc:
            results["credential_missing"] = str(exc)
        store_seed(REHEARSAL_PURPOSE, APPROVER, 1, seeds[APPROVER])
        applied = execute_governed_037(
            target, operation, execution, registry_path=registry, observed_commit=HEAD,
            audit_path=folder / "apply.jsonl", ledger_path=folder / "ledger.db",
        )
        results["apply"] = applied["permit_state"]
        results["repeat_apply"] = _expect(target, operation, execution, registry, folder, "identity_mismatch")
        rolled_permit, _ignored = _permit(target, backup, operation="ROLLBACK_037")
        roll_operation, roll_execution = _sign(sign_main, registry, rolled_permit, folder, "rollback", ROLLBACK_DIFF, target)
        rolled = execute_governed_037(
            target, roll_operation, roll_execution, registry_path=registry, observed_commit=HEAD,
            audit_path=folder / "rollback.jsonl", ledger_path=folder / "ledger.db",
        )
        results["rollback"] = rolled["permit_state"]
        results["repeat_rollback"] = _expect(target, roll_operation, roll_execution, registry, folder, "identity_mismatch")
        report = {
            "live_sqlite_opened": False,
            "live_path_accessed": False,
            "production_registry_exists": PRODUCTION_TRUST_REGISTRY.exists(),
            "production_keys_created": False,
            "source_unchanged": _sha(SOURCE) == source_before,
            "results": results,
            "seconds": round(time.perf_counter() - started, 3),
            "copy_folder": str(folder),
            "source_sha256": source_before,
        }
        destination = OUT / "rehearsal-result.json"
        destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(destination)
    finally:
        delete_seed(REHEARSAL_PURPOSE, APPROVER, 1)
        delete_seed(REHEARSAL_PURPOSE, PERMIT, 1)


if __name__ == "__main__":
    main()
