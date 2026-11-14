# -*- coding: utf-8 -*-
"""Read-only M1-R2a precheck. Refuses the production database unless asked.

This script never runs checkpoint, vacuum, reindex, migration, or SQL writes.
The default path guard refuses the live Mnemosyne Memory Bank file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import sqlite3
import subprocess
import sys
from pathlib import Path

PRODUCTION_DB = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank\data\memory.db")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _port_open(port: int) -> bool:
    sock = socket.socket()
    sock.settimeout(0.3)
    try:
        return sock.connect_ex(("127.0.0.1", int(port))) == 0
    finally:
        sock.close()


def _listeners(needles: tuple[str, ...]) -> list[dict]:
    if os.name != "nt":
        return []
    command = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match 'python|node' } | "
        "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if not proc.stdout.strip():
        return []
    raw = json.loads(proc.stdout)
    rows = raw if isinstance(raw, list) else [raw]
    found = []
    for row in rows:
        line = str(row.get("CommandLine") or "")
        if any(needle.lower() in line.lower() for needle in needles):
            found.append({"pid": int(row.get("ProcessId") or 0), "name": row.get("Name"), "command": line[:240]})
    return found


def precheck(data_dir: Path, *, port: int, expect_commit: str, allow_production: bool) -> dict:
    root = data_dir.resolve()
    db = root / "data" / "memory.db"
    if db.resolve() == PRODUCTION_DB.resolve() and not allow_production:
        raise SystemExit("refusing production database; pass --allow-production-read only for an approved read")
    report: dict = {"data_dir": str(root), "db": str(db), "port_open": _port_open(port)}
    meta_path = root / "runtime" / "service.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        pid = int(meta.get("pid") or 0)
        report["service_json"] = {
            "pid": pid,
            "port": meta.get("port"),
            "pid_alive": _pid_alive(pid),
            "mtime": meta_path.stat().st_mtime,
        }
    else:
        report["service_json"] = None
    report["process_hits"] = _listeners(("cognitive_memory.main", "startup-intent", str(root)))
    if not db.is_file():
        report["ok"] = False
        report["error"] = "database_missing"
        return report
    item = db.stat()
    report["file"] = {
        "size": item.st_size,
        "mtime_ns": item.st_mtime_ns,
        "sha256": _sha256(db),
    }
    for suffix in ("-wal", "-shm"):
        side = Path(str(db) + suffix)
        report["file"][suffix] = (
            {"size": side.stat().st_size, "mtime_ns": side.stat().st_mtime_ns} if side.is_file() else None
        )
    conn = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only=ON")
        def one(sql: str):
            return conn.execute(sql).fetchone()[0]

        report["integrity_check"] = conn.execute("PRAGMA integrity_check").fetchone()[0]
        report["migrations"] = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        report["counts"] = {
            "banks": one("SELECT COUNT(*) FROM memory_banks"),
            "grants": one("SELECT COUNT(*) FROM agent_grants"),
            "grants_active": one("SELECT COUNT(*) FROM agent_grants WHERE revoked_at IS NULL"),
            "claims": one("SELECT COUNT(*) FROM claims"),
            "evidences": one("SELECT COUNT(*) FROM evidences"),
            "memories": one("SELECT COUNT(*) FROM memories"),
            "beliefs": one("SELECT COUNT(*) FROM tms_beliefs"),
            "justifications": one("SELECT COUNT(*) FROM tms_justifications"),
            "knowledge": one("SELECT COUNT(*) FROM knowledge_nodes"),
            "beliefs_null_home": one("SELECT COUNT(*) FROM tms_beliefs WHERE home_bank_id IS NULL"),
            "events": one("SELECT COUNT(*) FROM events"),
            "outbox_pending": one("SELECT COUNT(*) FROM outbox WHERE status!='delivered'"),
            "tasks_pending": one("SELECT COUNT(*) FROM tasks WHERE status!='done'"),
            "shallow": one(
                """
                SELECT COUNT(*) FROM memories
                WHERE status='candidate' AND json_valid(metadata_json)
                  AND json_type(metadata_json,'$.shallow_memory')='object'
                  AND COALESCE(json_extract(metadata_json,'$.shallow_memory.formal_long_term'),0)=0
                """
            ),
        }
        report["grant_revisions"] = [
            {"revision": row[0], "revoked": bool(row[1]), "count": row[2]}
            for row in conn.execute(
                "SELECT revision, revoked_at IS NOT NULL, COUNT(*) FROM agent_grants GROUP BY 1, 2"
            )
        ]
    finally:
        conn.close()
    report["expect_commit"] = expect_commit
    report["ok"] = report["integrity_check"] == "ok" and len(report["migrations"]) == 35
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only M1-R2a precheck")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--port", type=int, default=5628)
    parser.add_argument("--expect-commit", default="")
    parser.add_argument("--allow-production-read", action="store_true")
    args = parser.parse_args(argv)
    report = precheck(
        Path(args.data_dir),
        port=args.port,
        expect_commit=args.expect_commit,
        allow_production=bool(args.allow_production_read),
    )
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
