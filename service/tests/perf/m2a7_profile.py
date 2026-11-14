# -*- coding: utf-8 -*-
"""Read-only profiler for the M2-A.6 recompute path.

This script does not change federation code. It times the existing functions
and counts SQL on the live connection.
"""
from __future__ import annotations

import ctypes
import json
import os
import sqlite3
import sys
import time
from collections import Counter
from ctypes import wintypes
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_federation import (
    _apply_event,
    _emit,
    _recompute,
    _write_consumer_belief,
    evaluate_claim,
    process_bank,
    publish_source,
    register_dependency,
)
import cognitive_memory.cbcc_federation as federation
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


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((pct / 100) * (len(ordered) - 1)))))
    return round(ordered[index], 6)


class SqlProbe:
    def __init__(self) -> None:
        self.counts: Counter[str] = Counter()
        self.seconds: Counter[str] = Counter()
        self.calls = 0

    def reset(self) -> None:
        self.counts.clear()
        self.seconds.clear()
        self.calls = 0

    def install(self, conn: sqlite3.Connection) -> None:
        if getattr(conn, "_m2a7_probe", False):
            return
        original = conn.execute

        def execute(sql, parameters=()):  # noqa: ANN001
            started = time.perf_counter()
            try:
                return original(sql, parameters)
            finally:
                self.note(sql, time.perf_counter() - started)

        conn.execute = execute  # type: ignore[method-assign]
        conn._m2a7_probe = True  # type: ignore[attr-defined]

    def note(self, sql: str, elapsed: float) -> None:
        key = " ".join(str(sql).split())[:220]
        self.counts[key] += 1
        self.seconds[key] += elapsed
        self.calls += 1

    def snapshot(self) -> dict:
        ranked = sorted(self.seconds.items(), key=lambda item: item[1], reverse=True)[:12]
        return {
            "statements": self.calls,
            "top_by_time": [
                {"sql": sql, "seconds": round(seconds, 6), "count": self.counts[sql]}
                for sql, seconds in ranked
            ],
        }


def _wrap(fn, bucket: str, clock: dict[str, float], calls: Counter[str], samples: dict[str, list[float]]):
    def inner(*args, **kwargs):
        started = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - started
            clock[bucket] = clock.get(bucket, 0.0) + elapsed
            calls[bucket] += 1
            samples.setdefault(bucket, []).append(elapsed)

    return inner


def _storage(db) -> dict:
    path = Path(db.path)
    wal = Path(str(path) + "-wal")
    shm = Path(str(path) + "-shm")
    conn = db.connect()
    page_size = int(conn.execute("PRAGMA page_size").fetchone()[0])
    page_count = int(conn.execute("PRAGMA page_count").fetchone()[0])
    freelist = int(conn.execute("PRAGMA freelist_count").fetchone()[0])
    sync = int(conn.execute("PRAGMA synchronous").fetchone()[0])
    journal = str(conn.execute("PRAGMA journal_mode").fetchone()[0])
    tables = {}
    for name in (
        "events",
        "outbox",
        "federation_inbox",
        "cross_bank_dependency",
        "claim_evaluation_record",
        "tms_beliefs",
        "tms_justifications",
        "idempotency_keys",
        "source_head",
    ):
        row = conn.execute(f"SELECT COUNT(*) AS n FROM {name}").fetchone()
        tables[name] = int(row["n"])
    payload = conn.execute("SELECT COALESCE(SUM(LENGTH(payload_json)), 0) AS n FROM events").fetchone()["n"]
    return {
        "db_bytes": path.stat().st_size if path.exists() else 0,
        "wal_bytes": wal.stat().st_size if wal.exists() else 0,
        "shm_bytes": shm.stat().st_size if shm.exists() else 0,
        "page_size": page_size,
        "page_count": page_count,
        "freelist_count": freelist,
        "logical_bytes": page_count * page_size,
        "synchronous": sync,
        "journal_mode": journal,
        "tables": tables,
        "event_payload_bytes": int(payload),
    }


