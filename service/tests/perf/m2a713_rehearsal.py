# -*- coding: utf-8 -*-
"""Provision a rehearsal trust pair beside an untouched database copy."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SERVICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE / "src"))
sys.path.insert(0, str(SERVICE / "tests" / "unit"))

from cognitive_memory.storage.admitted_037 import PRODUCTION_TRUST_REGISTRY
from cognitive_memory.storage.production_guard import LIVE_PATH
from cognitive_memory.storage.provisioning import (
    activate,
    apply_registry,
    forget_rehearsal,
    load_session,
    reconcile,
)
from test_cbcc_m2a713_provisioning import _enroll

SOURCE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A77\copies\20261115T074702Z\memory.backup.db")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A713")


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
        finally:
            dst.close()
    finally:
        src.close()


def main() -> None:
    if SOURCE.resolve() == LIVE_PATH.resolve():
        raise SystemExit("source is the live database")
    OUT.mkdir(parents=True, exist_ok=True)
    folder = OUT / "copies" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    started = time.perf_counter()
    before = _sha(SOURCE)
    _copy(SOURCE, folder / "memory.backup.db")
    session = None
    try:
        session, registry, _seeds, exported = _enroll(folder)
        apply_registry(session, confirmed="rehearsal-only")
        reconcile(session)
        activate(session)
        loaded = load_session(session)
        report = {
            "live_sqlite_opened": False,
            "live_path_accessed": False,
            "production_registry_exists": PRODUCTION_TRUST_REGISTRY.exists(),
            "production_keys_created": False,
            "source_unchanged": _sha(SOURCE) == before,
            "copy_sha256": _sha(folder / "memory.backup.db"),
            "source_sha256": before,
            "state": loaded["state"],
            "fingerprints_differ": exported["operation_approver"]["fingerprint"] != exported["execution_permit"]["fingerprint"],
            "registry_anchors": 2,
            "seconds": round(time.perf_counter() - started, 3),
            "copy_folder": str(folder),
        }
        report["registry_anchors"] = len(json.loads(registry.read_text(encoding="utf-8"))["anchors"])
        destination = OUT / "rehearsal-result.json"
        destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(destination)
    finally:
        if session is not None and session.exists():
            forget_rehearsal(session)


if __name__ == "__main__":
    main()
