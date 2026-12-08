"""Bounded, deterministic lexical recall with a multi-cue recognition fallback."""
from datetime import datetime
import re
import sqlite3
import unicodedata

from cognitive_memory.cognition.memory_greenlane import quote_span


class CueInvertedIndex:
    """SQLite-backed inverted cue index for sub-millisecond TOT prefiltering at 100K+ scale."""

    def __init__(self, db_path: str = ":memory:"):
        self._conn = sqlite3.connect(db_path)
        self._conn.execute("CREATE TABLE IF NOT EXISTS cue_idx(cue_key TEXT NOT NULL, ref TEXT NOT NULL)")
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_cue_key ON cue_idx(cue_key)")

    def index_sources(self, sources) -> int:
        rows = []
        for ref, (_, metadata) in sources.items():
            stored = metadata.get("n3_clues") if isinstance(metadata, dict) else None
            if not isinstance(stored, dict):
                continue
            for name in ("scene", "encoding_context"):
                val = stored.get(name)
                if isinstance(val, str) and val.strip():
                    rows.append((f"{name}:{normalized(val)}", ref))
            for name in ("entities", "roles"):
                vals = stored.get(name)
                if isinstance(vals, list):
                    for v in vals:
                        if isinstance(v, str) and v.strip():
                            rows.append((f"{name}:{normalized(v)}", ref))
        with self._conn:
            self._conn.execute("DELETE FROM cue_idx")
            self._conn.executemany("INSERT INTO cue_idx(cue_key, ref) VALUES (?, ?)", rows)
        return len(rows)

    def prefilter(self, clues, *, min_cues: int = 2) -> list[str]:
        keys = []
        for name, expected in (("scene", getattr(clues, "scene", None)),
                               ("encoding_context", getattr(clues, "encoding_context", None))):
            if isinstance(expected, str) and expected.strip():
                keys.append(f"{name}:{normalized(expected)}")
        for name, expected in (("entities", getattr(clues, "entities", None)),
                               ("roles", getattr(clues, "roles", None))):
            if expected:
                for v in expected:
                    if isinstance(v, str) and v.strip():
                        keys.append(f"{name}:{normalized(v)}")
        if not keys:
            return []
        placeholders = ",".join("?" for _ in keys)
        sql = (f"SELECT ref FROM cue_idx WHERE cue_key IN ({placeholders}) "
               "GROUP BY ref HAVING COUNT(DISTINCT cue_key) >= ?")
        return [row[0] for row in self._conn.execute(sql, (*keys, min_cues)).fetchall()]

    def close(self) -> None:
        self._conn.close()


def _recency_ts(metadata) -> float:
    if not isinstance(metadata, dict):
        return 0.0
    stored = metadata.get("n3_clues") if isinstance(metadata.get("n3_clues"), dict) else {}
    for raw in (stored.get("event_at"), metadata.get("updated_at"), metadata.get("created_at")):
        if isinstance(raw, (int, float)):
            return float(raw)
        at = _event_time(raw)
        if at is not None:
            return at.timestamp()
    return 0.0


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


def recall(sources, *, query, clues, limit, cue_index: CueInvertedIndex | None = None):
    query_terms = terms(query)
    if cue_index is not None:
        # Fast-path: check primary lexical only if small or fall back to indexed recognition candidates
        primary = [(lexical_score(query_terms, text), ref) for ref, (text, _) in sources.items()] if len(sources) <= 256 else []
        hits = [(score, 0.0, ref, ()) for score, ref in primary if score >= 0.5]
        route = "primary"
        if not hits:
            route = "recognition"
            cand_refs = cue_index.prefilter(clues, min_cues=2)
            for ref in cand_refs:
                if ref not in sources:
                    continue
                _, metadata = sources[ref]
                matched = matched_cues(clues, metadata)
                if len(matched) >= 2:
                    hits.append((len(matched), _recency_ts(metadata), ref, matched))
    else:
        primary = [(lexical_score(query_terms, text), ref) for ref, (text, _) in sources.items()]
        hits = [(score, 0.0, ref, ()) for score, ref in primary if score >= 0.5]
        route = "primary"
        if not hits:
            route = "recognition"
            for ref, (_, metadata) in sources.items():
                matched = matched_cues(clues, metadata)
                if len(matched) >= 2:
                    hits.append((len(matched), _recency_ts(metadata), ref, matched))
    cards = []
    for _, _, ref, matched in sorted(hits, key=lambda hit: (-hit[0], -hit[1], hit[2]))[:limit]:
        text, _ = sources[ref]
        cards.append({"source_ref": ref, "quote": quote_span(ref, text, 0, min(len(text), 240)),
                      "matched_cues": matched, "requires_confirmation": route == "recognition"})
    return {"route": route, "cards": cards, "primary_hit_count": sum(score >= .5 for score, _ in primary)}
