# -*- coding: utf-8 -*-
"""Copy rehearsal after the fault-injection hooks. Does not open the live database."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SERVICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE / "src"))
sys.path.insert(0, str(SERVICE / "tests" / "unit"))

from cognitive_memory.storage.production_change_review import (
    LIVE_PRODUCTION_MODE,
    PRODUCTION_EXECUTION_APPROVED,
)
from cognitive_memory.storage.production_guard import LIVE_PATH, file_identity, volume_free_bytes
from test_cbcc_m2a762_production import _run

SOURCE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A77\copies\20261115T074702Z\memory.backup.db")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A772")
LEGACY_SRC = Path(r"C:\Users\残月Y\AppData\Local\Temp\m1r2a-final\service\src")
PROBE = SERVICE / "tests" / "perf" / "m2a77_legacy_probe.py"
PYTHON = Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe")


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _git(args: list[str]) -> str:
    proc = subprocess.run(["git", *args], cwd=str(SERVICE.parent), capture_output=True, text=True)
    return proc.stdout.strip()


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _live_file() -> dict:
    """File identity only. This phase does not open the live database."""
    ident = file_identity(LIVE_PATH)
    wal = Path(str(LIVE_PATH) + "-wal")
    shm = Path(str(LIVE_PATH) + "-shm")
    return {
        "size": ident["size"],
        "file_index": ident["file_index"],
        "volume_serial": ident["volume_serial"],
        "wal_size": wal.stat().st_size if wal.is_file() else 0,
        "shm_exists": shm.is_file(),
        "free": volume_free_bytes(LIVE_PATH),
    }


def _legacy(path: Path) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(LEGACY_SRC)
    env["M2A77_DB"] = str(path)
    proc = subprocess.run([str(PYTHON), str(PROBE)], capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        return {"error": proc.stderr[-1500:], "returncode": proc.returncode}
    return json.loads(proc.stdout)


def _copy_db(source: Path, dest: Path) -> None:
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


def main() -> None:
    if not SOURCE.is_file():
        raise SystemExit("missing copy source")
    OUT.mkdir(parents=True, exist_ok=True)
    report = {
        "git_head": _git(["rev-parse", "HEAD"]),
        "git_branch": _git(["rev-parse", "--abbrev-ref", "HEAD"]),
        "live_mode": LIVE_PRODUCTION_MODE,
        "production_approved": PRODUCTION_EXECUTION_APPROVED,
        "live_sqlite_opened": False,
        "live_before": _live_file(),
        "live_sha256": _sha(LIVE_PATH),
    }
    folder = OUT / "copies" / _stamp()
    folder.mkdir(parents=True)
    backup = folder / "memory.backup.db"
    target = folder / "indexed.db"
    source_sha = _sha(SOURCE)
    report["source_sha256"] = source_sha
    _copy_db(SOURCE, backup)
    _copy_db(SOURCE, target)
    report["backup_sha256"] = _sha(backup)
    started = time.perf_counter()
    applied = _run(target, backup, folder / "apply.jsonl", ledger_path=folder / "ledger.db")
    report["apply_seconds"] = round(time.perf_counter() - started, 3)
    report["backup_gate"] = applied["backup_gate"]
    report["space"] = applied["space"]
    report["apply_state"] = applied["permit_state"]
    report["legacy_after_index"] = _legacy(target)
    rolled = _run(
        target, backup, folder / "rollback.jsonl",
        operation="ROLLBACK_037", ledger_path=folder / "ledger.db",
    )
    report["rollback_state"] = rolled["permit_state"]
    report["rollback_gate"] = rolled["backup_gate"]["timings"]
    legacy = _legacy(target)
    report["legacy_after_rollback"] = {
        "has_037": legacy.get("has_037"),
        "has_index": legacy.get("has_index"),
        "counts": legacy.get("counts"),
        "cursor": legacy.get("cursor"),
    }
    report["source_sha_after"] = _sha(SOURCE)
    report["source_unchanged"] = report["source_sha_after"] == source_sha
    report["live_after"] = _live_file()
    report["live_sha_after"] = _sha(LIVE_PATH)
    report["live_file_unchanged"] = (
        report["live_before"]["size"] == report["live_after"]["size"]
        and report["live_before"]["file_index"] == report["live_after"]["file_index"]
        and report["live_before"]["wal_size"] == report["live_after"]["wal_size"]
        and report["live_sha256"] == report["live_sha_after"]
    )
    report["copy_folder"] = str(folder)
    destination = OUT / "rehearsal-result.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
