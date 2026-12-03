"""Release commands for a temporary bank.

preflight, build, stage, and rollback stay inside the given directory.
promote records a receipt and refuses the live Memory Bank.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from pathlib import Path

LIVE_BANK = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank")


def _refuse_live(bank: Path) -> None:
    bank = bank.resolve()
    live = LIVE_BANK.resolve()
    if bank == live or live in bank.parents or bank in live.parents:
        raise SystemExit("live bank refused")


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def preflight(target: dict) -> dict:
    bank = Path(target["bank_root"])
    _refuse_live(bank)
    bank.mkdir(parents=True, exist_ok=True)
    wheel = Path(target["wheel"])
    if not wheel.is_file():
        raise SystemExit("wheel missing")
    return {
        "ok": True,
        "command": "preflight",
        "bank_root": str(bank),
        "wheel_sha256": _sha(wheel),
        "live_bank": False,
    }


def build(target: dict) -> dict:
    receipt = preflight(target)
    receipt["command"] = "build"
    return receipt


def stage(target: dict) -> dict:
    receipt = preflight(target)
    bank = Path(target["bank_root"])
    data = bank / "data"
    data.mkdir(parents=True, exist_ok=True)
    db_path = data / "memory.db"
    if not db_path.exists():
        with sqlite3.connect(db_path) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS stage_marker(id TEXT PRIMARY KEY)")
            conn.execute("INSERT OR IGNORE INTO stage_marker(id) VALUES ('stage')")
    backup = bank / "stage-backup.db"
    source = sqlite3.connect(db_path)
    dest = sqlite3.connect(backup)
    try:
        source.backup(dest)
    finally:
        dest.close()
        source.close()
    receipt.update(command="stage", backup=str(backup), backup_sha256=_sha(backup))
    (bank / "stage-receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return receipt


def promote(target: dict) -> dict:
    _refuse_live(Path(target["bank_root"]))
    if not target.get("authorization_ref"):
        raise SystemExit("authorization_ref required")
    receipt = stage(target)
    receipt["command"] = "promote"
    receipt["promoted_live"] = False
    return receipt


def rollback(target: dict) -> dict:
    bank = Path(target["bank_root"])
    _refuse_live(bank)
    backup = bank / "stage-backup.db"
    db_path = bank / "data" / "memory.db"
    if not backup.is_file():
        raise SystemExit("stage backup missing")
    shutil.copy2(backup, db_path)
    return {"ok": True, "command": "rollback", "restored": str(db_path), "live_bank": False}
