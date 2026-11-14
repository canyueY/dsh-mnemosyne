# -*- coding: utf-8 -*-
"""Disposable-copy rehearsal for the M1-R2a runbook. Never opens the production database."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PRODUCTION = "Mnemosyne Memory Bank"
SRC = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M1-R1a\safe-copy\data\memory.db")
ROOT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M1-R2a-runbook\disposable")
BACKUP = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M1-R2a-runbook\backup-drill")
PY = Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe")
SERVICE = Path(r"C:\Users\残月Y\AppData\Local\Temp\m1r2a-final\service")
HEAD = "acf36f0723b97e297ba819dbf297ab8abf79d021"
PORT = 18765
RO_PORT = 18766
TOKEN = "dry-run-token"
OUT = Path(r"C:\Users\残月Y\AppData\Local\Temp\m1r2a-dry-run-result.json")


def _refuse(path: Path) -> None:
    if PRODUCTION in str(path):
        raise SystemExit(f"refusing production path {path}")


def _http(method: str, url: str, body: dict | None = None, token: str | None = None, agent: tuple[str, str] | None = None) -> tuple[int, str]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if agent:
        req.add_header("X-Agent-Id", agent[0])
        req.add_header("X-Agent-Token", agent[1])
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def _start(data_dir: Path, port: int, *, restricted: bool, commit: str, log: Path) -> subprocess.Popen:
    env = os.environ.copy()
    for key in ("DSH_MEMORY_DATA_DIR", "DSH_MEMORY_WRITE_PROFILE", "DSH_MEMORY_STARTUP_INTENT", "DSH_MEMORY_STARTUP_READ_ONLY", "DSH_MEMORY_SHALLOW"):
        env.pop(key, None)
    env["DSH_MEMORY_DATA_DIR"] = str(data_dir)
    env["DSH_MEMORY_TOKEN"] = TOKEN
    env["PYTHONPATH"] = str(SERVICE / "src")
    args = [str(PY), "-m", "cognitive_memory.main", "--host", "127.0.0.1", "--port", str(port), "--token", TOKEN, "--no-dispatcher"]
    if restricted:
        env["DSH_MEMORY_WRITE_PROFILE"] = "restricted"
        env["DSH_MEMORY_SHALLOW"] = "0"
        args.extend(["--startup-intent", "restricted", "--expect-commit", commit])
    else:
        args.append("--startup-read-only")
    log.parent.mkdir(parents=True, exist_ok=True)
    handle = log.open("w", encoding="utf-8")
    return subprocess.Popen(args, cwd=str(SERVICE), env=env, stdout=handle, stderr=subprocess.STDOUT)


def _wait_healthz(port: int, proc: subprocess.Popen, seconds: float = 60) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if proc.poll() is not None:
            return False
        code, text = _http("GET", f"http://127.0.0.1:{port}/healthz")
        if code == 200 and "true" in text:
            return True
        time.sleep(0.4)
    return False


def _stop(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, text=True)


def _backup(source_db: Path, dest_db: Path) -> None:
    dest_db.parent.mkdir(parents=True, exist_ok=True)
    if dest_db.exists():
        raise SystemExit("backup destination already exists")
    src = sqlite3.connect(source_db.as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(dest_db)
    try:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SystemExit("backup integrity failed")
    finally:
        src.close()
        dst.close()


def main() -> None:
    _refuse(ROOT)
    _refuse(BACKUP)
    started = time.perf_counter()
    report: dict = {"commit": HEAD}
    if ROOT.exists():
        shutil.rmtree(ROOT)
    if BACKUP.exists():
        shutil.rmtree(BACKUP)
    (ROOT / "data").mkdir(parents=True)
    shutil.copy2(SRC, ROOT / "data" / "memory.db")
    (ROOT / "runtime").mkdir(parents=True)
    (ROOT / "runtime" / "service.json").write_text(
        json.dumps({"pid": 48380, "port": 5628, "host": "127.0.0.1"}), encoding="utf-8"
    )
    sys.path.insert(0, str(SERVICE / "scripts"))
    from m1_r2a_precheck import precheck

    t0 = time.perf_counter()
    before = precheck(ROOT, port=PORT, expect_commit=HEAD, allow_production=False)
    report["precheck_seconds"] = round(time.perf_counter() - t0, 2)
    report["precheck_pid_alive"] = before["service_json"]["pid_alive"]
    report["precheck_ok"] = before["ok"]
    report["counts_before"] = before["counts"]
    t1 = time.perf_counter()
    _backup(ROOT / "data" / "memory.db", BACKUP / "memory.db")
    restored = BACKUP / "restored"
    (restored / "data").mkdir(parents=True)
    _backup(BACKUP / "memory.db", restored / "data" / "memory.db")
    restored_check = precheck(restored, port=1, expect_commit=HEAD, allow_production=False)
    report["backup_seconds"] = round(time.perf_counter() - t1, 2)
    report["backup_restored_ok"] = restored_check["ok"] and restored_check["counts"] == before["counts"]
    report["backup_sha_match"] = restored_check["file"]["sha256"] == before["file"]["sha256"]
    t2 = time.perf_counter()
    bad = _start(ROOT, PORT, restricted=True, commit="0000000", log=ROOT / "logs" / "bad-commit.log")
    bad.wait(timeout=30)
    report["bad_commit"] = {"exit": bad.returncode, "seconds": round(time.perf_counter() - t2, 2)}
    t3 = time.perf_counter()
    server = _start(ROOT, PORT, restricted=True, commit=HEAD, log=ROOT / "logs" / "restricted.log")
    up = _wait_healthz(PORT, server)
    report["restricted_start_seconds"] = round(time.perf_counter() - t3, 2)
    report["restricted_up"] = up
    if not up:
        report["restricted_log_tail"] = (ROOT / "logs" / "restricted.log").read_text(encoding="utf-8")[-500:]
        _stop(server)
        OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("wrote", OUT)
        return
    code, health = _http("GET", f"http://127.0.0.1:{PORT}/api/v1/health", token=TOKEN)
    report["health"] = {"status": code, "body": json.loads(health)}
    handshake = json.loads((ROOT / "runtime" / "service.json").read_text(encoding="utf-8"))
    report["handshake"] = {"pid": handshake.get("pid"), "port": handshake.get("port"), "matches_child": handshake.get("pid") == server.pid}
    t4 = time.perf_counter()
    second = _start(ROOT, PORT, restricted=True, commit=HEAD, log=ROOT / "logs" / "second.log")
    try:
        second.wait(timeout=40)
        report["second_start"] = {"exit": second.returncode, "seconds": round(time.perf_counter() - t4, 2)}
    except subprocess.TimeoutExpired:
        report["second_start"] = {"exit": "timeout", "seconds": 40}
        _stop(second)
    other = sqlite3.connect(ROOT / "data" / "memory.db", timeout=0.2)
    try:
        other.execute("UPDATE memory_banks SET description='bypass' WHERE id='personal'")
        other.commit()
        report["lock"] = "committed"
    except sqlite3.OperationalError:
        report["lock"] = "blocked"
    finally:
        other.close()
    blocked_code, blocked_body = _http(
        "POST", f"http://127.0.0.1:{PORT}/api/v1/memories",
        {"content": "blocked-body", "type": "semantic"}, token=TOKEN,
    )
    report["blocked_memory"] = {"status": blocked_code, "code": json.loads(blocked_body).get("code"), "leaks": "blocked-body" in blocked_body}
    reg_code, _ = _http(
        "POST", f"http://127.0.0.1:{PORT}/api/v1/agents/register",
        {"agent_id": "agent:m1r2a-dry-run", "display_name": "dry-run"}, token=TOKEN,
    )
    grant_code, grant_body = _http(
        "POST", f"http://127.0.0.1:{PORT}/api/v1/agents/agent:m1r2a-dry-run/grants",
        {"permissions": ["memory.read"], "banks": ["personal"]}, token=TOKEN,
    )
    agent_token = json.loads(grant_body).get("agent_token", "")
    read_code, _ = _http(
        "POST", f"http://127.0.0.1:{PORT}/api/v1/memories/search",
        {"query": "probe", "limit": 1}, agent=("agent:m1r2a-dry-run", agent_token),
    )
    revoke_code, _ = _http(
        "POST", f"http://127.0.0.1:{PORT}/api/v1/agents/agent:m1r2a-dry-run/revoke",
        {"reason": "dry-run-complete"}, token=TOKEN,
    )
    denied_code, denied_body = _http(
        "POST", f"http://127.0.0.1:{PORT}/api/v1/memories/search",
        {"query": "probe", "limit": 1}, agent=("agent:m1r2a-dry-run", agent_token),
    )
    report["identity"] = {
        "register": reg_code,
        "grant": grant_code,
        "read": read_code,
        "revoke": revoke_code,
        "revoked_read": denied_code,
        "revoked_code": (json.loads(denied_body).get("detail") or {}).get("code") if denied_body.startswith("{") else "",
        "leaks_query": "probe" in denied_body,
    }
    _stop(server)
    after = precheck(ROOT, port=PORT, expect_commit=HEAD, allow_production=False)
    report["counts_after_restricted"] = after["counts"]
    report["pid_after_stop"] = after["service_json"]["pid_alive"]
    t5 = time.perf_counter()
    readonly = _start(ROOT, RO_PORT, restricted=False, commit=HEAD, log=ROOT / "logs" / "readonly.log")
    ro_up = _wait_healthz(RO_PORT, readonly)
    ro_code, ro_body = _http("GET", f"http://127.0.0.1:{RO_PORT}/api/v1/health", token=TOKEN) if ro_up else (0, "{}")
    report["readonly"] = {"up": ro_up, "seconds": round(time.perf_counter() - t5, 2), "status": ro_code, "body": json.loads(ro_body)}
    _stop(readonly)
    final = precheck(ROOT, port=RO_PORT, expect_commit=HEAD, allow_production=False)
    report["final_ok"] = final["ok"]
    report["final_counts"] = final["counts"]
    report["seconds"] = round(time.perf_counter() - started, 2)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