def _explain(db) -> list[str]:
    conn = db.connect()
    rows = conn.execute(
        """
        EXPLAIN QUERY PLAN
        SELECT event_id, event_type, payload_json FROM events
        WHERE event_type IN (
          'tms.dependency.created', 'tms.dependency.changed', 'tms.dependency.invalidated',
          'tms.belief.recomputed', 'tms.belief.recompute_requested'
        )
        AND NOT EXISTS (
          SELECT 1 FROM federation_inbox
          WHERE federation_inbox.event_id = events.event_id
            AND federation_inbox.consumer_bank_id = 'bank-0'
        )
        ORDER BY recorded_at, event_id
        """
    ).fetchall()
    return [str(tuple(row)) for row in rows]


def run(banks: int, deps: int) -> dict:
    import tempfile

    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    ctx = build_context(data_dir=tmp.name, token="node-token")
    db = ctx.db
    path = str(db.path).lower()
    if "mnemosyne memory bank" in path or "production-backup" in path:
        raise SystemExit("refusing production path")
    probe = SqlProbe()
    probe.install(db.connect())
    clock: dict[str, float] = {}
    calls: Counter[str] = Counter()
    samples: dict[str, list[float]] = {}
    federation._apply_event = _wrap(_apply_event, "apply_event", clock, calls, samples)
    federation.evaluate_claim = _wrap(evaluate_claim, "evaluate_claim", clock, calls, samples)
    federation._recompute = _wrap(_recompute, "tms_recompute", clock, calls, samples)
    federation._write_consumer_belief = _wrap(_write_consumer_belief, "belief_write", clock, calls, samples)
    federation._emit = _wrap(_emit, "emit_outbox", clock, calls, samples)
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
    register_agent(db, agent_id="svc:profile", display_name="profile", metadata={"principal_type": "service"})
    issue_grant(
        db, "svc:profile", permissions=["memory.read", "memory.write"],
        banks=["src", *bank_ids], expires_in_sec=3600,
    )
    publish_source(
        db, source_bank_id="src", source_object_ref="evd-src", source_object_type="evidence",
        revision=1, lifecycle="active", belief="available", event_sequence=1,
    )
    probe.reset()
    cpu0 = time.process_time()
    wall0 = time.perf_counter()
    for n in range(deps):
        register_dependency(
            db, agent_id="svc:profile", consumer_bank_id=bank_ids[n % banks], consumer_instance_id=f"clm-{n}",
            source_bank_id="src", source_object_ref="evd-src", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key=f"profile-{n}",
        )
    register_s = time.perf_counter() - wall0
    register_sql = probe.snapshot()
    plan = _explain(db)
    probe.reset()
    for key in list(clock):
        clock[key] = 0.0
    calls.clear()
    samples.clear()
    wall1 = time.perf_counter()
    for bank in bank_ids:
        process_bank(db, bank, budget_leaves=max(deps, 1))
    initial_s = time.perf_counter() - wall1
    initial_sql = probe.snapshot()
    initial_clock = {key: round(value, 6) for key, value in clock.items()}
    initial_calls = dict(calls)
    probe.reset()
    for key in list(clock):
        clock[key] = 0.0
    calls.clear()
    samples.clear()
    publish_source(
        db, source_bank_id="src", source_object_ref="evd-src", source_object_type="evidence",
        revision=2, lifecycle="revoked", belief="unknown", event_sequence=2, state_reason="revoked",
    )
    wall2 = time.perf_counter()
    for bank in bank_ids:
        process_bank(db, bank, budget_leaves=max(deps, 1))
    invalidate_s = time.perf_counter() - wall2
    invalidate_sql = probe.snapshot()
    eval_samples = list(samples.get("evaluate_claim") or [])
    apply_samples = list(samples.get("apply_event") or [])
    tms_samples = list(samples.get("tms_recompute") or [])
    belief_samples = list(samples.get("belief_write") or [])
    emit_samples = list(samples.get("emit_outbox") or [])
    storage = _storage(db)
    beliefs = db.connect().execute("SELECT status, COUNT(*) AS n FROM tms_beliefs GROUP BY status").fetchall()
    source_beliefs = db.connect().execute(
        "SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='src'"
    ).fetchone()["n"]
    integrity = None
    if os.environ.get("M2A74_INTEGRITY") == "1":
        checked = db.connect()
        integrity = {
            "integrity_check": checked.execute("PRAGMA integrity_check").fetchone()[0],
            "quick_check": checked.execute("PRAGMA quick_check").fetchone()[0],
            "out_beliefs": int(checked.execute(
                "SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'"
            ).fetchone()["n"]),
            "duplicate_beliefs": int(checked.execute(
                "SELECT COUNT(*) AS n FROM (SELECT node_id FROM tms_beliefs GROUP BY node_id HAVING COUNT(*)>1)"
            ).fetchone()["n"]),
            "duplicate_idempotency": int(checked.execute(
                "SELECT COUNT(*) AS n FROM (SELECT key FROM idempotency_keys GROUP BY key HAVING COUNT(*)>1)"
            ).fetchone()["n"]),
            "home_mismatch": int(checked.execute(
                """
                SELECT COUNT(*) AS n FROM tms_beliefs b
                JOIN claims c ON c.id=b.node_id
                WHERE b.home_bank_id IS NOT c.bank_id
                """
            ).fetchone()["n"]),
            "evidence_rows": int(checked.execute("SELECT COUNT(*) AS n FROM evidences").fetchone()["n"]),
            "banks_with_beliefs": int(checked.execute(
                "SELECT COUNT(DISTINCT home_bank_id) AS n FROM tms_beliefs"
            ).fetchone()["n"]),
        }
    report = {
        "banks": banks,
        "dependencies": deps,
        "register_seconds": round(register_s, 6),
        "initial_recompute_seconds": round(initial_s, 6),
        "invalidation_recompute_seconds": round(invalidate_s, 6),
        "cpu_seconds": round(time.process_time() - cpu0, 6),
        "memory": _memory(),
        "register_sql": register_sql,
        "initial_sql": initial_sql,
        "invalidation_sql": invalidate_sql,
        "initial_inclusive_seconds": initial_clock,
        "initial_calls": initial_calls,
        "invalidation_inclusive_seconds": {key: round(value, 6) for key, value in clock.items()},
        "invalidation_calls": dict(calls),
        "invalidation_evaluate_p50": _percentile(eval_samples, 50),
        "invalidation_evaluate_p95": _percentile(eval_samples, 95),
        "invalidation_evaluate_p99": _percentile(eval_samples, 99),
        "invalidation_evaluate_max": round(max(eval_samples), 6) if eval_samples else None,
        "invalidation_apply_p50": _percentile(apply_samples, 50),
        "invalidation_apply_p95": _percentile(apply_samples, 95),
        "invalidation_apply_max": round(max(apply_samples), 6) if apply_samples else None,
        "invalidation_tms_p50": _percentile(tms_samples, 50),
        "invalidation_tms_max": round(max(tms_samples), 6) if tms_samples else None,
        "invalidation_belief_p50": _percentile(belief_samples, 50),
        "invalidation_emit_p50": _percentile(emit_samples, 50),
        "query_plan": plan,
        "storage": storage,
        "beliefs": {str(row["status"]): int(row["n"]) for row in beliefs},
        "source_bank_beliefs": int(source_beliefs),
        "integrity": integrity,
    }
    db.close()
    tmp.cleanup()
    return report


if __name__ == "__main__":
    banks = int(sys.argv[1])
    deps = int(sys.argv[2])
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    out = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    for rep in range(reps):
        item = run(banks, deps)
        item["rep"] = rep + 1
        line = json.dumps(item, ensure_ascii=False)
        if out is not None:
            with out.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        print(
            json.dumps({
                "banks": banks,
                "dependencies": deps,
                "rep": item["rep"],
                "register_seconds": item["register_seconds"],
                "initial_recompute_seconds": item["initial_recompute_seconds"],
                "invalidation_recompute_seconds": item["invalidation_recompute_seconds"],
                "initial_statements": item["initial_sql"]["statements"],
                "invalidation_statements": item["invalidation_sql"]["statements"],
                "db_bytes": item["storage"]["db_bytes"],
                "wal_bytes": item["storage"]["wal_bytes"],
                "freelist_count": item["storage"]["freelist_count"],
                "beliefs": item["beliefs"],
                "source_bank_beliefs": item["source_bank_beliefs"],
            }),
            flush=True,
        )
