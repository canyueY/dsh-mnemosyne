# -*- coding: utf-8 -*-
"""Production-scale backup gate on a copy. Does not write the live database."""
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

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_guard import LIVE_PATH, file_identity, sha256_file, volume_free_bytes
from test_cbcc_m2a762_production import _run

SOURCE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A77\copies\20261115T074702Z\memory.backup.db")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A771")
VHD = Path(r"C:\Users\Public\Mnemosyne-M2A771\disk-test.vhdx")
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


def _live() -> dict:
    ident = file_identity(LIVE_PATH)
    conn = sqlite3.connect(LIVE_PATH.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        has_037 = conn.execute(
            "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
        ).fetchone()[0]
    finally:
        conn.close()
    wal = Path(str(LIVE_PATH) + "-wal")
    return {
        "size": ident["size"],
        "file_index": ident["file_index"],
        "volume_serial": ident["volume_serial"],
        "has_037": int(has_037),
        "wal_size": wal.stat().st_size if wal.is_file() else 0,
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


def _diskpart(script: str) -> subprocess.CompletedProcess:
    VHD.parent.mkdir(parents=True, exist_ok=True)
    path = VHD.parent / "diskpart.txt"
    path.write_text(script, encoding="ascii")
    return subprocess.run(["diskpart", "/s", str(path)], capture_output=True, text=True)


def _vhd() -> dict:
    letters = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "(Get-PSDrive -PSProvider FileSystem).Name"],
        capture_output=True, text=True,
    ).stdout.split()
    letter = next(item for item in "RSTUVWXYZ" if item not in letters)
    if VHD.exists():
        VHD.unlink()
    created = _diskpart(
        f'create vdisk file="{VHD}" maximum=64 type=fixed\r\n'
        f'select vdisk file="{VHD}"\r\nattach vdisk\r\ncreate partition primary\r\n'
        f"format fs=ntfs quick label=M2A771\r\nassign letter={letter}\r\n"
    )
    mount = Path(f"{letter}:\\")
    result = {"diskpart_exit": created.returncode, "letter": letter, "tested": False}
    try:
        if created.returncode != 0 or not mount.exists():
            result["status"] = "NOT TESTED"
            result["detail"] = (created.stdout + created.stderr)[-800:]
            return result
        base = OUT / "vhd-seed"
        base.mkdir(parents=True, exist_ok=True)
        backup = base / "backup.db"
        from cognitive_memory.storage.backup_integrity_gate import enforce_backup_gate
        from cognitive_memory.storage.production_037 import sqlite_handle_identity
        from test_cbcc_m2a762_production import _freeze_backup, _permit, _seed
        seed = base / "shaped.db"
        _seed(seed, rows=2)
        conn = sqlite3.connect(seed)
        conn.execute("CREATE TABLE filler(id INTEGER PRIMARY KEY, body BLOB)")
        conn.executemany("INSERT INTO filler(body) VALUES (?)", [(b"x" * 200_000,) for _ in range(40)])
        conn.commit()
        conn.close()
        _freeze_backup(seed, backup)
        permit, _approval = _permit(seed, backup)
        filler = mount / "filler.bin"
        with filler.open("wb") as handle:
            remaining = volume_free_bytes(filler) - 200_000
            while remaining > 0:
                chunk = min(remaining, 1_048_576)
                handle.write(b"\0" * chunk)
                remaining -= chunk
        try:
            enforce_backup_gate(
                target=seed,
                backup=backup,
                expected_sha256=permit["backup_sha256"],
                expected_digest=permit["backup_digest"],
                backup_identity=permit["backup_identity"],
                identify_open=sqlite_handle_identity,
                restore_parent=mount,
            )
            result["status"] = "FAILED_OPEN"
        except IsolatedMigrationError as exc:
            result["status"] = str(exc)
            result["tested"] = str(exc) == "insufficient_space"
        result["ledger_exists"] = (base / "ledger.db").exists()
        return result
    finally:
        detached = _diskpart(f'select vdisk file="{VHD}"\r\ndetach vdisk\r\n')
        result["detach_exit"] = detached.returncode
        if VHD.exists():
            VHD.unlink()
        result["vhd_removed"] = not VHD.exists()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    report = {
        "git_head": _git(["rev-parse", "HEAD"]),
        "git_branch": _git(["rev-parse", "--abbrev-ref", "HEAD"]),
        "live_before": _live(),
        "live_sha256": _sha(LIVE_PATH),
    }
    folder = OUT / "copies" / _stamp()
    folder.mkdir(parents=True)
    backup = folder / "memory.backup.db"
    target = folder / "indexed.db"
    report["source_sha256"] = _sha(SOURCE)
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
    rolled = _run(target, backup, folder / "rollback.jsonl", operation="ROLLBACK_037", ledger_path=folder / "ledger.db")
    report["rollback_state"] = rolled["permit_state"]
    report["rollback_seconds"] = rolled["backup_gate"]["timings"]
    report["legacy_after_rollback"] = {
        "has_037": _legacy(target)["has_037"],
        "has_index": _legacy(target)["has_index"],
        "counts": _legacy(target)["counts"],
        "cursor": _legacy(target)["cursor"],
    }
    report["vhd"] = _vhd()
    report["live_after"] = _live()
    report["live_sha_after"] = _sha(LIVE_PATH)
    report["live_unchanged"] = report["live_before"] == report["live_after"] and report["live_sha256"] == report["live_sha_after"]
    report["copy_folder"] = str(folder)
    destination = OUT / "rehearsal-result.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
