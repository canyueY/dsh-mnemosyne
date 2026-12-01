# -*- coding: utf-8 -*-
"""P3 semantic side-path — assistive recall only.

Hard rules:
- Never authorizes Verified / lifecycle changes.
- Never replaces Evidence or FTS as sole truth.
- Output is tagged assistive_only / authoritative=false.
"""

from __future__ import annotations

from typing import Any

from cognitive_memory.retrieval.embedding_adapter import (
    degraded_receipt,
    embedding_failure_reason,
    resolve_embedding_provider,
)
from cognitive_memory.retrieval.semantic import SemanticScorer


def _resolve_scorer(
    scorer: SemanticScorer | None,
) -> tuple[SemanticScorer, dict[str, Any] | None]:
    if scorer is not None:
        return scorer, None
    provider, receipt = resolve_embedding_provider(None)
    return SemanticScorer(provider), receipt


def _safe_scores(
    scorer: SemanticScorer,
    receipt: dict[str, Any] | None,
    query: str,
    texts: list[str],
) -> tuple[list[float], dict[str, Any] | None]:
    try:
        return [scorer.score(query, text) for text in texts], receipt
    except Exception as exc:
        if receipt is None or receipt.get("kind") != "external":
            raise
        fallback = degraded_receipt(receipt, embedding_failure_reason(exc))
        return [SemanticScorer(None).score(query, text) for text in texts], fallback


def assist_rerank(
    query: str,
    items: list[dict[str, Any]],
    *,
    weight: float = 0.25,
    scorer: SemanticScorer | None = None,
    content_key: str = "content",
) -> dict[str, Any]:
    """Blend semantic score into existing lexical totals. Does not drop FTS hits."""
    scorer, receipt = _resolve_scorer(scorer)
    texts = [str(it.get(content_key) or it.get("surface") or "") for it in items]
    sems, receipt = _safe_scores(scorer, receipt, query, texts)
    assisted: list[dict[str, Any]] = []
    for it, sem in zip(items, sems):
        row = dict(it)
        score = dict(row.get("score") or {})
        lexical = float(score.get("total") or score.get("R") or 0.0)
        blended = SemanticScorer.blend(lexical, sem, weight=weight)
        score = {
            **score,
            "total": round(blended, 4),
            "semantic": round(sem, 4),
            "lexical_total": round(lexical, 4),
            "semantic_assist": True,
        }
        row["score"] = score
        row["semantic_assist"] = True
        row["authoritative"] = False
        assisted.append(row)
    assisted.sort(key=lambda x: float((x.get("score") or {}).get("total") or 0), reverse=True)
    return {
        "ok": True,
        "authoritative": False,
        "assistive_only": True,
        "items": assisted,
        "embedding": receipt,
        "note": "semantic_is_assistive_never_verification",
    }


def pool_suggest(
    query: str,
    corpus: list[dict[str, Any]],
    *,
    limit: int = 5,
    min_score: float = 0.35,
    scorer: SemanticScorer | None = None,
    content_key: str = "content",
    id_key: str = "id",
) -> dict[str, Any]:
    """Scan a candidate pool by semantic similarity (side suggestions only)."""
    scorer, receipt = _resolve_scorer(scorer)
    docs = [doc for doc in corpus if str(doc.get(content_key) or doc.get("surface") or "").strip()]
    texts = [str(doc.get(content_key) or doc.get("surface") or "") for doc in docs]
    sems, receipt = _safe_scores(scorer, receipt, query, texts)
    scored: list[dict[str, Any]] = []
    for doc, text, sem in zip(docs, texts, sems):
        if sem < min_score:
            continue
        scored.append(
            {
                "id": doc.get(id_key),
                "content": text,
                "semantic": round(sem, 4),
                "authoritative": False,
                "assistive_only": True,
                "source": "semantic_pool",
            }
        )
    scored.sort(key=lambda x: float(x.get("semantic") or 0), reverse=True)
    return {
        "ok": True,
        "authoritative": False,
        "assistive_only": True,
        "items": scored[: max(0, int(limit))],
        "embedding": receipt,
        "note": "pool_suggestions_do_not_verify_claims",
    }


def evaluate_assist(
    query: str,
    *,
    fts_ids: list[str],
    relevant_ids: list[str],
    pool: list[dict[str, Any]],
    limit: int = 5,
    min_score: float = 0.2,
) -> dict[str, Any]:
    """Offline eval: does assist recover relevant ids FTS missed? Never writes."""
    rel = set(relevant_ids)
    fts = set(fts_ids)
    fts_hit = len(rel & fts)
    sug = pool_suggest(query, pool, limit=limit, min_score=min_score)
    sug_ids = {str(x.get("id")) for x in sug.get("items") or []}
    assist_only = (rel & sug_ids) - fts
    return {
        "ok": True,
        "authoritative": False,
        "fts_recall": fts_hit / max(1, len(rel)),
        "assist_novel_hits": sorted(assist_only),
        "assist_novel_count": len(assist_only),
        "semantic_hit_ids": sorted(rel & sug_ids),
        "note": "eval_only_no_persist",
    }
