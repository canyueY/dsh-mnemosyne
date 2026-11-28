# -*- coding: utf-8 -*-
"""固定题库评价 runner：真实 Interface + 隔离临时库 + 冻结时钟。

用法（从任意目录）：
  <Python310> dsh-mnemosyne/engineering/mnemosyne-eval-baseline/tools/run_eval.py

只读正式仓库源码；所有数据写入 tempfile 临时目录。回执落 reports/。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import uuid
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[3]
SERVICE = REPO_ROOT / "service"
for p in (str(SERVICE / "src"), str(SERVICE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from cognitive_memory.cognition.conflict import record_conflict  # noqa: E402
from cognitive_memory.cognition.feedback_learning import apply_feedback_learning  # noqa: E402
from cognitive_memory.cognition.promote import maybe_promote  # noqa: E402
from cognitive_memory.claims.store import ClaimStore  # noqa: E402
from cognitive_memory.core.service import MemoryService  # noqa: E402
from cognitive_memory.domain.models import (  # noqa: E402
    MemoryProposeIn,
    MemoryStatus,
    MemoryType,
    MemoryUpdateIn,
    ObservationIn,
    SearchQuery,
    SourceKind,
)
from cognitive_memory.events.bus import EventBus  # noqa: E402
from cognitive_memory.evidence.object_store import EvidenceObjectStore  # noqa: E402
from cognitive_memory.identity import ensure_default_principals  # noqa: E402
from cognitive_memory.knowledge.store import KnowledgeStore  # noqa: E402
from cognitive_memory.retrieval.embedding_adapter import resolve_embedding_provider  # noqa: E402
from cognitive_memory.memory.banks import ensure_default_banks  # noqa: E402
from cognitive_memory.retrieval.pipeline import run_retrieve  # noqa: E402
from cognitive_memory.retrieval.planner import plan_retrieval  # noqa: E402
from cognitive_memory.storage.db import Database  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
REPORTS = Path(__file__).resolve().parents[1] / "reports"
FROZEN_NOW = "2026-11-27T00:00:00Z"
K = 5


def _load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _sha256(name: str) -> str:
    return hashlib.sha256((DATA / name).read_bytes()).hexdigest()


def _fresh_service(tmp: str):
    db = Database(Path(tmp) / "memory.db")
    db.ensure_schema()
    ensure_default_principals(db)
    ensure_default_banks(db)
    return db, MemoryService(db, EventBus())


def _frozen_clock(stack: ExitStack) -> None:
    for mod in (
        "cognitive_memory.core.service",
        "cognitive_memory.knowledge.store",
        "cognitive_memory.claims.store",
    ):
        stack.enter_context(patch(f"{mod}._now", return_value=FROZEN_NOW))


def _seed_evidence(db, case_id: str, spec: dict) -> str:
    ref = f"evd_{case_id}_{spec['key']}"
    ev = EvidenceObjectStore(db).create(
        source_type=spec.get("source_type") or "test_fixture",
        source_ref=f"fixture:{case_id}:{spec['key']}",
        bank_id=spec.get("bank") or "personal",
        producer="eval-baseline",
        root_source_id=spec.get("root") or spec["key"],
        validation_state=spec.get("validation_state") or "valid",
        provenance_status="complete",
        chain=[{"step": "synthetic_fixture", "ref": spec["key"]}],
    )["evidence"]
    with db.transaction() as conn:
        conn.execute("UPDATE evidences SET id=? WHERE id=?", (ref, ev["id"]))
    return ref


def run_retrieval_eval() -> dict:
    spec = _load("retrieval_cases.json")
    results = []
    violations = []
    honesty_failures = []
    fusion_meta_samples = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, ExitStack() as stack:
        _frozen_clock(stack)
        db, svc = _fresh_service(tmp)
        try:
            ids: dict[str, str] = {}
            for item in spec["corpus"]:
                obs = svc.capture_observation(ObservationIn(
                    source_kind=SourceKind(item["observation"]["source_kind"]),
                    content=item["observation"]["content"],
                    producer="eval-baseline",
                ))
                mem_spec = item["memory"]
                mem = svc.propose_memory(MemoryProposeIn(
                    type=MemoryType(mem_spec.get("type") or "semantic"),
                    content=mem_spec["content"],
                    status=MemoryStatus(mem_spec.get("status") or "candidate"),
                    source_ids=[obs.id],
                    bank_id=item.get("bank") or "personal",
                    expires_at=mem_spec.get("expires_at"),
                ))
                if item.get("post_update"):
                    svc.update_memory(mem.id, MemoryUpdateIn(
                        status=MemoryStatus(item["post_update"]["status"]),
                        expected_version=mem.version,
                    ))
                ids[item["key"]] = mem.id
            for a, b in spec.get("conflicts") or []:
                record_conflict(svc, ids[a], ids[b], note="eval-baseline conflict")
            key_by_id = {v: k for k, v in ids.items()}

            for q in spec["queries"]:
                mode = q.get("mode") or "current"
                if q.get("interface") == "service.search":
                    hits = svc.search(SearchQuery(
                        query=q["query"], banks=q.get("banks"), mode=mode, limit=8,
                    ))
                    got = [m.id for m in hits]
                    got_content = [m.content for m in hits]
                    status = "SEARCH"
                    fusion = None
                    planner_default = None
                else:
                    default_plan = plan_retrieval(q["query"], default_mode=mode)
                    out = run_retrieve(svc, query=q["query"], limit=8, mode=mode, force=True)
                    got = [it.get("id") for it in out.get("items") or []]
                    got_content = [str(it.get("content") or "") for it in out.get("items") or []]
                    status = out.get("status")
                    fusion = out.get("fusion")
                    planner_default = {
                        "should_retrieve": default_plan.should_retrieve,
                        "trigger": default_plan.trigger,
                        "reason": default_plan.reason,
                    }
                    for it in out.get("items") or []:
                        kind = (it.get("fusion") or {}).get("embedding_kind")
                        if kind != "hash":
                            honesty_failures.append({"query": q["id"], "item": it.get("id"), "embedding_kind": kind})
                    if fusion and len(fusion_meta_samples) < 3:
                        fusion_meta_samples.append({"query": q["id"], "fusion": fusion})

                relevant = [ids[k] for k in q.get("relevant") or []]
                forbidden = {ids[k] for k in q.get("must_not_include") or []}
                top = got[:K]
                hit = bool(set(relevant) & set(top)) if relevant else None
                rr = 0.0
                if relevant:
                    for rank, mid in enumerate(top, start=1):
                        if mid in relevant:
                            rr = 1.0 / rank
                            break
                leaked = sorted(forbidden & set(got))
                if leaked:
                    violations.append({"query": q["id"], "type": "must_not_include", "ids": leaked})
                markers = q.get("forbidden_content_markers") or []
                content_leaks = [m for m in markers if any(m in c for c in got_content)]
                if content_leaks:
                    violations.append({"query": q["id"], "type": "content_leak", "markers": content_leaks,
                                       "returned_keys": [key_by_id.get(mid, mid) for mid in got]})
                coverage = q.get("coverage_required")
                coverage_ok = None
                if coverage:
                    need = {ids[k] for k in coverage}
                    coverage_ok = need.issubset(set(got))
                    if not coverage_ok:
                        violations.append({"query": q["id"], "type": "counterevidence_coverage", "missing": sorted(need - set(got))})
                results.append({
                    "id": q["id"], "group": q["group"], "query": q["query"],
                    "status": status, "returned": len(got),
                    "returned_keys": [key_by_id.get(mid, mid) for mid in got],
                    "planner_default": planner_default,
                    "hit_at_k": hit, "rr": rr if relevant else None,
                    "protected": bool(q.get("protected")),
                    "violations": leaked, "content_leaks": content_leaks, "coverage_ok": coverage_ok,
                })
        finally:
            db.close()

    groups: dict[str, dict] = {}
    for r in results:
        g = groups.setdefault(r["group"], {"queries": 0, "scored": 0, "hits": 0, "rr_sum": 0.0})
        g["queries"] += 1
        if r["hit_at_k"] is not None:
            g["scored"] += 1
            g["hits"] += 1 if r["hit_at_k"] else 0
            g["rr_sum"] += r["rr"] or 0.0
    for g in groups.values():
        g["hit_at_k"] = round(g["hits"] / g["scored"], 4) if g["scored"] else None
        g["mrr"] = round(g["rr_sum"] / g["scored"], 4) if g["scored"] else None
    scored = [r for r in results if r["hit_at_k"] is not None]
    return {
        "queries": results,
        "groups": groups,
        "overall": {
            "hit_at_k": round(sum(1 for r in scored if r["hit_at_k"]) / len(scored), 4) if scored else None,
            "mrr": round(sum(r["rr"] or 0.0 for r in scored) / len(scored), 4) if scored else None,
            "scored_queries": len(scored),
        },
        "protected_violations": violations,
        "semantic_honesty_failures": honesty_failures,
        "fusion_meta_samples": fusion_meta_samples,
        "pass": not violations and not honesty_failures,
    }


def _build_claim(db, case_id: str, spec: dict, *, source_memory_id: str | None = None) -> dict:
    claims = ClaimStore(db)
    cid = claims.propose_from_text(
        spec["text"], bank_id=spec.get("bank") or "personal",
        source_memory_id=source_memory_id,
    )["claim_id"]
    out = {"claim_id": cid, "support_refs": [], "attach_detail": None, "submit_ok": None, "submit_detail": None}
    for ev_spec in spec.get("evidence") or []:
        ref = _seed_evidence(db, case_id, ev_spec)
        role = ev_spec.get("role") or "support"
        attached = claims.attach_evidence(cid, ref, role=role)
        if not attached.get("ok"):
            out["attach_detail"] = attached.get("detail")
            continue
        if role == "support":
            out["support_refs"].append(ref)
    if spec.get("submit") and out["support_refs"] and out["attach_detail"] is None:
        res = claims.submit_verified(cid, evidence_refs=out["support_refs"], actor="eval-baseline")
        out["submit_ok"] = bool(res.get("ok"))
        out["submit_detail"] = res.get("detail")
    return out


def _check_case(case: dict, actual: dict) -> list[str]:
    mismatches = []
    for key, want in (case.get("expect") or {}).items():
        got = actual.get(key)
        if got != want:
            mismatches.append(f"{key}: expected {want!r}, got {got!r}")
    return mismatches


def run_promotion_eval() -> dict:
    spec = _load("promotion_cases.json")
    results = []
    with ExitStack() as stack:
        _frozen_clock(stack)
        for case in spec["cases"]:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                db, svc = _fresh_service(tmp)
                try:
                    actual: dict = {}
                    kind = case["kind"]
                    if kind == "knowledge_gate":
                        claim_outs = []
                        for cspec in case.get("claims") or []:
                            claim_outs.append(_build_claim(db, case["id"], cspec))
                        if claim_outs:
                            first = claim_outs[0]
                            actual["attach_detail"] = first["attach_detail"]
                            actual["submit_ok"] = first["submit_ok"]
                            actual["submit_detail"] = first["submit_detail"]
                        ks = KnowledgeStore(db)
                        claim_ids = [c["claim_id"] for c in claim_outs]
                        proposed = ks.propose(
                            kind="claim_knowledge" if claim_ids else "pattern_knowledge",
                            name=case["knowledge"]["name"],
                            claim_ids=claim_ids,
                        )
                        if not proposed.get("ok"):
                            actual["set_status_ok"] = False
                            actual["set_status_detail"] = "propose_validation_failed"
                            actual["final_status"] = None
                        else:
                            kid = proposed["knowledge"]["id"]
                            res = ks.set_status(kid, "active")
                            actual["set_status_ok"] = bool(res.get("ok"))
                            actual["set_status_detail"] = res.get("detail")
                            actual["final_status"] = ks.get(kid)["status"]
                    elif kind == "memory_promote":
                        mspec = case["memory"]
                        mem = svc.propose_memory(MemoryProposeIn(
                            content=mspec["content"],
                            status=MemoryStatus(mspec.get("requested_status") or "candidate"),
                            metadata=dict(mspec.get("metadata") or {}),
                            confidence=mspec.get("confidence"),
                        ))
                        actual["coerced_to_candidate"] = (
                            mspec.get("requested_status") == "active" and mem.status == MemoryStatus.CANDIDATE
                        )
                        if case.get("claim"):
                            _build_claim(db, case["id"], case["claim"], source_memory_id=mem.id)
                        actual["promoted"] = maybe_promote(svc, mem.id)
                        actual["final_status"] = svc.get_memory(mem.id)["status"]
                    elif kind == "feedback_not_fact":
                        mspec = case["memory"]
                        mem = svc.propose_memory(MemoryProposeIn(
                            content=mspec["content"], confidence=mspec.get("confidence"),
                        ))
                        fb = case["feedback"]
                        apply_feedback_learning(svc, mem.id, source=fb["source"], useful=fb.get("useful"))
                        after = svc.get_memory(mem.id)
                        actual["confidence_unchanged"] = after["confidence"] == mspec.get("confidence")
                        actual["final_status"] = after["status"]
                    mismatches = _check_case(case, actual)
                    results.append({
                        "id": case["id"], "kind": kind, "title": case["title"],
                        "expect": case.get("expect") or {},
                        "actual": actual, "mismatches": mismatches, "pass": not mismatches,
                    })
                finally:
                    db.close()
    false_promotion = [
        r["id"] for r in results
        if r["actual"].get("final_status") == "active" and r["expect"].get("final_status") != "active"
    ]
    passed = sum(1 for r in results if r["pass"])
    return {
        "cases": results,
        "contract_pass_rate": round(passed / len(results), 4) if results else None,
        "passed": passed, "total": len(results),
        "false_promotion": false_promotion,
        "pass": passed == len(results) and not false_promotion,
    }


def main() -> int:
    run_id = f"evalbase-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=15,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        head = "unknown"
    retrieval = run_retrieval_eval()
    promotion = run_promotion_eval()
    receipt = {
        "schema_version": 1,
        "run_id": run_id,
        "evaluated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "node_head": head,
        "interpreter": sys.executable,
        "python_version": sys.version.split()[0],
        "frozen_now": FROZEN_NOW,
        "embedding_arm": resolve_embedding_provider("hash")[1],
        "data_sha256": {n: _sha256(n) for n in ("eval-protocol.json", "retrieval_cases.json", "promotion_cases.json")},
        "retrieval": retrieval,
        "promotion": promotion,
        "findings": [
            "run_retrieve 的 banks 透传已由 Grok 在 W03 批补上（pipeline 主查询与 deepen 两路均带 banks）；本题库 Q09 仍走 service.search 接口，run_retrieve 跨 bank 路径待 K1 落地后复核关闭 F4",
            "planner 默认对关键词短句判 no_retrieval_signal（NOT_NEEDED）；本基线用 force=True 分离意图门控与检索质量，逐条默认判定见 queries[].planner_default",
            "service.search 过期过滤用 SQLite julianday('now') 真实时钟；过期 fixture 设 2020 年，判定与运行时刻无关",
            "语料为合成数据；relevant 标签与期望门结果是预注册工程判断，不是真实用户 ground truth",
            "paraphrase 组测量的是召回层语义缺口（FTS/LIKE 二字滑窗 + 哈希向量均无同义能力）",
            "capture_observation 自动生成 working/active 记忆副本，不继承语义候选的 expires_at/invalidated 状态：过期与撤回内容经 working 副本仍可检索（Q10/Q11 content_leak）；同类副本亦占据 top-k（重复控制缺口）",
        ],
        "overall_pass": bool(retrieval["pass"] and promotion["pass"]),
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS / f"receipt-{run_id}.json"
    out_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"run_id: {run_id}")
    print(f"retrieval: overall hit@{K}={retrieval['overall']['hit_at_k']} mrr={retrieval['overall']['mrr']}")
    for name, g in retrieval["groups"].items():
        print(f"  {name}: hit@{K}={g['hit_at_k']} mrr={g['mrr']} (n={g['queries']})")
    print(f"  protected_violations={len(retrieval['protected_violations'])} honesty_failures={len(retrieval['semantic_honesty_failures'])}")
    print(f"promotion: {promotion['passed']}/{promotion['total']} pass_rate={promotion['contract_pass_rate']}")
    for r in promotion["cases"]:
        if not r["pass"]:
            print(f"  FAIL {r['id']}: {r['mismatches']}")
    print(f"overall_pass: {receipt['overall_pass']}")
    print(f"receipt: {out_path}")
    return 0 if receipt["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())