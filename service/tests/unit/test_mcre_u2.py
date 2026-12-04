from cognitive_memory.retrieval.mcre_u2 import lexical_rankings
from cognitive_memory.retrieval.dream_rules import SourceObservation
from cognitive_memory.retrieval.mcre_sources import GroundedSource


def _source(oid, text):
    return GroundedSource(
        SourceObservation(oid, "personal", oid, 0, text, "2025-01-01", "user", frozenset({"personal"})),
        "mem-" + oid, oid, "r1",
    )


def test_mcre_uses_or_channels_without_a_lexical_and_gate():
    items = {
        "first": [_source("first", "Our greenhouse grew 12 orchids in March.")],
        "second": [_source("second", "The fern shipments arrived yesterday.")],
    }
    rankings = lexical_rankings("orchids shipments", items)
    assert set(rankings["turn"]) == {"first", "second"}
    assert set(rankings["session"]) == {"first", "second"}
    assert rankings["atomic"] == ["first"]
