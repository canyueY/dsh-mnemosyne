# -*- coding: utf-8 -*-
"""Admitted 037 on an existing copy. Does not open the live database."""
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

from cognitive_memory.storage.production_guard import LIVE_PATH, file_identity
from test_cbcc_m2a710_admission import _run

SOURCE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A77\copies\20261115T074702Z\memory.backup.db")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A710")


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _meta(path: Path) -> dict:
    ident = file_identity(path)
    wal = Path(str(path) + "-wal")
    return {
        "size": ident["size"],
        "file_index": ident["file_index"],
        "volume_serial": ident["volume_serial"],
        "sha256": _sha(path),
        "wal_size": wal.stat().st_size if wal.is_file() else 0,
    }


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


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    folder = OUT / "copies" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    live_before = _meta(LIVE_PATH)
    source_before = _sha(SOURCE)
    backup = folder / "memory.backup.db"
    target = folder / "indexed.db"
    _copy(SOURCE, backup)
    _copy(SOURCE, target)
    started = time.perf_counter()
    applied = _run(target, backup, folder / "apply.jsonl", trust=folder / "trust.json")
    rolled = _run(target, backup, folder / "rollback.jsonl", operation="ROLLBACK_037", trust=folder / "rollback-trust.json")
    report = {
        "live_sqlite_opened": False,
        "apply_state": applied["permit_state"],
        "rollback_state": rolled["permit_state"],
        "apply_seconds": round(time.perf_counter() - started, 3),
        "source_unchanged": _sha(SOURCE) == source_before,
        "live_before": live_before,
        "live_after": _meta(LIVE_PATH),
        "copy_folder": str(folder),
    }
    report["live_file_unchanged"] = report["live_before"] == report["live_after"]
    destination = OUT / "rehearsal-result.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
