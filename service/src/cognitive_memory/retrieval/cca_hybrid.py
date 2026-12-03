"""Opt-in, authorization-first RRF over channel callbacks; no network or storage."""
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Iterable, Mapping

from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.retrieval.fusion import lexical_score, rrf_fuse
from cognitive_memory.retrieval.semantic import EmbeddingProvider, EmbeddingSpace


@dataclass(frozen=True)
class Candidate:
    ref: str
    bank: str
    text: str
    valid_time: TimeInterval


def lexical_channel(query: str):
    def rank(rows: tuple[Candidate, ...]) -> list[str]:
        scores = [(row.ref, lexical_score(query, row.text)) for row in rows]
        return [ref for ref, score in sorted(scores, key=lambda row: (-row[1], row[0])) if score > 0]
    return rank


def embedding_channel(query: str, provider: EmbeddingProvider):
    def rank(rows: tuple[Candidate, ...]) -> list[str]:
        space = EmbeddingSpace(provider)
        vector = space.query(query)
        scores = [(row.ref, vector.similarity(space.document(row.text))) for row in rows]
        return [ref for ref, score in sorted(scores, key=lambda row: (-row[1], row[0])) if score > 0]
    return rank


def rank_authorized(candidates: Iterable[Candidate],
                    channels: Mapping[str, Callable[[tuple[Candidate, ...]], Iterable[str]]],
                    *, authorize: Callable[[Candidate], bool], recheck: Callable[[], bool],
                    at: datetime, k: int, limit: int, candidate_budget: int,
                    per_channel_budget: int,
                    advisory_channels: frozenset[str] = frozenset()) -> tuple[tuple[str, float], ...] | None:
    if min(k, limit, candidate_budget, per_channel_budget) < 1 or at.utcoffset() is None:
        raise ValueError("invalid ranking policy")
    kept: dict[str, Candidate] = {}
    for i, row in enumerate(candidates, 1):
        if i > candidate_budget:
            raise ValueError("candidate budget exceeded")
        if not authorize(row) or row.valid_time.contains(at) is not True:
            continue
        if row.ref in kept:
            raise ValueError("duplicate authorized candidate reference")
        kept[row.ref] = row
    if not advisory_channels <= channels.keys():
        raise ValueError("unknown advisory channel")
    if not kept:
        return () if recheck() else None
    snapshot = tuple(kept.values())
    def read_ranks(name):
        ranks = []
        for i, ref in enumerate(channels[name](snapshot), 1):
            if i > per_channel_budget:
                raise ValueError("channel rank budget exceeded")
            if ref in kept:
                ranks.append(ref)
        return list(dict.fromkeys(ranks))

    primary_rankings = []
    for name in sorted(channels.keys() - advisory_channels):
        if not recheck():
            return None
        primary_rankings.append(read_ranks(name))
    fused = rrf_fuse(primary_rankings, k=k)
    primary = sorted(fused.items(), key=lambda entry: (-entry[1], entry[0]))
    result = primary
    if len(primary) < limit:
        advisory_rankings = []
        for name in sorted(advisory_channels):
            if not recheck():
                return None
            try:
                advisory_rankings.append(read_ranks(name))
            except Exception:
                # Optional channels cannot discard the completed primary ranking.
                continue
        advisory = rrf_fuse(advisory_rankings, k=k)
        tail = sorted(((key, score) for key, score in advisory.items() if key not in fused),
                      key=lambda entry: (-entry[1], entry[0]))
        result = primary + tail
    selected = tuple(result[:limit])
    if not recheck() or not all(authorize(kept[ref]) for ref, _ in selected) or not recheck():
        return None
    return selected
