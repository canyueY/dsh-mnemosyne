# -*- coding: utf-8 -*-
"""分层检索管线：plan → recall → filter → score → optional deepen。"""

from __future__ import annotations

import time
import traceback
from typing import Any

from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import (
    Memory,
    MemoryStatus,
    SearchQuery,
)
from cognitive_memory.retrieval.planner import QueryPlan, plan_retrieval
from cognitive_memory.retrieval.result import finalize_retrieval
from cognitive_memory.retrieval.scoring import score_memory

RESULT_FOUND = "FOUND"
RESULT_PARTIAL = "PARTIAL"
RESULT_NO_MATCH = "NO_MATCH"
RESULT_FAILED = "FAILED"
RESULT_NOT_NEEDED = "NOT_NEEDED"
RESULT_CONTEXT_UNAVAILABLE = "CONTEXT_UNAVAILABLE"


def _brief_from_fragments(fragments: list[dict[str, Any]]) -> str:
    """Render the same brief format as MemoryService.build_context."""
    if not fragments:
        return "【认知记忆】暂无相关条目"
    lines = ["【认知记忆·仅供参考】"]
    for frag in fragments:
        tag = f"{frag.get('type')}|{frag.get('epistemic_status')}"
        if frag.get("via_relation"):
            tag = f"{tag}|rel"
        if "negated" in (frag.get("tags") or []):
            tag = f"{tag}|neg"
        if frag.get("expires_at"):
            tag = f"{tag}|exp"
        lines.append(f"- [{tag}] {frag.get('content')}")
    return "\n".join(lines)


def _current_record(memory: Memory) -> bool:
    if memory.status in {MemoryStatus.INVALIDATED, MemoryStatus.SUPERSEDED}:
        return False
    expires = str(memory.expires_at or "")
    if not expires:
        return True
    from datetime import datetime, timezone

    try:
        moment = datetime.fromisoformat(expires.replace("Z", "+00:00"))
    except ValueError:
        return False
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment > datetime.now(timezone.utc)


def _filter_candidates(memories: list[Memory], plan: QueryPlan) -> list[Memory]:
    out: list[Memory] = []
    for m in memories:
        if m.status == MemoryStatus.INVALIDATED:
            continue
        if plan.mode == "current" and m.status == MemoryStatus.SUPERSEDED:
            continue
        meta = m.metadata if isinstance(getattr(m, "metadata", None), dict) else {}
        if str(meta.get("epistemic") or "") in {"hypothesis", "evaluation", "strategy_candidate"}:
            continue
        if str(getattr(m, "id", "") or "").startswith("hyp_"):
            continue
        out.append(m)
    return out


def _rank(
    memories: list[Memory],
    query: str,
    *,
    mode: str,
) -> list[tuple[Memory, dict[str, Any]]]:
    scored: list[tuple[Memory, dict[str, Any]]] = []
    for m in memories:
        sc = score_memory(m, query, mode=mode)
        scored.append((m, sc))
    scored.sort(key=lambda x: x[1]["total"], reverse=True)
    return scored


