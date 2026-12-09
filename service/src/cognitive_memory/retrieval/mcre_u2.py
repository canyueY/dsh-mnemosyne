"""Permission-scoped MCRE channels and final context assembly."""
from collections import OrderedDict, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from threading import Lock
import re
import sqlite3

from cognitive_memory.identity.grants import AgentAccessError
from cognitive_memory.retrieval.b2_turn_window import bm25_order, fuse_turns, pack_turns, source_order
from cognitive_memory.retrieval.local_bge import BGE_NAME as CHINESE_BGE, LocalBgeEmbedding
from cognitive_memory.retrieval.dream_rules import digest, source_spans
from cognitive_memory.retrieval.dream_store import scoped_cards
from cognitive_memory.retrieval.fusion import rrf_fuse
from cognitive_memory.retrieval.mcre_compiler import compile_grounded_dreaming
from cognitive_memory.retrieval.mcre_models import BGE_REVISION, TOKENIZER_VERSION, embed, tokenizer_file
from cognitive_memory.retrieval.mcre_sources import require_grant, scenario_scope, sources_for_bank


_ENGLISH_BGE = "bge-small-en-v1.5"
_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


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


def document_vectors(model_dir, grant_scope, sources, *, revision=BGE_REVISION, encode_batch=None):
    if encode_batch is None:
        def encode_batch(texts):
            return embed(model_dir, texts)
    keys = {
        oid: (model_dir, grant_scope, item.revision, TOKENIZER_VERSION, revision)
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
        vectors = encode_batch([sources[oid].observation.text for oid in batch])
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
        query_vector = embed(model_dir, [_QUERY_PREFIX + query])[0]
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


def _retrieve_b2(query, sources, *, model_dir, model_name, grant_scope, session_limit,
                 as_of, token_budget, count_tokens):
    order = source_order(sources)
    chinese = model_name == CHINESE_BGE
    revision = LocalBgeEmbedding.version if chinese else BGE_REVISION
    ranking = []
    if order and session_limit:
        lexical = bm25_order(query, sources, order, chinese=chinese)
        if chinese:
            provider = LocalBgeEmbedding(model_dir)
            query_vector = provider.embed_query(query)

            def encode_batch(texts):
                return [provider.embed_document(text) for text in texts]
        else:
            query_vector = embed(model_dir, [_QUERY_PREFIX + query])[0]
            encode_batch = None
        vectors = document_vectors(model_dir, grant_scope, sources, revision=revision, encode_batch=encode_batch)
        ranking = fuse_turns(lexical, order, query_vector, vectors)
    result = pack_turns(
        sources, order, ranking, query=query, as_of=as_of, token_budget=token_budget,
        session_limit=session_limit, count_tokens=count_tokens,
    )
    return result, {"bm25": len(ranking), "dense": len(ranking)}, revision


def retrieve(db, *, agent_id, token, bank, task_id, query, token_budget, model_dir, tokenizer_path,
             retrieval_mode="legacy", model_name=_ENGLISH_BGE):
    if not 1 <= token_budget <= 4096:
        raise ValueError("token_budget must be between 1 and 4096")
    if retrieval_mode not in ("legacy", "b2") or model_name not in (_ENGLISH_BGE, CHINESE_BGE):
        raise ValueError("invalid MCRE retrieval configuration")
    with db.transaction() as conn:
        grant = require_grant(db, agent_id, token, bank, "memory.read")
        scope = scenario_scope(db, grant, task_id, bank)
        sources = sources_for_bank(conn, bank, scope=scope)
        scope_limit = max(0, int(scope[1].get("context_budget") or 0))
        session_limit = scope_limit if retrieval_mode == "b2" else min(10, scope_limit)
        stamp = grant.id, grant.revision
    tokenizer = tokenizer_file(tokenizer_path)

    def count_tokens(value):
        return len(tokenizer.encode(value, add_special_tokens=False).ids)

    grant_scope = str(db.path), bank, *stamp, task_id
    if retrieval_mode == "b2":
        result, channels, revision = _retrieve_b2(
            query, sources, model_dir=model_dir, model_name=model_name, grant_scope=grant_scope,
            session_limit=session_limit, as_of=datetime.now(timezone.utc).isoformat(),
            token_budget=token_budget, count_tokens=count_tokens,
        )
    else:
        session_order, channels = rank(
            query, sources, model_dir=model_dir, grant_scope=grant_scope, session_limit=session_limit,
        )
        model_name, revision = _ENGLISH_BGE, BGE_REVISION
    with db.transaction() as conn:
        current = require_grant(db, agent_id, token, bank, "memory.read")
        if (current.id, current.revision) != stamp:
            raise AgentAccessError("grant revision changed", code="grant_denied")
        fresh_scope = scenario_scope(db, current, task_id, bank)
        fresh_sources = sources_for_bank(conn, bank, scope=fresh_scope)
        if fresh_sources != sources or fresh_scope[1] != scope[1]:
            raise AgentAccessError("source revision changed", code="scope_changed")
        if retrieval_mode == "legacy":
            selected = {oid: item for oid, item in fresh_sources.items() if item.observation.session_id in session_order}
            turns = [
                {"observation_id": oid, "session_id": item.observation.session_id,
                 "turn_index": item.observation.turn_index, "content": item.observation.text,
                 "recorded_at": item.observation.recorded_at, "role": item.observation.role}
                for oid, item in selected.items()
            ]
            result = compile_grounded_dreaming(
                turns, cards=scoped_cards(conn, bank, selected), session_order=session_order,
                question=query, query_as_of=datetime.now(timezone.utc).isoformat(), token_budget=token_budget,
                count_tokens=count_tokens,
            )
        else:
            selected = fresh_sources
        result["source_anchors"] = [
            {
                "observation_id": oid, "session_id": selected[oid].observation.session_id,
                "turn_index": turn, "char_start": start, "char_end": end,
                "quote_sha256": digest(selected[oid].observation.text[start:end]),
                **({
                    "recorded_at": selected[oid].observation.recorded_at,
                    "speaker": selected[oid].speaker,
                } if retrieval_mode == "b2" else {}),
                **({"artifact": selected[oid].source_locator} if selected[oid].source_locator else {}),
            }
            for oid, turn, start, end in result["evidence_refs"]
        ]
        if result["context_tokens"] > token_budget:
            raise ValueError("compiled evidence exceeds budget")
    result.update(
        ok=True, channel_counts=channels, embedding_model=f"BAAI/{model_name}",
        embedding_revision=revision, tokenizer_version=TOKENIZER_VERSION,
        grant_revision=stamp[1], llm_calls=0,
    )
    return result
