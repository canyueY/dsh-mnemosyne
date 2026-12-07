# -*- coding: utf-8 -*-
"""SN-Opt-6 three-tier non-numeric factual conflict detection funnel.

Governance invariants:
- Detection ONLY emits `NeedsReview` candidates + ConflictGovernance review records
  and P02 TMS holds (`sn_review_holds`).
- NEVER auto-modifies or deletes existing Claims.
- Always keeps `origin_verified = False`, `verified = False`, `claim_confidence_delta = 0`.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
import re
import time
import unicodedata
from typing import Any, Callable

from cognitive_memory.claims.parser import parse_memory_text
from cognitive_memory.cognition.conflict_governance import _claim_fields, classify_kind

# Explicit multi-value predicates: different objects are NOT conflicts (only polarity flip on same object is).
MULTI_VALUE_PREDICATES = frozenset({
    "likes", "like", "love", "loves", "prefer", "prefers", "enjoy", "enjoys", "favorite",
    "喜欢", "喜爱", "爱听", "偏好", "爱好", "收藏了", "播放过", "想看",
    "visited", "went_to", "traveled_to", "watched", "read", "speaks", "knows", "has_skill",
    "去了", "去过", "看过", "读过", "会说", "擅长", "朋友",
})

# Explicit single-value mutually exclusive predicates (allowlist to prevent false positives).
SINGLE_VALUE_EXCLUSIVE_PREDICATES = frozenset({
    "status",
    "residence",
    "location",
    "role_title",
    "winner",
    "release_date",
    "author",
    "capital",
})

# Canonical synonym / paraphrase equivalence groups (lowercase normalized).
_SYNONYM_GROUPS = (
    ("tokyo", "capital of japan", "东京", "日本首都"),
    ("beijing", "capital of china", "北京", "中国首都"),
    ("shanghai", "上海", "魔都"),
    ("new york", "nyc", "new york city", "纽约"),
    ("united states", "usa", "us", "美国"),
    ("united kingdom", "uk", "britain", "英国"),
    ("paris", "capital of france", "巴黎", "法国首都"),
    ("london", "capital of the uk", "伦敦", "英国首都"),
)
_SYNONYM_CANONICAL: dict[str, str] = {}
for _group in _SYNONYM_GROUPS:
    _canon = _group[0]
    for _term in _group:
        _SYNONYM_CANONICAL[_term] = _canon

# Temporal marker extraction for disjoint-period non-conflict guard.
_YEAR_RE = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")
_ISO_DATE_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}-\d{2}-\d{2}(?!\d)")
_PAST_TIME_RE = re.compile(r"(?:以前|曾经|去年|前年|过去|previously|formerly|last year|used to|in 19\d{2}|in 20\d{2})", re.I)
_PRESENT_TIME_RE = re.compile(r"(?:现在|目前|如今|今年|当下|currently|now|today|this year)", re.I)

# Status / lifecycle canonical states (EN + ZH).
_STATUS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^(?P<sub>.+?)\s+(?:has\s+departed|departed|has\s+left|left\s+the\s+depot)\.?$", re.I), "departed"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+still\s+at\s+the\s+depot|is\s+at\s+the\s+depot|remains\s+at\s+the\s+depot)\.?$", re.I), "at_depot"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+waiting\s+for\s+loading|waiting\s+for\s+loading|awaiting\s+loading)\.?$", re.I), "waiting_for_loading"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+in\s+transit|in\s+transit|en\s+route)\.?$", re.I), "in_transit"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:has\s+arrived|arrived|is\s+delivered|has\s+been\s+delivered)\.?$", re.I), "arrived"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+completed|has\s+completed|is\s+finished)\.?$", re.I), "completed"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+cancelled|is\s+canceled|was\s+cancelled|was\s+canceled)\.?$", re.I), "cancelled"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+open|remains\s+open)\.?$", re.I), "open"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+closed|was\s+closed)\.?$", re.I), "closed"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+online|is\s+active|is\s+running)\.?$", re.I), "online"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+offline|is\s+inactive|is\s+stopped|is\s+down)\.?$", re.I), "offline"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+approved|was\s+approved)\.?$", re.I), "approved"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+rejected|was\s+rejected|is\s+denied)\.?$", re.I), "rejected"),
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+pending|is\s+under\s+review)\.?$", re.I), "pending"),
    # Chinese status clauses
    (re.compile(r"^(?P<sub>.+?)\s*(?:已经出发|已出发|已离开|已发出)[。！!]?$"), "departed"),
    (re.compile(r"^(?P<sub>.+?)\s*(?:还在仓库|仍在仓库|停留在仓库|留在仓库)[。！!]?$"), "at_depot"),
    (re.compile(r"^(?P<sub>.+?)\s*(?:正在等待装车|等待装车|待装车)[。！!]?$"), "waiting_for_loading"),
    (re.compile(r"^(?P<sub>.+?)\s*(?:正在运输|运输中|在途)[。！!]?$"), "in_transit"),
    (re.compile(r"^(?P<sub>.+?)\s*(?:已到达|已经到达|已送达)[。！!]?$"), "arrived"),
    (re.compile(r"^(?P<sub>.+?)\s*(?:已完成|已经完成)[。！!]?$"), "completed"),
    (re.compile(r"^(?P<sub>.+?)\s*(?:已取消|已经取消)[。！!]?$"), "cancelled"),
    (re.compile(r"^(?P<sub>.+?)\s*(?:已上线|正在运行|处于在线状态|在线)[。！!]?$"), "online"),
    (re.compile(r"^(?P<sub>.+?)\s*(?:已下线|已停止|处于离线状态|离线)[。！!]?$"), "offline"),
)

# Bilingual single-value mutually exclusive relation patterns.
_SINGLE_VALUE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # Residence
    (re.compile(r"^(?P<sub>.+?)\s+(?:lives|resides|is\s+living)\s+in\s+(?P<obj>.+?)\.?$", re.I), "residence"),
    (re.compile(r"^(?P<sub>[^\s，。！？]{1,24}?)\s*(?:住在|居住在|定居在|现居)\s*(?P<obj>[^\s，。！？]{1,32})[。！!]?$"), "residence"),
    # Location (current static location, NOT past travel 'went to / visited / 去了')
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+located\s+in|is\s+based\s+in|is\s+headquartered\s+in)\s+(?P<obj>.+?)\.?$", re.I), "location"),
    (re.compile(r"^(?P<sub>[^\s，。！？]{1,24}?)\s*(?:总部位于|位于|坐落于)\s*(?P<obj>[^\s，。！？]{1,32})[。！!]?$"), "location"),
    # Role / Title
    (re.compile(r"^(?P<sub>.+?)\s+(?:is\s+the\s+|is\s+)(?P<obj>(?:ceo|cto|cfo|president|director|chair|lead|manager|head)\s+of\s+.+?)\.?$", re.I), "role_title"),
    (re.compile(r"^the\s+(?P<role>ceo|cto|cfo|president|director|manager|head)\s+of\s+(?P<sub>.+?)\s+is\s+(?P<obj>.+?)\.?$", re.I), "role_title"),
    (re.compile(r"^(?P<sub>[^\s，。！？]{1,24}?)\s*(?:现任|担任)\s*(?P<obj>[^\s，。！？]{1,32})[。！!]?$"), "role_title"),
    # Winner
    (re.compile(r"^the\s+winner\s+of\s+(?P<sub>.+?)\s+(?:is|was)\s+(?P<obj>.+?)\.?$", re.I), "winner"),
    (re.compile(r"^(?P<sub>.+?)的(?:冠军|获胜者|赢家)(?:是|为)\s*(?P<obj>[^\s，。！？]{1,32})[。！!]?$"), "winner"),
    # Author
    (re.compile(r"^(?P<sub>.+?)\s+(?:was\s+written\s+by|is\s+authored\s+by|was\s+authored\s+by)\s+(?P<obj>.+?)\.?$", re.I), "author"),
    (re.compile(r"^(?P<sub>.+?)的作者(?:是|为)\s*(?P<obj>[^\s，。！？]{1,32})[。！!]?$"), "author"),
    # Release date
    (re.compile(r"^(?P<sub>.+?)\s+(?:was\s+released\s+on|was\s+released\s+in|released\s+on|released\s+in)\s+(?P<obj>.+?)\.?$", re.I), "release_date"),
    (re.compile(r"^(?P<sub>.+?)(?:发布于|上映于|发售于)\s*(?P<obj>[^\s，。！？]{1,32})[。！!]?$"), "release_date"),
    # Capital
    (re.compile(r"^the\s+capital\s+of\s+(?P<sub>.+?)\s+is\s+(?P<obj>.+?)\.?$", re.I), "capital"),
    (re.compile(r"^(?P<sub>.+?)的首都(?:是|为)\s*(?P<obj>[^\s，。！？]{1,32})[。！!]?$"), "capital"),
)

# Multi-value patterns (explicitly recognized so they are never misclassified).
_MULTI_VALUE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^(?P<sub>.+?)\s+(?P<neg>does\s+not|doesn't|do\s+not|don't|did\s+not|didn't)?\s*(?P<pred>likes?|loves?|prefers?|enjoys?|visited|went\s+to|watched|read)\s+(?P<obj>.+?)\.?$", re.I), "multi"),
    (re.compile(r"^(?P<sub>[^\s，。！？]{1,24}?)\s*(?P<neg>不|没|没有)?\s*(?P<pred>喜欢|喜爱|偏好|爱听|去了|去过|看过|读过)\s*(?P<obj>[^\s，。！？]{1,32})[。！!]?$"), "multi"),
)

# General EN/ZH polarity negation pattern for same-clause polarity reversal.
_EN_NEG_CLAUSE = re.compile(
    r"^(?P<sub>.+?)\s+(?:is\s+not|isn't|are\s+not|aren't|was\s+not|wasn't|has\s+not|hasn't|have\s+not|haven't|does\s+not|doesn't|did\s+not|didn't|cannot|can't|never)\s+(?P<rest>.+?)\.?$",
    re.I,
)
_EN_POS_CLAUSE = re.compile(
    r"^(?P<sub>.+?)\s+(?:is|are|was|has|have|does|did|can)\s+(?P<rest>.+?)\.?$",
    re.I,
)
_ZH_NEG_CLAUSE = re.compile(r"^(?P<sub>[^\s，。！？]{1,24}?)\s*(?:不是|并非|没有|并未|未|不)\s*(?P<rest>[^\s，。！？]{1,48})[。！!]?$")
_ZH_POS_CLAUSE = re.compile(r"^(?P<sub>[^\s，。！？]{1,24}?)\s*(?:是|为|有|已|已经)?\s*(?P<rest>[^\s，。！？]{1,48})[。！!]?$")

_EN_STOPWORDS = frozenset({
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "has", "have", "had",
    "do", "does", "did", "to", "of", "in", "on", "at", "for", "with", "by", "from", "as",
    "that", "this", "it", "and", "or", "not", "still", "very", "just",
})

_NLI_PIPELINE_CACHE: dict[str, Any] = {}


@dataclass
class ConflictFunnelConfig:
    nli_scorer: Callable[[str, str], dict[str, Any]] | None = None
    nli_model_path: str | None = None
    nli_top_k: int = 3
    nli_contradiction_threshold: float = 0.85
    nli_margin_threshold: float = 0.35
    enable_tier3_llm: bool = False
    tier3_reviewer: Callable[[str, str, dict[str, Any]], dict[str, Any]] | None = None
    tier3_gray_low: float = 0.45
    tier3_gray_high: float = 0.85
    domain: str = "PCD"
    high_risk_wcd: bool = False


def _norm(text: str) -> str:
    clean = unicodedata.normalize("NFKC", str(text or "")).strip().lower()
    clean = re.sub(r"[。！？!?.,;；:：]+$", "", clean).strip()
    clean = re.sub(r"\s+", " ", clean)
    return clean


def _norm_object(obj: str) -> str:
    n = _norm(obj)
    n = re.sub(r"^(?:the|a|an)\s+", "", n)
    return _SYNONYM_CANONICAL.get(n, n)


def _strip_leading_temporal(text: str) -> str:
    s = unicodedata.normalize("NFKC", str(text or "")).strip()
    s = re.sub(r"^(?:in\s+)?(?:19\d{2}|20\d{2})(?:年)?\s*,?\s*", "", s, flags=re.I)
    s = re.sub(r"^(?:以前|曾经|去年|前年|现在|目前|今年|previously|formerly|currently|now)\s*,?\s*", "", s, flags=re.I)
    return s.strip()


def extract_temporal_markers(text: str) -> dict[str, Any]:
    raw = unicodedata.normalize("NFKC", str(text or ""))
    years = sorted(set(_YEAR_RE.findall(raw)))
    iso_dates = sorted(set(_ISO_DATE_RE.findall(raw)))
    is_past = bool(_PAST_TIME_RE.search(raw))
    is_present = bool(_PRESENT_TIME_RE.search(raw))
    return {"years": years, "iso_dates": iso_dates, "is_past": is_past, "is_present": is_present}


def has_disjoint_temporal_scope(text_a: str, text_b: str) -> bool:
    ta, tb = extract_temporal_markers(text_a), extract_temporal_markers(text_b)
    if ta["years"] and tb["years"] and not (set(ta["years"]) & set(tb["years"])):
        return True
    if ta["iso_dates"] and tb["iso_dates"] and not (set(ta["iso_dates"]) & set(tb["iso_dates"])):
        return True
    if (ta["is_past"] and not ta["is_present"] and tb["is_present"] and not tb["is_past"]) or (
        tb["is_past"] and not tb["is_present"] and ta["is_present"] and not ta["is_past"]
    ):
        return True
    return False


def _extract_fact_frame(text: str) -> dict[str, Any]:
    """Tier-1 structured frame extractor reusing Core AST parser + conservative bilingual rules."""
    raw = unicodedata.normalize("NFKC", str(text or "")).strip()
    stripped = _strip_leading_temporal(raw)

    # 1. Reuse Core AST parser and ConflictGovernance._claim_fields
    parsed = parse_memory_text(stripped)
    ast_dict = parsed.ast.model_dump(mode="json")
    fields = _claim_fields({"content": stripped, "ast": ast_dict})

    # 1a. Check explicit single-value relations first so 'X的作者是Y' maps to 'author' instead of generic 'is_a'
    for pat, pred in _SINGLE_VALUE_PATTERNS:
        m = pat.match(stripped)
        if m:
            sub = _norm(m.group("sub"))
            if "role" in m.groupdict() and m.group("role"):
                sub = f"{sub}::{_norm(m.group('role'))}"
            return {
                "source": "single_value_rule",
                "subject": sub,
                "predicate": pred,
                "object": _norm_object(m.group("obj")),
                "polarity": "positive",
                "unresolved": False,
                "ast_fields": fields,
            }

    if not fields.get("unresolved") and fields.get("subject") and fields.get("predicate"):
        pred = _norm(fields["predicate"])
        if pred in {"located_at", "位于", "在"}:
            pred = "location"
        elif pred in {"likes", "dislikes", "喜欢", "不喜欢", "讨厌", "偏好"}:
            pred = "likes"
        return {
            "source": "core_ast",
            "subject": _norm(fields["subject"]),
            "predicate": pred,
            "object": _norm_object(fields.get("object") or ""),
            "polarity": fields.get("polarity") or "positive",
            "unresolved": False,
            "ast_fields": fields,
        }

    # 2. Explicit multi-value patterns (checked before single-value to guarantee zero false positives)
    for pat, _ in _MULTI_VALUE_PATTERNS:
        m = pat.match(stripped)
        if m:
            pred = _norm(m.group("pred"))
            if pred in {"like", "likes", "love", "loves", "prefer", "prefers", "enjoy", "enjoys", "喜欢", "喜爱", "偏好", "爱听"}:
                pred = "likes"
            elif pred in {"went to", "visited", "去了", "去过"}:
                pred = "visited"
            return {
                "source": "multi_value_rule",
                "subject": _norm(m.group("sub")),
                "predicate": pred,
                "object": _norm_object(m.group("obj")),
                "polarity": "negative" if m.group("neg") else "positive",
                "unresolved": False,
                "ast_fields": fields,
            }

    # 3. Status / lifecycle single-value mutually exclusive states
    for pat, canon_state in _STATUS_PATTERNS:
        m = pat.match(stripped)
        if m:
            return {
                "source": "status_rule",
                "subject": _norm(m.group("sub")),
                "predicate": "status",
                "object": canon_state,
                "polarity": "positive",
                "unresolved": False,
                "ast_fields": fields,
            }

    # 5. General EN/ZH polarity clause (for polarity-reversal detection only)
    for neg_pat, pos_pat in ((_EN_NEG_CLAUSE, _EN_POS_CLAUSE), (_ZH_NEG_CLAUSE, _ZH_POS_CLAUSE)):
        mn = neg_pat.match(stripped)
        if mn:
            return {
                "source": "polarity_clause",
                "subject": _norm(mn.group("sub")),
                "predicate": "clause",
                "object": _norm_object(mn.group("rest")),
                "polarity": "negative",
                "unresolved": False,
                "ast_fields": fields,
            }
        mp = pos_pat.match(stripped)
        if mp:
            return {
                "source": "polarity_clause",
                "subject": _norm(mp.group("sub")),
                "predicate": "clause",
                "object": _norm_object(mp.group("rest")),
                "polarity": "positive",
                "unresolved": False,
                "ast_fields": fields,
            }

    return {"source": "unresolved", "subject": "", "predicate": "", "object": "", "polarity": "unknown", "unresolved": True, "ast_fields": fields}


def _content_tokens(text: str) -> set[str]:
    normed = _norm(text)
    en_tokens = {tok for tok in re.findall(r"[a-z0-9_-]{2,}", normed) if tok not in _EN_STOPWORDS}
    han_runs = re.findall(r"[\u4e00-\u9fff]{2,}", normed)
    zh_tokens: set[str] = set()
    for run in han_runs:
        zh_tokens.add(run)
        for i in range(len(run) - 1):
            zh_tokens.add(run[i : i + 2])
    return en_tokens | zh_tokens


def rank_topk_candidates(observed_text: str, historical_claims: list[dict[str, Any]], *, top_k: int = 3) -> list[dict[str, Any]]:
    """Coarse lexical prefilter for Tier-2 NLI: filters out unrelated claims and caps at Top-K."""
    obs_tokens = _content_tokens(observed_text)
    if not obs_tokens:
        return []
    scored: list[tuple[float, dict[str, Any]]] = []
    for claim in historical_claims:
        c_tokens = _content_tokens(claim.get("surface") or "")
        if not c_tokens:
            continue
        overlap = obs_tokens & c_tokens
        if not overlap:
            continue
        jaccard = len(overlap) / max(1, len(obs_tokens | c_tokens))
        scored.append((jaccard + 0.1 * len(overlap), claim))
    scored.sort(key=lambda pair: (-pair[0], str(pair[1].get("id") or "")))
    return [claim for _, claim in scored[: max(1, top_k)]]


def _load_local_nli_scorer(model_path: str | None) -> Callable[[str, str], dict[str, Any]] | None:
    path = (model_path or os.environ.get("MNEMOSYNE_NLI_MODEL") or "").strip()
    if not path:
        return None
    if path in _NLI_PIPELINE_CACHE:
        return _NLI_PIPELINE_CACHE[path]
    try:
        from transformers import pipeline as hf_pipeline

        clf = hf_pipeline("text-classification", model=path, tokenizer=path, top_k=None, local_files_only=True)

        def _score(premise: str, hypothesis: str) -> dict[str, Any]:
            outputs = clf({"text": premise, "text_pair": hypothesis})
            if isinstance(outputs, list) and outputs and isinstance(outputs[0], list):
                outputs = outputs[0]
            scores = {"contradiction": 0.0, "entailment": 0.0, "neutral": 0.0, "backend": f"local_hf:{path}"}
            for row in outputs or []:
                lbl = str(row.get("label") or "").lower()
                val = float(row.get("score") or 0.0)
                if "contra" in lbl:
                    scores["contradiction"] = val
                elif "entail" in lbl:
                    scores["entailment"] = val
                elif "neutral" in lbl:
                    scores["neutral"] = val
            return scores

        _NLI_PIPELINE_CACHE[path] = _score
        return _score
    except Exception:
        return None


def evaluate_non_numeric_conflict(
    text_a: str,
    text_b: str,
    *,
    config: ConflictFunnelConfig | None = None,
) -> dict[str, Any]:
    """Evaluate whether two non-numeric statements conflict via the 3-tier funnel."""
    t0 = time.perf_counter()
    cfg = config or ConflictFunnelConfig()
    na, nb = _norm(text_a), _norm(text_b)

    def _finish(result: dict[str, Any]) -> dict[str, Any]:
        result["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 4)
        result["status"] = "NeedsReview" if result["conflict"] else "NoConflict"
        result["verified"] = False
        result["origin_verified"] = False
        result["claim_confidence_delta"] = 0
        return result

    if not na or not nb or na == nb:
        return _finish({"conflict": False, "tier": "pre_guard", "reason": "empty_or_identical"})

    # Pre-guard: disjoint explicit temporal periods (e.g. '2022 住上海' vs '2025 住北京')
    if has_disjoint_temporal_scope(text_a, text_b):
        return _finish({"conflict": False, "tier": "pre_guard", "reason": "disjoint_temporal"})

    # Tier 1: Core AST + polarity reversal + explicit single-value mutually exclusive predicates
    fa = _extract_fact_frame(text_a)
    fb = _extract_fact_frame(text_b)

    if not fa["unresolved"] and not fb["unresolved"] and fa["subject"] and fa["subject"] == fb["subject"]:
        compatible_pred = fa["predicate"] == fb["predicate"] or {fa["predicate"], fb["predicate"]} <= {"status", "clause"}
        if compatible_pred:
            # 1a. Same (subject, predicate, object) with opposite polarity -> polarity conflict
            if fa["object"] and fa["object"] == fb["object"] and fa["polarity"] != fb["polarity"]:
                cg_kind = classify_kind({"content": text_a, "metadata": {"claim_edit": fa["ast_fields"]}},
                                        {"content": text_b, "metadata": {"claim_edit": fb["ast_fields"]}})
                return _finish({
                    "conflict": True,
                    "tier": "tier1_ast_rule",
                    "conflict_type": "polarity",
                    "governance_kind": cg_kind,
                    "subject": fa["subject"],
                    "predicate": fa["predicate"],
                    "value_a": fa["object"],
                    "value_b": fb["object"],
                })
            # 1b. Equivalent normalized object (including synonyms like 东京 == 日本首都) -> no conflict
            if fa["object"] and fa["object"] == fb["object"] and fa["polarity"] == fb["polarity"]:
                return _finish({"conflict": False, "tier": "tier1_ast_rule", "reason": "equivalent_or_synonym"})
            # 1c. Explicit multi-value predicate (e.g. likes apple vs likes banana) -> NEVER conflict
            if fa["predicate"] in MULTI_VALUE_PREDICATES:
                return _finish({"conflict": False, "tier": "tier1_ast_rule", "reason": "multi_value_predicate"})
            # 1d. Explicit single-value mutually exclusive predicate with distinct objects -> semantic conflict
            if (
                fa["predicate"] in SINGLE_VALUE_EXCLUSIVE_PREDICATES
                and fa["polarity"] == "positive"
                and fb["polarity"] == "positive"
                and fa["object"]
                and fb["object"]
                and fa["object"] != fb["object"]
            ):
                return _finish({
                    "conflict": True,
                    "tier": "tier1_ast_rule",
                    "conflict_type": "semantic",
                    "governance_kind": "semantic",
                    "subject": fa["subject"],
                    "predicate": fa["predicate"],
                    "value_a": fa["object"],
                    "value_b": fb["object"],
                })
            # 1e. Same non-exclusive predicate with different object (e.g., general clause) -> fall through carefully
            if fa["predicate"] in MULTI_VALUE_PREDICATES:
                return _finish({"conflict": False, "tier": "tier1_ast_rule", "reason": "multi_value_predicate"})

    # Tier 2: Local lightweight NLI contradiction detector (only if lexical overlap exists)
    if not (_content_tokens(text_a) & _content_tokens(text_b)):
        return _finish({"conflict": False, "tier": "tier2_prefilter", "reason": "no_lexical_overlap"})

    scorer = cfg.nli_scorer or _load_local_nli_scorer(cfg.nli_model_path)
    if scorer is not None:
        scores = scorer(text_a, text_b) or {}
        contra = float(scores.get("contradiction", 0.0))
        entail = float(scores.get("entailment", 0.0))
        neutral = float(scores.get("neutral", 0.0))
        backend = str(scores.get("backend") or "custom_nli")
        if contra >= cfg.nli_contradiction_threshold and (contra - entail) >= cfg.nli_margin_threshold:
            return _finish({
                "conflict": True,
                "tier": "tier2_local_nli",
                "conflict_type": "nli_contradiction",
                "governance_kind": "semantic",
                "nli_scores": {"contradiction": contra, "entailment": entail, "neutral": neutral, "backend": backend},
            })

        # Tier 3: Opt-in high-risk WCD gray-zone LLM reviewer (default OFF)
        tier3_on = cfg.enable_tier3_llm or os.environ.get("MNEMOSYNE_CONFLICT_TIER3_LLM") == "1"
        is_wcd = cfg.high_risk_wcd or str(cfg.domain or "").upper() == "WCD"
        if (
            tier3_on
            and is_wcd
            and cfg.tier3_reviewer is not None
            and cfg.tier3_gray_low <= contra < cfg.tier3_gray_high
        ):
            review = cfg.tier3_reviewer(text_a, text_b, {"contradiction": contra, "entailment": entail, "neutral": neutral}) or {}
            if review.get("conflict") is True:
                return _finish({
                    "conflict": True,
                    "tier": "tier3_grayzone_llm",
                    "conflict_type": str(review.get("conflict_type") or "semantic"),
                    "governance_kind": "semantic",
                    "advisory_only": True,
                    "nli_scores": {"contradiction": contra, "entailment": entail, "neutral": neutral, "backend": backend},
                    "tier3_rationale": str(review.get("rationale") or "")[:256],
                })
            return _finish({
                "conflict": False,
                "tier": "tier3_grayzone_llm",
                "reason": "tier3_cleared",
                "nli_scores": {"contradiction": contra, "entailment": entail, "neutral": neutral, "backend": backend},
            })

        return _finish({
            "conflict": False,
            "tier": "tier2_local_nli",
            "reason": "below_threshold",
            "nli_scores": {"contradiction": contra, "entailment": entail, "neutral": neutral, "backend": backend},
        })

    return _finish({"conflict": False, "tier": "tier1_ast_rule", "reason": "no_rule_match_nli_unavailable"})
