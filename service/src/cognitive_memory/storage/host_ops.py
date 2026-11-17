# -*- coding: utf-8 -*-
"""Read-only operations for a development trust root.

Mutating recovery requires confirm=True. This module refuses the production
trust directory and does not open the production database.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from cognitive_memory.storage.checkpoint_store import CheckpointStore
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.single_host import SingleHost


def refuse_production_root(root: Path) -> Path:
    path = Path(root)
    text = str(path).lower()
    if "mnemosyne memory bank" in text or "037-production-anchors" in text:
        raise IsolatedMigrationError("production_path_refused", committed=False)
    if not path.is_dir():
        raise IsolatedMigrationError("trust_root_missing", committed=False)
    return path


def _host(root: Path) -> SingleHost:
    return SingleHost(refuse_production_root(root))


def status_report(root: Path) -> dict:
    host = _host(root)
    report = host.diagnose()
    report["command"] = "status"
    report["readonly"] = True
    return report


def doctor_report(root: Path) -> dict:
    host = _host(root)
    report = host.diagnose()
    probe = host.root / "doctor-probe.tmp"
    writable = False
    try:
        probe.write_text("probe", encoding="utf-8")
        writable = probe.read_text(encoding="utf-8") == "probe"
    except OSError:
        writable = False
    finally:
        if probe.exists():
            probe.unlink()
    audit_path = host.root / "audit.jsonl"
    abnormal = False
    if audit_path.is_file():
        abnormal = "audit_failed" in audit_path.read_text(encoding="utf-8")
    report.update({
        "command": "doctor",
        "readonly": True,
        "writable": writable,
        "abnormal_audit": abnormal,
        "permission_note": "writable_probe_is_not_an_admin_boundary",
        "key_available": report["key_status"] == "development",
    })
    return report


def verify_report(root: Path) -> dict:
    host = _host(root)
    report = host.diagnose()
    decision = host.client.decision()
    report.update({
        "command": "verify",
        "readonly": True,
        "decision": decision.as_dict(),
        "local_verified_allowed": host.client.decide("status").allowed,
        "freshness_allowed": host.client.decide("high_risk").allowed,
        "high_assurance_allowed": host.client.decide("high_assurance").allowed,
    })
    return report


def audit_report(root: Path) -> dict:
    path = refuse_production_root(root) / "audit.jsonl"
    rows = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return {"command": "audit", "readonly": True, "count": len(rows), "rows": rows}


def recovery_status(root: Path) -> dict:
    host = _host(root)
    report = host.diagnose()
    report["command"] = "recovery-status"
    report["readonly"] = True
    return report


def checkpoint_inspect(root: Path) -> dict:
    path = refuse_production_root(root)
    store = CheckpointStore(path / "publisher")
    try:
        rows = store.entries()
        damaged = False
    except json.JSONDecodeError:
        rows = []
        damaged = True
    forks = []
    try:
        forks = store.forks()
    except json.JSONDecodeError:
        damaged = True
    return {
        "command": "checkpoint-inspect",
        "readonly": True,
        "damaged": damaged,
        "count": len(rows),
        "forks": len(forks),
        "head_revision": None if not rows or damaged else rows[-1]["checkpoint"].get("authority_revision"),
    }


def recover(root: Path, *, confirm: bool) -> dict:
    host = _host(root)
    preview = host.diagnose()
    preview["command"] = "recover"
    preview["confirm"] = confirm
    if preview["recovery_class"] != "automatic":
        preview["applied"] = False
        preview["reason"] = "not_automatic"
        return preview
    if not confirm:
        preview["applied"] = False
        preview["reason"] = "preview"
        return preview
    before = {
        "revision": preview["revision"],
        "revocations": list(preview["revocations"]),
    }
    status = host.start()
    after = host.diagnose()
    host.audit.record(
        actor="owner-1",
        action="recover",
        before=before,
        after={"revision": after["revision"], "revocations": after["revocations"], "status": status},
        key_id=after.get("authority_id", ""),
        result=status,
        reason="authorized_recovery",
    )
    after.update({"command": "recover", "confirm": True, "applied": True, "status": status})
    return after


def command(name: str, root: Path, *, confirm: bool = False) -> dict:
    if name == "status":
        return status_report(root)
    if name == "doctor":
        return doctor_report(root)
    if name == "verify":
        return verify_report(root)
    if name == "audit":
        return audit_report(root)
    if name == "recovery-status":
        return recovery_status(root)
    if name == "checkpoint-inspect":
        return checkpoint_inspect(root)
    if name == "recover":
        return recover(root, confirm=confirm)
    raise IsolatedMigrationError("command_unknown", committed=False)


def main(argv: list[str]) -> dict:
    if len(argv) < 3:
        raise IsolatedMigrationError("command_unknown", committed=False)
    confirm = "--confirm" in argv
    return command(argv[1], Path(argv[2]), confirm=confirm)