def run_retrieve(
    service: MemoryService,
    *,
    query: str,
    force: bool = False,
    limit: int = 8,
    mode: str = "current",
    spatiotemporal_rerank: bool = True,
    emotion_rerank: bool = False,
    semantic_assist: bool = True,
    semantic_weight: float = 0.25,
    ab_experiment: bool = False,
    ab_subject_key: str = "",
    token_budget: int | None = None,
    types: list | None = None,
    domain: str | None = None,
    scene_id: str | None = None,
    scene_version: str | None = None,
    banks: list[str] | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    plan = plan_retrieval(
        query,
        force=force,
        default_mode=mode,
        default_limit=limit,
    )
    trace: dict[str, Any] = {
        "plan": plan.to_dict(),
        "domain": domain,
        "channels": [],
        "deepened": False,
        "error": None,
        "ab": None,
    }
    assist_flag = bool(semantic_assist)
    if ab_experiment:
        from cognitive_memory.governance.ab_experiment import resolve_semantic_assist_arm

        ab = resolve_semantic_assist_arm(
            service.db,
            enabled=True,
            subject_key=ab_subject_key or "",
            query=query,
        )
        trace["ab"] = ab
        if ab.get("active") and ab.get("override") is not None:
            assist_flag = bool(ab["override"])

    if not plan.should_retrieve:
        return finalize_retrieval({
            "status": RESULT_NOT_NEEDED,
            "plan": plan.to_dict(),
            "items": [],
            "count": 0,
            "brief": "",
            "fragments": [],
            "token_estimate": 0,
            "persisted_ok": True,
            "retrieval_ready": False,
            "trace": {**trace, "elapsed_ms": int((time.perf_counter() - t0) * 1000)},
        })

    try:
        from cognitive_memory.retrieval.scene import resolve_scene

        scene, scene_error = resolve_scene(scene_id, scene_version)
        trace["scene"] = {
            "id": scene_id or None,
            "revision": None if scene is None else scene["revision"],
            "error": scene_error,
        }
        if scene_error == "scene_version_mismatch":
            return finalize_retrieval({
                "status": RESULT_FAILED,
                "plan": plan.to_dict(),
                "items": [],
                "count": 0,
                "brief": "",
                "fragments": [],
                "token_estimate": 0,
                "persisted_ok": True,
                "retrieval_ready": False,
                "detail": "scene_version_mismatch",
                "context_status": "unavailable",
                "scene_id": None,
                "scene_version": None,
                "trace": {**trace, "elapsed_ms": int((time.perf_counter() - t0) * 1000)},
            })
        fetch_n = max(plan.limit, min(40, plan.limit * 2))
        if scene is not None:
            fetch_n = min(int(scene["max_candidates"]), max(fetch_n, plan.limit * 3))
        hits = service.search(
            SearchQuery(
                query=query,
                types=types,
                limit=fetch_n,
                mode=plan.mode,
                spatiotemporal_rerank=spatiotemporal_rerank,
                emotion_rerank=emotion_rerank,
                domain=domain,
                banks=banks,
            )
        )
        trace["channels"].append({"name": "fts_like", "raw_hits": len(hits)})
        filtered = _filter_candidates(hits, plan)
        if mode == "current":
            filtered = [item for item in filtered if _current_record(item)]
        snap_pack: dict[str, Any] | None = None
        try:
            from cognitive_memory.metacognition.online import filter_online_memories, working_set
            from cognitive_memory.metacognition.store import MetacogStore

            snap_pack = working_set(MetacogStore(service.db), bank_id="personal")
            before_n = len(filtered)
            filtered = filter_online_memories(filtered, snap_pack)
            trace["channels"].append(
                {
                    "name": "published_snapshot_guard",
                    "memory_snapshot_id": snap_pack.get("memory_snapshot_id"),
                    "exclusive_stable": snap_pack.get("exclusive_stable"),
                    "dropped": before_n - len(filtered),
                    "shadow_blocked": len(snap_pack.get("shadow_strategy_ids") or []),
                }
            )
        except Exception as exc:
            snap_pack = None
            trace["channels"].append({"name": "published_snapshot_guard", "skipped": True, "error": type(exc).__name__})
        ranked = _rank(filtered, query, mode=plan.mode)

        # 按需加深：命中不足且 depth!=shallow
        if len(ranked) < plan.expected_min_hits and plan.depth in ("normal", "deep"):
            deep_hits = service.search(
                SearchQuery(
                    query=query,
                    types=types,
                    limit=min(50, fetch_n * 2),
                    mode="any",
                    spatiotemporal_rerank=spatiotemporal_rerank,
                    emotion_rerank=emotion_rerank,
                    domain=domain,
                    banks=banks,
                )
            )
            trace["deepened"] = True
            trace["channels"].append({"name": "deepen_any", "raw_hits": len(deep_hits)})
            seen = {m.id for m, _ in ranked}
            extra = _filter_candidates(deep_hits, plan)
            if mode == "current":
                extra = [item for item in extra if _current_record(item)]
            if snap_pack is not None:
                from cognitive_memory.metacognition.online import filter_online_memories

                extra = filter_online_memories(extra, snap_pack)
            for m in extra:
                if m.id not in seen:
                    ranked.append((m, score_memory(m, query, mode="any")))
                    seen.add(m.id)
            ranked.sort(key=lambda x: x[1]["total"], reverse=True)

        # A named scene needs the expanded pool through fusion. Top-k happens after scene ranking.
        pool = ranked if scene is not None else ranked[: plan.limit]
        trace["scene"]["pool"] = len(ranked)
        trace["scene"]["ranked_before_scene"] = len(pool)
        items = []
        for m, sc in pool:
            items.append(
                {
                    "id": m.id,
                    "type": m.type.value,
                    "status": m.status.value,
                    "content": m.content,
                    "version": m.version,
                    "source_ids": m.source_ids,
                    "score": sc,
                    "metadata": m.metadata,
                    "expires_at": m.expires_at,
                    "authoritative": True,
                    "authority_scope": "local_record_only",
                    "truth_status": "unverified_record",
                    "score_kind": "retrieval_ranking_not_probability",
                }
            )

        if assist_flag and items:
            from cognitive_memory.retrieval.semantic_sidepath import assist_rerank

            assisted = assist_rerank(
                query, items, weight=float(semantic_weight)
            )
            items = assisted.get("items") or items
            assist_embedding = assisted.get("embedding") or {}
            trace["channels"].append(
                {
                    "name": "semantic_assist",
                    "assistive_only": True,
                    "authoritative": False,
                    "weight": float(semantic_weight),
                    "note": "never_verification",
                    **(
                        {"embedding": assist_embedding}
                        if assist_embedding.get("kind") == "external"
                        or assist_embedding.get("status") == "degraded"
                        else {}
                    ),
                }
            )
        elif ab_experiment and items:
            trace["channels"].append(
                {
                    "name": "semantic_assist",
                    "skipped": True,
                    "reason": "ab_control_or_locked",
                    "assistive_only": True,
                }
            )

        # E09：词法/向量 RRF 融合 + 前后过滤复核（默认 hash 向量不冒充高质量 embedding）
        fusion_pack = None
        if items:
            from cognitive_memory.retrieval.fusion import fuse_channels

            counters = []
            positive = []
            for it in items:
                meta = it.get("metadata") if isinstance(it.get("metadata"), dict) else {}
                if meta.get("role") == "counter":
                    counters.append(it)
                else:
                    positive.append(it)
            items = positive
            fusion_candidates = []
            for it in items:
                fusion_candidates.append(
                    {
                        "id": it.get("id"),
                        "content": it.get("content"),
                        "bank_id": (it.get("metadata") or {}).get("bank_id")
                        or it.get("bank_id")
                        or "personal",
                        "metadata": it.get("metadata") or {},
                        "expires_at": (it.get("metadata") or {}).get("expires_at"),
                        "status": it.get("status"),
                    }
                )
            fusion_limit = len(fusion_candidates) if scene is not None else plan.limit
            fusion_pack = fuse_channels(
                query=query,
                candidates=fusion_candidates,
                allowed_banks=None,  # search 已按 bank 执法；此处复核时间/模式
                mode=plan.mode,
                limit=fusion_limit,
                use_vector=True,
                embedding_provider="hash",
                counterevidence=[
                    {
                        "id": it.get("id"),
                        "content": it.get("content"),
                        "bank_id": (it.get("metadata") or {}).get("bank_id") or "personal",
                        "metadata": it.get("metadata") or {},
                        "status": it.get("status"),
                    }
                    for it in counters
                ],
                counterevidence_budget=3,
            )
            fused_ids = {x["id"] for x in fusion_pack.get("items") or []}
            # 安全过滤为空时禁止 or items 回退过期/越权候选
            safe_items = [it for it in items if it.get("id") in fused_ids]
            fusion_status = str(fusion_pack.get("status") or "")
            if not safe_items and fusion_status in {"unknown", "partial", "blocked"}:
                items = []
            else:
                items = safe_items
            # 按融合分重排
            fused_by_id = {x["id"]: x for x in fusion_pack.get("items") or []}
            order = {x["id"]: i for i, x in enumerate(fusion_pack.get("items") or [])}
            embedding_meta = fusion_pack["embedding_meta"]
            embedding_kind = embedding_meta["embedding_kind"]
            embedding_identity = {
                key: embedding_meta[key]
                for key in ("provider", "model_id", "version")
                if key in embedding_meta
            }
            items.sort(key=lambda it: order.get(it.get("id"), 10_000))
            for it in items:
                fused = fused_by_id.get(it.get("id")) or {}
                it["fusion_score"] = fused.get("fusion_score")
                it["fusion"] = {
                    "embedding_kind": embedding_kind,
                    **embedding_identity,
                    "status": fusion_pack.get("status"),
                    "reason_codes": fusion_pack.get("reason_codes") or [],
                    "fusion_score": fused.get("fusion_score"),
                }
            trace["channels"].append(
                {
                    "name": "fusion_rrf",
                    "status": fusion_pack.get("status"),
                    "embedding_kind": embedding_kind,
                    "do_not_overclaim": embedding_meta["do_not_overclaim"],
                    **embedding_identity,
                    "counterevidence_independent": True,
                }
            )

        if scene is not None and items:
            from cognitive_memory.retrieval.scene import rank_scene

            items = rank_scene(items, scene)[: plan.limit]
        from cognitive_memory.retrieval.packing import pack_snapshot

        budget = token_budget
        if budget is None:
            budget = int(getattr(service, "context_token_budget", 1200) or 1200)
        packed = pack_snapshot(items, token_budget=budget)

        budget_blocked = bool(items) and packed.get("fits") is False and not packed.get("fragments")
        if budget_blocked:
            trace["budget"] = {"detail": "budget_insufficient", "context": "unavailable", "rejected": len(items)}
            status = RESULT_CONTEXT_UNAVAILABLE
            published: list[dict[str, Any]] = []
        elif not items:
            status = RESULT_NO_MATCH
            published = []
        elif len(items) < plan.expected_min_hits or (
            items and items[0]["score"]["total"] < 0.25
        ):
            status = RESULT_PARTIAL
            published = items
        else:
            status = RESULT_FOUND
            published = items

        out = {
            "status": status,
            "plan": plan.to_dict(),
            "scene_id": None if scene is None else scene["id"],
            "scene_version": None if scene is None else scene["revision"],
            "items": published,
            "count": len(published),
            "brief": "" if budget_blocked else (packed["brief"] if published else ""),
            "fragments": [] if budget_blocked else (packed["fragments"] if published else []),
            "token_estimate": 0 if budget_blocked or not published else packed["token_estimate"],
            "persisted_ok": True,
            "retrieval_ready": not budget_blocked,
            "trace": {**trace, "elapsed_ms": int((time.perf_counter() - t0) * 1000)},
        }
        if budget_blocked:
            out["detail"] = "budget_insufficient"
            out["context_status"] = "unavailable"
        if fusion_pack is not None:
            out["fusion"] = {
                "status": fusion_pack.get("status"),
                "reason_codes": fusion_pack.get("reason_codes") or [],
                "embedding_meta": fusion_pack.get("embedding_meta"),
                "counterevidence": fusion_pack.get("counterevidence") or [],
                "counterevidence_unchecked": fusion_pack.get("counterevidence_unchecked") or [],
                "notes": fusion_pack.get("notes") or {},
            }
            if fusion_pack.get("status") in {"partial", "unknown"} and status == RESULT_FOUND:
                out["status"] = RESULT_PARTIAL
        return finalize_retrieval(out)
    except Exception as exc:
        trace["error"] = f"{type(exc).__name__}: {exc}"
        trace["traceback"] = traceback.format_exc(limit=3)
        return finalize_retrieval({
            "status": RESULT_FAILED,
            "plan": plan.to_dict(),
            "items": [],
            "count": 0,
            "brief": "",
            "fragments": [],
            "token_estimate": 0,
            "persisted_ok": True,
            "retrieval_ready": False,
            "context_status": "unavailable",
            "trace": {**trace, "elapsed_ms": int((time.perf_counter() - t0) * 1000)},
            "error": str(exc),
        })
