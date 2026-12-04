"""Permission-scoped MCRE channels and final context assembly."""
from collections import OrderedDict, defaultdict
from contextlib import closing
from threading import Lock
import re
import sqlite3

from cognitive_memory.identity.grants import AgentAccessError
from cognitive_memory.retrieval.dream_rules import digest, source_spans
from cognitive_memory.retrieval.dream_store import scoped_cards
from cognitive_memory.retrieval.fusion import rrf_fuse
from cognitive_memory.retrieval.mcre_compiler import compile_grounded_dreaming
from cognitive_memory.retrieval.mcre_models import BGE_REVISION, TOKENIZER_VERSION, embed, tokenizer_file
from cognitive_memory.retrieval.mcre_sources import require_grant, scenario_scope, sources_for_bank


def lexical_rankings(query, sessions):
    tokens = tuple(dict.fromkeys(re.findall(r"[^\W_]+", query.casefold())))[:32]
    if not tokens:
        return {}
    match = " OR ".join(f'"{word}"' for word in tokens)
    with closing(sqlite3.connect(":memory:")) as index:
        index.execute("CREATE VIRTUAL TABLE scoped USING fts5(session UNINDEXED, granularity UNINDEXED, text)")
        entries = []
        for session, items in sessions.items():
            texts = list(dict.fromkeys(item.observation.text for item in items))
            entries.append((session, "session", "\n".join(texts)))
            entries.extend((session, "turn", text) for text in texts)
            entries.extend((session, "atomic", quote) for quote in dict.fromkeys(
                span.quote for item in items for span in source_spans(item.observation) if span.literals))
        index.executemany("INSERT INTO scoped VALUES (?,?,?)", entries)
        return {
            name: list(dict.fromkeys(row[0] for row in index.execute(
                "SELECT session FROM scoped WHERE scoped MATCH ? AND granularity=? "
                "ORDER BY bm25(scoped), session, rowid LIMIT 120", (match, name)
            )))
            for name in ("turn", "session", "atomic")
        }


_vectors = OrderedDict()
_vectors_lock = Lock()


def document_vectors(model_dir, grant_scope, sources):
    keys = {
        oid: (model_dir, grant_scope, item.revision, TOKENIZER_VERSION, BGE_REVISION)
        for oid, item in sources.items()
    }
    result = {}
    with _vectors_lock:
        for oid, key in keys.items():
            if key in _vectors:
                result[oid] = _vectors[key]
                _vectors.move_to_end(key)
    misses = [oid for oid in keys if oid not in result]
    for start in range(0, len(misses), 32):
        batch = misses[start:start + 32]
        vectors = embed(model_dir, [sources[oid].observation.text for oid in batch])
        with _vectors_lock:
            for oid, vector in zip(batch, vectors, strict=True):
                result[oid] = vector
                _vectors[keys[oid]] = vector
            while len(_vectors) > 1024:
                _vectors.popitem(last=False)
    return result


def rank(query, sources, *, model_dir, grant_scope, session_limit):
    sessions = defaultdict(list)
    for item in sources.values():
        sessions[item.observation.session_id].append(item)
    rankings = lexical_rankings(query, sessions)
    if sources:
        query_vector = embed(model_dir, ["Represent this sentence for searching relevant passages: " + query])[0]
        vectors = document_vectors(model_dir, grant_scope, sources)
        similarities = {}
        for session, items in sessions.items():
            similarities[session] = max(
                sum(lhs * rhs for lhs, rhs in zip(
                    query_vector,
                    vectors[item.observation.obs_id], strict=True,
                ))
                for item in items
            )
        rankings["dense"] = sorted(sessions, key=lambda session: (-similarities[session], session))[:150]
    scores = rrf_fuse(list(rankings.values()))
    return (
        sorted(scores, key=lambda session: (-scores[session], session))[:session_limit],
        {name: len(rows) for name, rows in rankings.items()},
    )


def retrieve(db, *, agent_id, token, bank, task_id, query, token_budget, model_dir, tokenizer_path):
    if not 1 <= token_budget <= 4096:
        raise ValueError("token_budget must be between 1 and 4096")
    with db.transaction() as conn:
        grant = require_grant(db, agent_id, token, bank, "memory.read")
        scope = scenario_scope(db, grant, task_id, bank)
        sources = sources_for_bank(conn, bank, scope=scope)
        session_limit = min(10, max(0, int(scope[1].get("context_budget") or 0)))
        stamp = grant.id, grant.revision
    tokenizer = tokenizer_file(tokenizer_path)
    session_order, channels = rank(
        query, sources, model_dir=model_dir, grant_scope=(str(db.path), bank, *stamp, task_id),
        session_limit=session_limit,
    )
    with db.transaction() as conn:
        current = require_grant(db, agent_id, token, bank, "memory.read")
        if (current.id, current.revision) != stamp:
            raise AgentAccessError("grant revision changed", code="grant_denied")
        fresh_scope = scenario_scope(db, current, task_id, bank)
        fresh_sources = sources_for_bank(conn, bank, scope=fresh_scope)
        if fresh_sources != sources or fresh_scope[1] != scope[1]:
            raise AgentAccessError("source revision changed", code="scope_changed")
        selected = {oid: item for oid,item in fresh_sources.items() if item.observation.session_id in session_order}
        turns = [
            {"observation_id": oid, "session_id": item.observation.session_id,
             "turn_index": item.observation.turn_index, "content": item.observation.text,
             "recorded_at": item.observation.recorded_at, "role": item.observation.role}
            for oid, item in selected.items()
        ]
        from datetime import datetime, timezone

        result = compile_grounded_dreaming(
            turns, cards=scoped_cards(conn, bank, selected), session_order=session_order,
            question=query, query_as_of=datetime.now(timezone.utc).isoformat(), token_budget=token_budget,
            count_tokens=lambda value: len(tokenizer.encode(value, add_special_tokens=False).ids),
        )
        result["source_anchors"] = [
            {
                "observation_id": oid, "session_id": selected[oid].observation.session_id,
                "turn_index": turn, "char_start": start, "char_end": end,
                "quote_sha256": digest(selected[oid].observation.text[start:end]),
                **({"artifact": selected[oid].source_locator} if selected[oid].source_locator else {}),
            }
            for oid, turn, start, end in result["evidence_refs"]
        ]
        if result["context_tokens"] > token_budget:
            raise ValueError("compiled evidence exceeds budget")
    result.update(
        ok=True, channel_counts=channels, embedding_model="BAAI/bge-small-en-v1.5",
        embedding_revision=BGE_REVISION, tokenizer_version=TOKENIZER_VERSION,
        grant_revision=stamp[1], llm_calls=0,
    )
    return result
