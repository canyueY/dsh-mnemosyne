# -*- coding: utf-8 -*-
"""Read-only production inventory plus copy rehearsal. Never writes the live database."""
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
from cognitive_memory.storage.production_change_review import (
    backup_gate,
    create_verified_backup,
    measure_space,
    restore_copy,
)
from cognitive_memory.storage.production_guard import (
    LIVE_PATH,
    file_identity,
    sha256_file,
    volume_free_bytes,
)
from test_cbcc_m2a762_production import _run

OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A77")
VHD = Path(r"C:\Users\Public\Mnemosyne-M2A77\disk-test.vhdx")
LEGACY_SRC = Path(r"C:\Users\残月Y\AppData\Local\Temp\m1r2a-final\service\src")
PROBE = Path(__file__).with_name("m2a77_legacy_probe.py")
PYTHON = Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe")
FROZEN_FILES = [
    "service/src/cognitive_memory/storage/production_037.py",
    "service/src/cognitive_memory/storage/production_authorization.py",
    "service/src/cognitive_memory/storage/production_guard.py",
    "service/src/cognitive_memory/storage/isolated_037.py",
    "service/src/cognitive_memory/storage/permit_ledger.py",
    "service/scripts/apply_037_production.py",
]


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _git(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(SERVICE.parent), capture_output=True, text=True)


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _inventory(path: Path) -> dict:
    ident = file_identity(path)
    wal = Path(str(path) + "-wal")
    shm = Path(str(path) + "-shm")
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        migrations = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        has_037 = conn.execute(
            "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
        ).fetchone()[0]
        has_index = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
        ).fetchone()[0]
        sync = int(conn.execute("PRAGMA synchronous").fetchone()[0])
        journal = str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower()
    finally:
        conn.close()
    return {
        "path": str(path),
        "volume_serial": ident["volume_serial"],
        "file_index": ident["file_index"],
        "size": ident["size"],
        "links": ident["links"],
        "attributes": ident["attributes"],
        "wal_size": wal.stat().st_size if wal.is_file() else 0,
        "shm_size": shm.stat().st_size if shm.is_file() else 0,
        "volume_free": volume_free_bytes(path),
        "migrations_tail": migrations[-5:],
        "migration_count": len(migrations),
        "has_037": int(has_037),
        "has_index": int(has_index),
        "synchronous": sync,
        "journal_mode": journal,
    }


