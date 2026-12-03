# -*- coding: utf-8 -*-
"""Minimal rule-based Claim parser (P0.5).

Conservative: prefers Unresolved over forced Atom.
No LLM calls. Model-assisted path is reserved for later phases.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from cognitive_memory.claims.ast import (
    AST_VERSION,
    Atom,
    ClaimAST,
    Conditional,
    Negation,
    Temporal,
    TemporalInterval,
    Unresolved,
)
from cognitive_memory.claims.normalize import normalized_hash

PARSER_VERSION = "claim.parser.v3"

_PREFERENCE = re.compile(
    r"^(?P<sub>我|用户|主人|[\u4e00-\u9fffA-Za-z0-9_]{1,24}?)\s*(?P<neg>不|没)?\s*(?P<pred>喜欢|喜爱|讨厌|爱听|偏好)\s*(?P<obj>.+)",
    re.UNICODE,
)
_MUSIC_PREF = re.compile(
    r"偏好(?:艺术家|歌手|曲目|歌曲)?[「『《]?(?P<obj>[^」』》\n]{1,64})[」』》]?",
    re.UNICODE,
)
_MUSIC_SAVED = re.compile(
    r"收藏了(?:歌曲|歌单)?[「『《]?(?P<obj>[^」』》(\n]{1,64})[」』》]?",
    re.UNICODE,
)
_IS_A = re.compile(
    r"^(?P<sub>[^\s，。！？]{1,24}?)\s*(?P<rel>不是|并非|是|为)\s*(?P<obj>[^\s，。！？]{1,48})$",
    re.UNICODE,
)
_LOCATED = re.compile(
    r"^(?P<sub>[^\s，。！？]{1,24}?)\s*(?P<rel>不位于|不在|位于|在)\s*(?P<obj>[^\s，。！？]{1,48})$",
    re.UNICODE,
)
_COND = re.compile(
    r"(如果|若|当)(?P<cond>.{1,40}?)(就|则|那么)(?P<cons>.{1,60})",
    re.UNICODE,
)
_NEG_PREFIX = re.compile(r"^(不是|并非|没有|未)(?P<body>.+)$", re.UNICODE)
_DATE = re.compile(r"(20\d{2}-\d{2}-\d{2}|今天|昨天|明天|今晚|今早|上周|本周|今年|去年)")
_MULTI_SEP = re.compile(r"[;\n；]|。(?=.)")
_MODAL_QUANT = re.compile(r"可能|或许|大概|必须|应该|必然|所有人|每个人|全部")
_MUSIC_HEADER = re.compile(r"^\[music:(?P<tag>[^\]]+)\]\s*(?P<body>.*)$", re.UNICODE | re.DOTALL)
_MUSIC_TARGET = re.compile(
    r"target=(?P<kind>track|artist|playlist):(?P<id>[A-Za-z0-9_-]+)",
    re.UNICODE,
)
_MUSIC_PLAYED_ZH = re.compile(
    r"播放过(?:歌曲|歌单)?[「『《]?(?P<obj>[^」』》(\n]{1,64})",
    re.UNICODE,
)
_MUSIC_ENTITY = re.compile(
    r"歌单实体\s*(?P<obj>.+?)\s*\((?P<id>[A-Za-z0-9_]+)\)",
    re.UNICODE,
)
_LEADING_PREF_LABEL = re.compile(r"^(喜欢|不喜欢|偏好)[:：]\s*", re.UNICODE)


def metadata_from_surface(text: str) -> dict[str, Any]:
    """Derive parse hints from recorded prefixes. Never invents verification."""
    raw = text or ""
    m = _MUSIC_HEADER.match(_clean(raw))
    if not m:
        return {}
    tag = str(m.group("tag") or "").lower()
    meta: dict[str, Any] = {"domain": "music"}
    if "inference" in tag:
        meta["data_kind"] = "preference_signal"
    elif "recommendation" in tag:
        meta["data_kind"] = "exposure_not_preference"
    elif any(k in tag for k in ("favorite", "saved", "played", "follow", "observed")):
        meta["data_kind"] = "user_action"
    elif "catalog" in tag or "playlist" in tag:
        meta["data_kind"] = "catalog"
    return meta


@dataclass
class ParseResult:
    status: str  # parsed | unresolved | needs_review
    confidence: float
    ast: ClaimAST
    attempts: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    multi_claim: bool = False
    sibling_asts: list[ClaimAST] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "parser_version": PARSER_VERSION,
            "parse_score_kind": "heuristic_not_probability",
            "parse_status": self.status,
            "parse_confidence": self.confidence,
            "ast_version": self.ast.ast_version,
            "normalized_hash": normalized_hash(self.ast),
            "parsed_claim_ast": self.ast.model_dump(mode="json"),
            "multi_claim": self.multi_claim,
            "sibling_count": len(self.sibling_asts),
            "attempts": list(self.attempts),
            "notes": list(self.notes),
        }


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _unresolved(text: str, *, missing: list[str], attempts: list[str], reasons: list[str]) -> ClaimAST:
    return ClaimAST(
        ast_version=AST_VERSION,
        root=Unresolved(
            raw_text=text,
            missing_fields=missing,
            parse_attempts=attempts,
            reason_codes=reasons,
        ),
        surface=text,
    )


def _try_preference(text: str, attempts: list[str]) -> ClaimAST | None:
    attempts.append("rule:preference")
    m = _MUSIC_PREF.search(text)
    if m:
        obj = _clean(m.group("obj")).strip("。！？. 、的作品")
        if 1 <= len(obj) <= 64:
            return ClaimAST(
                root=Atom(
                    subject="user",
                    predicate="偏好",
                    arguments=[obj],
                    modality="preference",
                ),
                surface=text,
                scope={"modality": "preference", "epistemic": "inferred_signal"},
            )
    # Remove a leading temporal label from the subject, retaining it in scope.
    preference_text = _DATE.sub("", text, count=1) if _DATE.match(text) else text
    m = _PREFERENCE.search(preference_text)
    if not m:
        return None
    obj = _clean(m.group("obj")).strip("。！？. ")
    subject = _clean(m.group("sub") or "")
    if re.search(r"不太|不怎么|现在|暂时|最近|偶尔|有时|一般|更|只在", subject):
        return _unresolved(text, missing=["context_or_degree"], attempts=attempts, reasons=["qualified_preference_requires_review"])
    if re.search(r"但是|不过|但下午", obj):
        return _unresolved(text, missing=["context_or_degree"], attempts=attempts, reasons=["qualified_preference_requires_review"])
    if re.search(r"[，,]", obj):
        obj = re.split(r"[，,]", obj, maxsplit=1)[0].strip()
        if not obj:
            return _unresolved(text, missing=["context_or_degree"], attempts=attempts, reasons=["qualified_preference_requires_review"])
    # trim trailing commentary
    obj = re.split(r"[（(]", obj, maxsplit=1)[0].strip()
    if len(obj) < 1 or len(obj) > 64:
        return None
    pred = m.group("pred")
    atom = Atom(
        subject=subject,
        predicate=pred,
        arguments=[obj],
        modality="preference",
    )
    if m.group("neg"):
        return ClaimAST(root=Negation(target=atom), surface=text, scope={"modality": "preference"})
    return ClaimAST(root=atom, surface=text, scope={"modality": "preference"})


def _music_event_atom(tag: str, kind: str, oid: str, surface: str) -> ClaimAST:
    low = tag.lower()
    target = f"{kind}:{oid}"
    if "recommendation" in low:
        pred, modality, epistemic = "见过推荐", "exposure", "exposure_not_preference"
    elif "favorite" in low or "saved" in low:
        pred, modality, epistemic = "收藏", "behavior", "observed"
    elif "played" in low:
        pred, modality, epistemic = "播放", "behavior", "observed"
    elif "follow" in low:
        pred, modality, epistemic = "关注", "behavior", "observed"
    elif "playlist" in low:
        pred, modality, epistemic = "列入歌单", "catalog", "catalog"
    else:
        pred, modality, epistemic = "记录", "behavior", "observed"
    return ClaimAST(
        root=Atom(subject="user", predicate=pred, arguments=[target], modality=modality),
        surface=surface,
        scope={"domain": "music", "data_kind": epistemic, "epistemic": epistemic, "weak_signal": True},
    )


def _try_music_event(text: str, attempts: list[str]) -> ClaimAST | None:
    attempts.append("rule:music_event")
    m = _MUSIC_HEADER.match(text)
    if not m:
        return None
    tag = m.group("tag") or ""
    body = _clean(m.group("body") or "")
    tm = _MUSIC_TARGET.search(body)
    if tm:
        return _music_event_atom(tag, tm.group("kind"), tm.group("id"), text)
    em = _MUSIC_ENTITY.search(body)
    if em:
        name = _clean(em.group("obj"))
        oid = em.group("id")
        return ClaimAST(
            root=Atom(subject="catalog", predicate="歌单", arguments=[name, oid], modality="catalog"),
            surface=text,
            scope={"domain": "music", "data_kind": "catalog", "epistemic": "catalog"},
        )
    pm = _MUSIC_PLAYED_ZH.search(body)
    if pm:
        obj = _clean(pm.group("obj")).strip("。！？. ")
        if obj:
            return ClaimAST(
                root=Atom(subject="user", predicate="播放", arguments=[obj], modality="behavior"),
                surface=text,
                scope={"domain": "music", "data_kind": "user_action", "epistemic": "observed", "weak_signal": True},
            )
    return None


def _try_music_saved(text: str, attempts: list[str]) -> ClaimAST | None:
    attempts.append("rule:music_saved")
    if "music:observed" not in text and "收藏了" not in text:
        return None
    m = _MUSIC_SAVED.search(text)
    if not m:
        return None
    obj = _clean(m.group("obj")).strip()
    if not obj:
        return None
    return ClaimAST(
        root=Atom(subject="user", predicate="收藏", arguments=[obj], modality="behavior"),
        surface=text,
        scope={"domain": "music", "data_kind": "user_action", "epistemic": "observed"},
    )


def _try_is_a(text: str, attempts: list[str]) -> ClaimAST | None:
    attempts.append("rule:is_a")
    m = _IS_A.search(text)
    if not m:
        return None
    atom = Atom(
            subject=_clean(m.group("sub")),
            predicate="是",
            arguments=[_clean(m.group("obj"))],
            modality="fact",
        )
    return ClaimAST(root=Negation(target=atom) if m.group("rel") in {"不是", "并非"} else atom, surface=text)


def _try_located(text: str, attempts: list[str]) -> ClaimAST | None:
    attempts.append("rule:located")
    m = _LOCATED.search(text)
    if not m:
        return None
    atom = Atom(
            subject=_clean(m.group("sub")),
            predicate="位于",
            arguments=[_clean(m.group("obj"))],
            modality="fact",
        )
    return ClaimAST(root=Negation(target=atom) if m.group("rel") in {"不位于", "不在"} else atom, surface=text)


def _try_conditional(text: str, attempts: list[str]) -> ClaimAST | None:
    attempts.append("rule:conditional")
    m = _COND.search(text)
    if not m:
        return None
    cond_txt = _clean(m.group("cond"))
    cons_txt = _clean(m.group("cons"))
    # Nested parse without recursion explosion: treat as atoms if short
    cond = Atom(subject="situation", predicate="holds", arguments=[cond_txt], modality="condition")
    cons = Atom(subject="outcome", predicate="holds", arguments=[cons_txt], modality="consequence")
    return ClaimAST(root=Conditional(condition=cond, consequence=cons), surface=text)


def _try_negation_wrap(text: str, attempts: list[str]) -> ClaimAST | None:
    attempts.append("rule:negation_prefix")
    m = _NEG_PREFIX.match(text)
    if not m:
        return None
    body = _clean(m.group("body"))
    inner = _parse_single(body, attempts, allow_negation=False)
    if inner.is_unresolved():
        return None
    return ClaimAST(root=Negation(target=inner.root), surface=text, scope=dict(inner.scope))


def _wrap_temporal(text: str, ast: ClaimAST, attempts: list[str]) -> ClaimAST:
    attempts.append("rule:temporal_wrap")
    m = _DATE.search(text)
    if not m or ast.is_unresolved():
        return ast
    token = m.group(0)
    # Map relative tokens to open-ended intervals without inventing absolute dates
    if re.match(r"20\d{2}-\d{2}-\d{2}", token):
        interval = TemporalInterval(start=token, end=None)
    else:
        interval = TemporalInterval(start=None, end=None)
        # keep relative label in scope, not as invented absolute time
        scope = dict(ast.scope)
        scope["relative_time"] = token
        return ClaimAST(
            root=Temporal(interval=interval, target=ast.root),
            surface=text,
            scope=scope,
        )
    return ClaimAST(
        root=Temporal(interval=interval, target=ast.root),
        surface=text,
        scope=dict(ast.scope),
    )


def _parse_single(text: str, attempts: list[str], *, allow_negation: bool = True) -> ClaimAST:
    text = _clean(text)
    text = _LEADING_PREF_LABEL.sub("", text, count=1)
    if not text or len(text) < 2:
        return _unresolved(
            text,
            missing=["content"],
            attempts=attempts,
            reasons=["empty_or_too_short"],
        )
    # Skip pure system markers
    if text.startswith("[music:") and "inference" in text:
        # preference signal — still try preference-like extract from Chinese body
        pass

    for fn in (_try_music_event, _try_conditional, _try_preference, _try_music_saved, _try_is_a, _try_located):
        hit = fn(text, attempts)
        if hit is not None:
            return _wrap_temporal(text, hit, attempts)
    header = _MUSIC_HEADER.match(text)
    if header:
        body = _clean(header.group("body") or "")
        if body and body != text:
            inner = _parse_single(body, attempts, allow_negation=allow_negation)
            if not inner.is_unresolved():
                return ClaimAST(
                    root=inner.root,
                    surface=text,
                    scope={**inner.scope, "domain": "music"},
                    ast_version=inner.ast_version,
                )

    if allow_negation:
        neg = _try_negation_wrap(text, attempts)
        if neg is not None:
            return _wrap_temporal(text, neg, attempts)

    return _unresolved(
        text,
        missing=["subject", "predicate"] if len(text) > 80 else ["stable_predicate"],
        attempts=list(attempts),
        reasons=["no_rule_match", "complex_or_underspecified"],
    )


def parse_memory_text(
    text: str,
    *,
    metadata: dict[str, Any] | None = None,
    split_multi: bool = True,
) -> ParseResult:
    """Parse memory content into ClaimAST candidate(s)."""
    attempts: list[str] = []
    notes: list[str] = []
    raw = text or ""
    meta = {**metadata_from_surface(raw), **(metadata or {})}

    # Domain hints → scope only (never invent verification)
    scope_hint: dict[str, Any] = {}
    if str(meta.get("domain") or "") == "music":
        scope_hint["domain"] = "music"
        notes.append("domain_hint:music")
    if str(meta.get("data_kind") or "") == "preference_signal":
        scope_hint["epistemic"] = "inferred_signal"
        notes.append("preference_signal_not_confirmed_fact")

    segments = [_clean(s) for s in _MULTI_SEP.split(raw) if _clean(s)] if split_multi else [_clean(raw)]
    if not segments:
        segments = [_clean(raw)]

    primary = _parse_single(segments[0], attempts)
    if scope_hint:
        primary = ClaimAST(
            root=primary.root,
            surface=primary.surface,
            scope={**primary.scope, **scope_hint},
            ast_version=primary.ast_version,
        )
    skip_modal = str(meta.get("data_kind") or "") == "preference_signal" or str(meta.get("domain") or "") == "music"
    if not skip_modal and _MODAL_QUANT.search(segments[0] or raw):
        reasons = ["quantified_or_modal_unresolved"]
        if primary.is_unresolved():
            reasons = list(getattr(primary.root, "reason_codes", []) or []) + reasons
        primary = _unresolved(
            segments[0] or raw,
            missing=["modality", "quantifier"],
            attempts=attempts + ["rule:modal_quantifier"],
            reasons=reasons,
        )
        notes.append("quantified_or_modal_not_guessed")

    siblings: list[ClaimAST] = []
    if len(segments) > 1:
        for seg in segments[1:6]:
            siblings.append(_parse_single(seg, attempts))

    multi = len(segments) > 1
    if primary.is_unresolved():
        status = "unresolved"
        conf = 0.15
    elif siblings and any(s.is_unresolved() for s in siblings):
        status = "needs_review"
        conf = 0.45
        notes.append("multi_claim_partial_unresolved")
    else:
        status = "parsed"
        conf = 0.72 if primary.root.kind == "atom" else 0.6

    # Long free-form → force needs_review even if a rule matched a substring
    if len(raw) > 160 and status == "parsed":
        status = "needs_review"
        conf = min(conf, 0.5)
        notes.append("long_text_requires_review")

    return ParseResult(
        status=status,
        confidence=conf,
        ast=primary,
        attempts=attempts,
        notes=notes,
        multi_claim=multi,
        sibling_asts=siblings,
    )
