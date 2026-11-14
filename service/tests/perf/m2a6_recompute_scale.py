# -*- coding: utf-8 -*-
"""Measure cross-bank recompute, not dependency registration."""
from __future__ import annotations

import ctypes
import json
import os
import tempfile
import time
from ctypes import wintypes

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_federation import process_bank, publish_source, register_dependency
from cognitive_memory.identity import issue_grant, register_agent


class _Counters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def _memory() -> dict:
    counters = _Counters()
    counters.cb = ctypes.sizeof(counters)
    psapi = ctypes.WinDLL("psapi")
    kernel = ctypes.WinDLL("kernel32")
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Counters), wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    ok = psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
    return {
        "ok": bool(ok),
        "working_set_bytes": int(counters.WorkingSetSize),
        "peak_working_set_bytes": int(counters.PeakWorkingSetSize),
    }


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((pct / 100) * (len(ordered) - 1)))))
    return round(ordered[index], 6)


def run(banks: int, deps: int) -> dict:
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    ctx = build_context(data_dir=tmp.name, token="node-token")
    db = ctx.db
    path = str(db.path)
    if "mnemosyne memory bank" in path.lower() or "production-backup" in path.lower():
        raise SystemExit("refusing production path")
    now = "2026-11-14T00:00:00Z"
    bank_ids = [f"bank-{i}" for i in range(banks)]
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES ('src','src','','{}',?,?)",
            (now, now),
        )
        for bank in bank_ids:
            conn.execute(
                "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?,?, '', '{}', ?, ?)",
                (bank, bank, now, now),
            )
        conn.execute(
            """
            INSERT INTO evidences(
              id, bank_id, source_type, source_ref, fingerprint, provenance_status,
              independence_key, root_source_id, producer, role_hint, validation_state,
              security_json, chain_json, metadata_json, created_at, updated_at
            ) VALUES ('evd-src','src','synthetic','','fp','partial','','','t','support',
                     'unverified','{}','[]','{}',?,?)
            """,
            (now, now),
        )
        for n in range(deps):
            bank = bank_ids[n % banks]
            cid = f"clm-{n}"
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES (?, ?, 'v1', '{}', '', ?, 'proposed', 'unverified', '{}', ?, ?)
                """,
                (cid, bank, "h" + cid, now, now),
            )
    register_agent(db, agent_id="svc:scale", display_name="scale", metadata={"principal_type": "service"})
    issue_grant(
        db, "svc:scale", permissions=["memory.read", "memory.write"],
        banks=["src", *bank_ids], expires_in_sec=3600,
    )
    publish_source(
        db, source_bank_id="src", source_object_ref="evd-src", source_object_type="evidence",
        revision=1, lifecycle="active", belief="available", event_sequence=1,
    )
    started = time.perf_counter()
    cpu_started = time.process_time()
    for n in range(deps):
        register_dependency(
            db, agent_id="svc:scale", consumer_bank_id=bank_ids[n % banks], consumer_instance_id=f"clm-{n}",
            source_bank_id="src", source_object_ref="evd-src", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key=f"scale-{n}",
        )
    register_s = time.perf_counter() - started
    per_bank = []
    claim_times: list[float] = []
    failures = 0
    for bank in bank_ids:
        t0 = time.perf_counter()
        result = process_bank(db, bank, budget_leaves=max(deps, 1), collect_timing=True)
        per_bank.append(time.perf_counter() - t0)
        claim_times.extend(result.get("durations") or [])
        for item in result["evaluations"]:
            if item.get("evaluation_status") != "COMPLETED":
                failures += 1
    initial_s = sum(per_bank)
    publish_source(
        db, source_bank_id="src", source_object_ref="evd-src", source_object_type="evidence",
        revision=2, lifecycle="revoked", belief="unknown", event_sequence=2, state_reason="revoked",
    )
    invalidate = []
    invalidate_claims: list[float] = []
    for bank in bank_ids:
        t0 = time.perf_counter()
        result = process_bank(db, bank, budget_leaves=max(deps, 1), collect_timing=True)
        invalidate.append(time.perf_counter() - t0)
        invalidate_claims.extend(result.get("durations") or [])
        for item in result["evaluations"]:
            if item.get("evaluation_status") != "COMPLETED":
                failures += 1
    duplicate = []
    for bank in bank_ids:
        t0 = time.perf_counter()
        process_bank(db, bank, budget_leaves=max(deps, 1))
        duplicate.append(time.perf_counter() - t0)
    conn = db.connect()
    beliefs = conn.execute("SELECT status, COUNT(*) AS n FROM tms_beliefs GROUP BY status").fetchall()
    source_writes = conn.execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='src'").fetchone()["n"]
    outs = conn.execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'").fetchone()["n"]
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    db_bytes = os.path.getsize(path)
    cpu_s = time.process_time() - cpu_started
    evals = deps * 2
    invalidate_s = sum(invalidate)
    report = {
        "banks": banks,
        "dependencies": deps,
        "register_seconds": round(register_s, 3),
        "initial_recompute_seconds": round(initial_s, 3),
        "invalidation_recompute_seconds": round(invalidate_s, 3),
        "duplicate_delivery_seconds": round(sum(duplicate), 3),
        "evals_per_second_invalidation": round(deps / invalidate_s, 3) if invalidate_s else None,
        "claim_invalidation_count": len(invalidate_claims),
        "claim_invalidation_mean": round(sum(invalidate_claims) / len(invalidate_claims), 6) if invalidate_claims else None,
        "claim_invalidation_p50": _percentile(invalidate_claims, 50),
        "claim_invalidation_p95": _percentile(invalidate_claims, 95),
        "claim_invalidation_p99": _percentile(invalidate_claims, 99),
        "initial_claim_count": len(claim_times),
        "per_bank_invalidation_p50": _percentile(invalidate, 50),
        "per_bank_invalidation_p95": _percentile(invalidate, 95),
        "per_bank_invalidation_p99": _percentile(invalidate, 99),
        "cpu_seconds": round(cpu_s, 3),
        "memory": _memory(),
        "database_bytes": db_bytes,
        "beliefs": {str(row["status"]): int(row["n"]) for row in beliefs},
        "source_bank_beliefs": int(source_writes),
        "out_beliefs": int(outs),
        "failures": failures,
        "retries": 0,
        "integrity": integrity,
        "lock_waits": "not separately instrumented; one connection serializes writers",
    }
    db.close()
    tmp.cleanup()
    return report


if __name__ == "__main__":
    import sys
    banks = int(sys.argv[1])
    deps = int(sys.argv[2])
    print(json.dumps(run(banks, deps), ensure_ascii=False))
