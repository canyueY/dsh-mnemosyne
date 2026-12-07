"""Protect verbatim Observation spans in an N3 compression preview."""
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite


@dataclass(frozen=True)
class Quote:
    source_ref: str
    source_sha256: str
    char_start: int
    char_end: int
    text: str
    greenlane_protected: bool


def is_protected(metadata):
    weight = metadata.get("event_weight")
    return (metadata.get("greenlane_protected") is True or metadata.get("key_decision") is True
            or type(weight) in {int, float} and isfinite(weight) and 0.8 <= weight <= 1)


def quote_span(source_ref, content, start, end, *, protected=False):
    if not 0 <= start < end <= len(content):
        raise ValueError("invalid_quote_offsets")
    return Quote(source_ref, sha256(content.encode()).hexdigest(), start, end, content[start:end], protected)


def compression_preview(sources, wrappers, *, char_budget):
    """Pack mandatory spans first. Budget failure never substitutes a summary."""
    protected, optional = [], []
    for ref, (content, metadata) in sources.items():
        if is_protected(metadata):
            spans = metadata.get("greenlane_spans", [[0, len(content)]])
            if (not isinstance(spans, list) or not 1 <= len(spans) <= 16
                    or any(not isinstance(s, list) or len(s) != 2
                           or any(type(offset) is not int for offset in s) for s in spans)):
                raise ValueError("invalid_protected_spans")
            for start, end in sorted({tuple(pair) for pair in spans}):
                protected.append(quote_span(ref, content, start, end, protected=True))
        else:
            optional.append(quote_span(ref, content, 0, min(160, len(content))))
    mandatory_chars = sum(len(item.text) for item in protected)
    rejected = []
    for replacement in wrappers:
        key = (replacement.source_ref, replacement.char_start, replacement.char_end, replacement.text)
        if not any(key == (q.source_ref, q.char_start, q.char_end, q.text) for q in protected + optional):
            rejected.append(replacement.source_ref)
    if mandatory_chars > char_budget:
        return {"status": "protected_budget_exceeded", "required_chars": mandatory_chars,
                "quotes": [], "rejected_replacements": sorted(set(rejected)), "can_compile": False}
    remaining = char_budget - mandatory_chars
    quotes = list(protected)
    for item in optional:
        if len(item.text) <= remaining:
            quotes.append(item)
            remaining -= len(item.text)
    return {"status": "replacement_rejected" if rejected else "ready", "required_chars": mandatory_chars,
            "quotes": quotes, "rejected_replacements": sorted(set(rejected)), "can_compile": not rejected}
