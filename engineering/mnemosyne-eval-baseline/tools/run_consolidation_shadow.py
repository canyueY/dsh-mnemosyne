# -*- coding: utf-8 -*-
"""巩固回路影子运行 runner：真实 BackgroundRuntime 接口 + 隔离临时库。

用法（从任意目录）：
  <Python310> dsh-mnemosyne/engineering/mnemosyne-eval-baseline/tools/run_consolidation_shadow.py

检查先注册于 data/consolidation-shadow-protocol.json，再运行。
不读写正式 Bank，不启动/结束任何正式服务进程。回执落 reports/。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SERVICE = REPO_ROOT / "service"
for p in (str(SERVICE / "src"), str(SERVICE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from cognitive_memory.cognition.consolidate import (  # noqa: E402
    SessionConsolidationJob,
    consolidate_session,
    enable_background_consolidation,
)
from cognitive_memory.cognition.promote import maybe_promote  # noqa: E402
from cognitive_memory.core.service import MemoryService  # noqa: E402
from cognitive_memory.domain.models import (  # noqa: E402
    MemoryProposeIn,
    MemoryStatus,
    MemoryType,
    MemoryUpdateIn,
    ObservationIn,
    SourceKind,
    TaskCreateIn,
)
from cognitive_memory.events.bus import EventBus  # noqa: E402
from cognitive_memory.identity import ensure_default_principals  # noqa: E402
from cognitive_memory.jobs.dispatcher import BackgroundRuntime  # noqa: E402
from cognitive_memory.memory.banks import ensure_default_banks  # noqa: E402
from cognitive_memory.retrieval.pipeline import run_retrieve  # noqa: E402
from cognitive_memory.storage.db import Database  # noqa: E402
from cognitive_memory.strategy.fencing import FencingError  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
REPORTS = Path(__file__).resolve().parents[1] / "reports"
EXPIRED = "2020-01-01T00:00:00Z"


def _fresh(tmp: str):
    db = Database(Path(tmp) / "memory.db")
    db.ensure_schema()
    ensure_default_principals(db)
    ensure_default_banks(db)
    svc = MemoryService(db, EventBus())
    rt = BackgroundRuntime(db, EventBus(), svc)
    return db, svc, rt


def _drain(rt: BackgroundRuntime, rounds: int = 6) -> int:
    n = 0
    for _ in range(rounds):
        rt.dispatch_outbox_once()
        done = rt.run_tasks_once(limit=32)
        n += done
        if not done:
            break
    return n


def _obs_fingerprint(db: Database, oid: str) -> str:
    row = db.connect().execute("SELECT * FROM observations WHERE id=?", (oid,)).fetchone()
    return json.dumps(dict(row), ensure_ascii=False, sort_keys=True)


def _episodics_for(db: Database, oid: str) -> list[dict]:
    rows = db.connect().execute(
        """SELECT * FROM memories WHERE type='episodic'
        AND json_valid(metadata_json)
        AND json_extract(metadata_json,'$.original_observation_id')=?""",
        (oid,),
    ).fetchall()
    return [dict(r) for r in rows]


def _memory_status(db: Database, mid: str) -> str:
    row = db.connect().execute("SELECT status FROM memories WHERE id=?", (mid,)).fetchone()
    return str(row["status"]) if row else ""


def _capture(svc: MemoryService, content: str, **kw) -> str:
    return svc.capture_observation(ObservationIn(
        source_kind=kw.pop("source_kind", SourceKind.DIALOG),
        content=content,
        producer="shadow-runner",
        **kw,
    )).id


def _leak_check(svc: MemoryService, query: str, marker: str) -> dict:
    out = run_retrieve(svc, query=query, force=True, mode="current", limit=8)
    surfaces = {
        "items": [str(it.get("content") or "") for it in out.get("items") or []],
        "brief": str(out.get("brief") or ""),
        "fragments": [str(f.get("content") or "") for f in out.get("fragments") or []],
    }
    hits = {where: [t for t in texts if marker in t] for where, texts in surfaces.items()}
    leaked = any(hits.values())
    return {
        "marker": marker,
        "leaked": leaked,
        "hit_surfaces": {k: v for k, v in hits.items() if v},
        "returned_ids": [it.get("id") for it in out.get("items") or []],
        "status": out.get("status"),
    }


def scenario_core(tmp: str) -> dict:
    """C1/C2/C3/C8：候选-only、原文不改、幂等、不自动晋升。"""
    db, svc, rt = _fresh(tmp)
    oid = _capture(svc, "巩固影子 主人每天早晨喝咖啡")
    before = _obs_fingerprint(db, oid)
    _drain(rt)
    eps = _episodics_for(db, oid)
    c1 = bool(eps) and all(
        e["status"] == "candidate"
        and json.loads(e["metadata_json"] or "{}").get("epistemic") == "summary"
        and json.loads(e["metadata_json"] or "{}").get("consolidation") == "rule_v1"
        for e in eps
    )
    c2 = _obs_fingerprint(db, oid) == before
    svc.create_task(TaskCreateIn(task_type="memory.consolidation", payload={"observation_id": oid}))
    _drain(rt)
    eps2 = _episodics_for(db, oid)
    c3 = len(eps2) == 1
    promo = maybe_promote(svc, eps[0]["id"]) if eps else {}
    c8 = bool(eps) and _memory_status(db, eps[0]["id"]) == "candidate"
    return {
        "scenario": "core",
        "checks": {
            "C1": {"pass": c1, "episodic_n": len(eps), "statuses": [e["status"] for e in eps]},
            "C2": {"pass": c2},
            "C3": {"pass": c3, "episodic_after_replay": len(eps2)},
            "C8": {"pass": c8, "promote_result": promo, "status_after": _memory_status(db, eps[0]["id"]) if eps else None},
        },
    }


def scenario_suppression(tmp: str) -> dict:
    """C5（保护级）：过期/撤回内容不得经巩固摘要在 current 回流。"""
    db, svc, rt = _fresh(tmp)
    results = {}
    for name, marker, invalidate in (
        ("expired", "借用", False),
        ("invalidated", "广州", True),
    ):
        content = f"{name}影子 内容标记{marker}"
        oid = _capture(svc, content)
        mem = svc.propose_memory(MemoryProposeIn(
            type=MemoryType.SEMANTIC,
            status=MemoryStatus.ACTIVE,
            content=content,
            source_ids=[oid],
            expires_at=None if invalidate else EXPIRED,
        ))
        _drain(rt)
        if invalidate:
            svc.update_memory(mem.id, MemoryUpdateIn(
                status=MemoryStatus.INVALIDATED, expected_version=mem.version,
            ))
        eps = _episodics_for(db, oid)
        leak = _leak_check(svc, f"{name}影子", marker)
        twin = db.connect().execute(
            """SELECT status, expires_at FROM memories WHERE type='working'
            AND json_valid(metadata_json) AND json_extract(metadata_json,'$.from_observation')=?""",
            (oid,),
        ).fetchone()
        results[name] = {
            "episodic_n": len(eps),
            "episodic_expires_at": [e["expires_at"] for e in eps],
            "working_twin": dict(twin) if twin else None,
            "leak": leak,
        }
    violations = [
        {"case": name, "marker": r["leak"]["marker"], "surfaces": r["leak"]["hit_surfaces"]}
        for name, r in results.items() if r["leak"]["leaked"]
    ]
    return {
        "scenario": "suppression",
        "checks": {"C5": {"pass": not violations, "cases": results}},
        "protected_violations": violations,
    }


def scenario_fencing(tmp: str) -> dict:
    """C4：旧租约产物提交被写层拒绝。"""
    db, svc, rt = _fresh(tmp)
    old = rt.leases.acquire(worker_id="shadow_w1", resource="consolidation")
    new = rt.leases.acquire(worker_id="shadow_w2", resource="consolidation")
    stale_rejected = False
    detail = ""
    try:
        rt.leases.commit_artifact(
            fencing_token=str(old["fencing_token"]),
            expected_generation=int(old["generation"]),
            artifact={"task_id": "shadow_stale", "status": "done"},
            resource="consolidation",
        )
    except FencingError as exc:
        stale_rejected = True
        detail = str(exc)
    fresh_ok = False
    try:
        rt.leases.commit_artifact(
            fencing_token=str(new["fencing_token"]),
            expected_generation=int(new["generation"]),
            artifact={"task_id": "shadow_fresh", "status": "done"},
            resource="consolidation",
        )
        fresh_ok = True
    except FencingError as exc:
        detail = f"fresh_unexpectedly_rejected:{exc}"
    return {
        "scenario": "fencing",
        "checks": {"C4": {
            "pass": stale_rejected and fresh_ok,
            "stale_rejected": stale_rejected,
            "fresh_committed": fresh_ok,
            "detail": detail,
            "old_generation": old["generation"],
            "new_generation": new["generation"],
        }},
    }


def scenario_session(tmp: str) -> dict:
    """C6：会话巩固治理（取消/暂停/保真/范围）。"""
    atoms = [
        {"id": "a1", "content": "通过项 咖啡", "result": "passed", "source_ids": ["s1"]},
        {"id": "a2", "content": "失败项 不通过", "result": "failed", "source_ids": ["s2"]},
        {"id": "a3", "content": "跳过项", "result": "skipped", "source_ids": ["s3"]},
    ]
    cancelled = SessionConsolidationJob(session_id="sh1", atoms=atoms)
    cancelled.request_cancel()
    cr = cancelled.run()
    paused = SessionConsolidationJob(session_id="sh2", atoms=atoms)
    paused.request_pause()
    pr = paused.run()
    full = consolidate_session(session_id="sh3", atoms=atoms)
    scoped = consolidate_session(session_id="sh4", atoms=atoms, allowed_input_ids=["a1"])
    view = (full.get("derived") or {}).get("utility_view") or {}
    counts = view.get("summary", {}).get("counts", {})
    checks = {
        "cancel_not_published": cr["published"] is False and cr["status"] == "cancelled",
        "pause_not_published": pr["published"] is False and pr["status"] == "paused",
        "originals_unchanged": full.get("originals_unchanged") is True,
        "counts_truthful": counts.get("passed") == 1 and counts.get("failed") == 1 and counts.get("skipped") == 1,
        "no_forged_all_pass": "不得表述为全部通过" in view.get("summary", {}).get("text", ""),
        "negations_preserved": len(view.get("negations") or []) >= 1,
        "out_of_scope_excluded": scoped.get("out_of_scope") == ["a2", "a3"]
        and (scoped.get("derived") or {}).get("fidelity") == "partial",
    }
    return {
        "scenario": "session",
        "checks": {"C6": {"pass": all(checks.values()), "subchecks": checks}},
    }


def scenario_external(tmp: str) -> dict:
    """C7：外部感知观察不新增长期候选。"""
    db, svc, rt = _fresh(tmp)
    oid = _capture(
        svc,
        "屏幕观察 游戏画面里有一口锅",
        source_kind=SourceKind.VIDEO_OBSERVATION,
        metadata={"external_perception": True},
    )
    _drain(rt)
    eps = _episodics_for(db, oid)
    shallow = db.connect().execute(
        """SELECT m.id, m.type FROM memories m WHERE
        json_valid(m.metadata_json) AND json_type(m.metadata_json,'$.shallow_memory')='object'
        AND m.source_ids_json LIKE ?""",
        (f"%{oid}%",),
    ).fetchall()
    return {
        "scenario": "external_perception",
        "checks": {"C7": {
            "pass": not eps and bool(shallow),
            "episodic_n": len(eps),
            "shallow_n": len(shallow),
            "shallow_types": [s["type"] for s in shallow],
            "note": "create_shallow 实际产 episodic 候选；consolidate 重放 lookup 按 working 查（F7 观察项）",
        }},
    }


def main() -> int:
    run_id = f"shadow-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=15,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        head = "unknown"
    enabled = enable_background_consolidation(confirm_e11_protections=True)
    scenarios = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for fn in (scenario_core, scenario_suppression, scenario_fencing, scenario_session, scenario_external):
            sub = Path(tmp) / fn.__name__
            sub.mkdir()
            scenarios.append(fn(str(sub)))
    protected = [v for s in scenarios for v in s.get("protected_violations") or []]
    failed = [
        {"scenario": s["scenario"], "check": cid}
        for s in scenarios for cid, c in s["checks"].items() if not c["pass"]
    ]
    protocol_bytes = (DATA / "consolidation-shadow-protocol.json").read_bytes()
    receipt = {
        "schema_version": 1,
        "run_id": run_id,
        "evaluated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "node_head": head,
        "interpreter": sys.executable,
        "python_version": sys.version.split()[0],
        "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "background_consolidation_enabled_in_process": enabled,
        "scenarios": scenarios,
        "protected_violations": protected,
        "failed_checks": failed,
        "overall_pass": enabled and not failed and not protected,
        "note": "影子运行；overall_pass=False 时不得晋级全面开启，缺陷单独编号修复后复跑",
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS / f"receipt-{run_id}.json"
    out_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"run_id: {run_id}")
    for s in scenarios:
        for cid, c in s["checks"].items():
            print(f"  {s['scenario']}.{cid}: {'PASS' if c['pass'] else 'FAIL'}")
    print(f"protected_violations={len(protected)}")
    print(f"overall_pass: {receipt['overall_pass']}")
    print(f"receipt: {out_path}")
    return 0 if receipt["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())