def _legacy(path: Path) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(LEGACY_SRC)
    env["M2A77_DB"] = str(path)
    proc = subprocess.run(
        [str(PYTHON), str(PROBE)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        return {"error": proc.stderr[-2000:], "returncode": proc.returncode}
    return json.loads(proc.stdout)


def _processes() -> list[dict]:
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*Mnemosyne Memory Bank*' } | Select-Object ProcessId, Name | ConvertTo-Json -Compress"],
        capture_output=True,
        text=True,
        check=False,
    )
    text = proc.stdout.strip()
    if not text:
        return []
    loaded = json.loads(text)
    rows = loaded if isinstance(loaded, list) else [loaded]
    return [{"pid": int(row["ProcessId"]), "name": row["Name"]} for row in rows]


def _free_letter() -> str:
    used = set()
    proc = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-PSDrive -PSProvider FileSystem | ForEach-Object Name"], capture_output=True, text=True)
    used.update(line.strip().upper() for line in proc.stdout.splitlines() if line.strip())
    for letter in "RSTUVWXYZ":
        if letter not in used:
            return letter
    raise RuntimeError("no free drive letter")


def _diskpart(script: str) -> subprocess.CompletedProcess:
    path = VHD.parent / "diskpart.txt"
    path.write_text(script, encoding="ascii")
    return subprocess.run(["diskpart", "/s", str(path)], capture_output=True, text=True)


def _backup_volume_exhaustion() -> dict:
    letter = _free_letter()
    VHD.parent.mkdir(parents=True, exist_ok=True)
    if VHD.exists():
        VHD.unlink()
    created = _diskpart(
        f'create vdisk file="{VHD}" maximum=64 type=fixed\r\n'
        f'select vdisk file="{VHD}"\r\n'
        "attach vdisk\r\n"
        "create partition primary\r\n"
        "format fs=ntfs quick label=M2A77\r\n"
        f"assign letter={letter}\r\n"
    )
    result = {"letter": letter, "diskpart_exit": created.returncode, "tested": False}
    mount = Path(f"{letter}:\\")
    try:
        if created.returncode != 0 or not mount.exists():
            result["status"] = "NOT TESTED"
            result["detail"] = (created.stdout + created.stderr)[-1500:]
            return result
        source = OUT / "vhd-source.db"
        source.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(source)
        conn.execute("CREATE TABLE payload(id INTEGER PRIMARY KEY, body BLOB)")
        blob = b"x" * 200_000
        conn.executemany("INSERT INTO payload(body) VALUES (?)", [(blob,) for _ in range(40)])
        conn.commit()
        conn.close()
        filler = mount / "filler.bin"
        with filler.open("wb") as handle:
            remaining = volume_free_bytes(filler) - 262_144
            while remaining > 0:
                chunk = min(remaining, 1_048_576)
                handle.write(b"\0" * chunk)
                remaining -= chunk
        try:
            create_verified_backup(source, mount / "backup.db")
            result["status"] = "FAILED_OPEN"
            result["detail"] = "backup unexpectedly succeeded"
        except IsolatedMigrationError as exc:
            result["status"] = str(exc)
            result["tested"] = str(exc) == "insufficient_space"
        result["ledger_exists"] = (OUT / "vhd-ledger.db").exists()
        return result
    finally:
        detached = _diskpart(f'select vdisk file="{VHD}"\r\ndetach vdisk\r\n')
        result["detach_exit"] = detached.returncode
        if VHD.exists():
            VHD.unlink()
        result["vhd_removed"] = not VHD.exists()
        result["mount_removed"] = not mount.exists()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    report: dict = {"started": _stamp()}
    report["git_head"] = _git(["rev-parse", "HEAD"]).stdout.strip()
    report["git_branch"] = _git(["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    frozen = _git(["diff", "--exit-code", "cf8e5e751428176223ad0dac7d049efa06977b1b", "--", *FROZEN_FILES])
    report["frozen_executor_unchanged"] = frozen.returncode == 0
    report["executor_sha256"] = {
        name: _hash(SERVICE.parent / name) for name in FROZEN_FILES
    }
    import sqlite3 as sqlite_mod
    import cryptography
    report["sqlite"] = sqlite_mod.sqlite_version
    report["cryptography"] = cryptography.__version__
    report["legacy_head"] = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=r"C:\Users\残月Y\AppData\Local\Temp\m1r2a-final",
        capture_output=True, text=True,
    ).stdout.strip()
    before = _inventory(LIVE_PATH)
    report["live_before"] = before
    report["live_sha256"] = sha256_file(LIVE_PATH)
    report["processes_before"] = _processes()
    stamp = _stamp()
    folder = OUT / "copies" / stamp
    folder.mkdir(parents=True)
    report["space_before_backup"] = measure_space(
        LIVE_PATH, folder, database_bytes=before["size"], backup_bytes=before["size"],
    )
    backup = folder / "memory.backup.db"
    restored = folder / "restored.db"
    indexed = folder / "indexed.db"
    started = time.perf_counter()
    try:
        created = create_verified_backup(LIVE_PATH, backup)
        report["backup_seconds"] = round(time.perf_counter() - started, 3)
        report["backup"] = {key: created[key] for key in ("sha256", "integrity", "quick_check", "counts")}
        space = measure_space(
            LIVE_PATH, backup.parent,
            database_bytes=before["size"], backup_bytes=backup.stat().st_size,
        )
        report["space"] = space
        restore_started = time.perf_counter()
        restored_info = restore_copy(backup, restored)
        report["restore_seconds"] = round(time.perf_counter() - restore_started, 3)
        report["restore_matches_backup"] = restored_info["counts"] == created["counts"]
        report["legacy_before_index"] = _legacy(restored)
        restore_copy(restored, indexed)
        apply_started = time.perf_counter()
        applied = _run(indexed, backup, folder / "apply.jsonl", ledger_path=folder / "ledger.db")
        report["apply_seconds"] = round(time.perf_counter() - apply_started, 3)
        report["apply"] = applied
        report["legacy_after_index"] = _legacy(indexed)
        rolled = _run(
            indexed, backup, folder / "rollback.jsonl",
            operation="ROLLBACK_037", ledger_path=folder / "ledger.db",
        )
        report["rollback"] = rolled
        report["legacy_after_rollback"] = _legacy(indexed)
        report["copy_folder"] = str(folder)
    except Exception as exc:
        report["copy_error"] = type(exc).__name__ + ":" + str(exc)
    report["vhd"] = _backup_volume_exhaustion()
    after = _inventory(LIVE_PATH)
    report["live_after"] = {
        "size": after["size"],
        "wal_size": after["wal_size"],
        "shm_size": after["shm_size"],
        "has_037": after["has_037"],
        "file_index": after["file_index"],
    }
    report["live_unchanged"] = (
        after["size"] == before["size"]
        and after["file_index"] == before["file_index"]
        and after["has_037"] == 0
        and sha256_file(LIVE_PATH) == report["live_sha256"]
    )
    report["finished"] = _stamp()
    destination = OUT / "review-result.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
