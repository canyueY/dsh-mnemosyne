"""Bounded, deterministic lexical recall with a multi-cue recognition fallback."""
from datetime import datetime
import re
import unicodedata

from cognitive_memory.cognition.memory_greenlane import quote_span


def normalized(text):
    return unicodedata.normalize("NFKC", text).casefold().strip()


def terms(text):
    return set(re.findall(r"[^\W\u3400-\u9fff]+|[\u3400-\u9fff]{1,2}", normalized(text)))


def lexical_score(query_terms, text):
    folded = normalized(text)
    word_tokens = terms(folded)
    return sum((word in folded if re.search(r"[\u3400-\u9fff]", word) else word in word_tokens)
               for word in query_terms) / len(query_terms) if query_terms else 0


def _event_time(value):
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return at if at.utcoffset() is not None else None
    except (ValueError, AttributeError):
        return None


def matched_cues(clues, metadata):
    stored = metadata.get("n3_clues")
    if not isinstance(stored, dict):
        return ()
    matches = []
    event = _event_time(stored.get("event_at"))
    if clues.time_start and event and clues.time_start <= event < clues.time_end:
        matches.append("time")
    for name, expected in (("scene", clues.scene), ("encoding_context", clues.encoding_context)):
        actual = stored.get(name)
        if expected and isinstance(actual, str) and normalized(expected) == normalized(actual):
            matches.append(name)
    for name, expected in (("entities", clues.entities), ("roles", clues.roles)):
        actual = stored.get(name)
        if expected and isinstance(actual, list) and ({normalized(v) for v in expected}
                & {normalized(v) for v in actual if isinstance(v, str)}):
            matches.append(name)
    return tuple(matches)


def recall(sources, *, query, clues, limit):
    query_terms = terms(query)
    primary = [(lexical_score(query_terms, text), ref) for ref, (text, _) in sources.items()]
    hits = [(score, ref, ()) for score, ref in primary if score >= 0.5]
    route = "primary"
    if not hits:
        route = "recognition"
        for ref, (_, metadata) in sources.items():
            matched = matched_cues(clues, metadata)
            if len(matched) >= 2:
                hits.append((len(matched), ref, matched))
    cards = []
    for _, ref, matched in sorted(hits, key=lambda hit: (-hit[0], hit[1]))[:limit]:
        text, _ = sources[ref]
        cards.append({"source_ref": ref, "quote": quote_span(ref, text, 0, min(len(text), 240)),
                      "matched_cues": matched, "requires_confirmation": route == "recognition"})
    return {"route": route, "cards": cards, "primary_hit_count": sum(score >= .5 for score, _ in primary)}
