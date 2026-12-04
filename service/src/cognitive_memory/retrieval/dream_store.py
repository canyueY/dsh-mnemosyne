"""Rule-only Grounded Dreaming. Derived relations never become evidence roots."""
from collections import Counter, defaultdict
import json
from uuid import uuid4

from cognitive_memory.identity.grants import audit
from cognitive_memory.retrieval.dream_rules import (
    AtomicFactLedger, EntityTimelineRollup, EvidenceRef, SpanCandidate,
    digest, literal_values, month_bucket, source_spans, terms,
)
from cognitive_memory.retrieval.mcre_sources import require_grant, sources_for_bank


def propose(sources):
    spans = [span for item in sources.values() for span in source_spans(item.observation)]
    roots = set()
    unique = []
    for span in spans:
        if not span.literals:
            continue
        item = sources[span.ref.obs_id]
        if item.source_locator:
            identity = (item.root_id, " ".join(span.quote.casefold().split()))
            if identity in roots:
                continue
            roots.add(identity)
        unique.append(span)
    spans = unique
    frequency = Counter(word for span in spans for word in terms(span.quote))
    cards, groups = [], defaultdict(dict)
    for span in spans:
        entity = max(terms(span.quote), key=lambda word: (frequency[word], len(word), word))
        cards.append(AtomicFactLedger(entity, span))
        source = sources[span.ref.obs_id].observation
        month = month_bucket(span.quote, source.recorded_at)
        if month:
            groups[entity, month].setdefault(source.session_id, span)
    for (entity, month), per_session in groups.items():
        if len(per_session) >= 2:
            cards.append(EntityTimelineRollup(entity, month, tuple(list(per_session.values())[:4])))
    return cards


class RejectedCard(ValueError):
    pass


def validate(card, sources, bank):
    if isinstance(card, AtomicFactLedger):
        kind, bucket, spans = "AtomicFactLedger", None, (card.span,)
    elif isinstance(card, EntityTimelineRollup):
        kind, bucket, spans = "EntityTimelineRollup", card.time_bucket, card.spans
        if not bucket or len(spans) != len({s.ref.session_id for s in spans}) or not 2 <= len(spans) <= 4:
            raise RejectedCard("invalid_timeline")
    else:
        raise RejectedCard("derived_root")
    lineage = []
    permission = {bank}
    seen = set()
    for span in spans:
        ref = span.ref
        item = sources.get(ref.obs_id)
        if item is None or item.observation.kind != "Observation" or not item.observation.active:
            raise RejectedCard("source_unavailable")
        source = item.observation
        permission &= source.grants
        if source.bank_id != bank or not permission:
            raise RejectedCard("permission_intersection")
        if ref in seen or ref.session_id != source.session_id or not 0 <= ref.char_start < ref.char_end <= len(source.text):
            raise RejectedCard("bad_offset")
        seen.add(ref)
        quote = source.text[ref.char_start:ref.char_end]
        if quote != span.quote or digest(quote) != ref.quote_sha256:
            raise RejectedCard("bad_quote")
        if span.literals != literal_values(quote) or card.entity_key not in terms(quote):
            raise RejectedCard("ungrounded_literal")
        if not any(candidate.ref == ref for candidate in source_spans(source)):
            raise RejectedCard("not_source_span")
        if bucket and bucket != month_bucket(quote, source.recorded_at):
            raise RejectedCard("ungrounded_date")
        lineage.append((span, item))
    return kind, bucket, lineage


def _persist(conn, bank, grant, cards, sources):
    run = "drm_" + uuid4().hex
    conn.execute(
        "INSERT INTO dream_runs(run_id,bank_id,agent_id,grant_id,grant_revision,status,cards_created,cards_rejected) "
        "VALUES (?,?,?,?,?,'COMMITTED',0,0)",
        (run, bank, grant.agent_id, grant.id, grant.revision),
    )
    created = rejected = 0
    for card in cards:
        try:
            kind, bucket, lineage = validate(card, sources, bank)
        except RejectedCard:
            rejected += 1
            continue
        card_id = "drc_" + uuid4().hex
        conn.execute(
            "INSERT INTO derived_cards(card_id,run_id,bank_id,kind,entity_key,time_bucket) VALUES (?,?,?,?,?,?)",
            (card_id, run, bank, kind, card.entity_key, bucket),
        )
        conn.executemany(
            "INSERT INTO derived_card_sources(card_id,obs_id,memory_id,root_source_id,session_id,char_start,char_end,"
            "quote_sha256,source_revision) VALUES (?,?,?,?,?,?,?,?,?)",
            [(card_id, span.ref.obs_id, item.memory_id, item.root_id, span.ref.session_id,
              span.ref.char_start, span.ref.char_end, span.ref.quote_sha256, item.revision)
             for span, item in lineage],
        )
        created += 1
    conn.execute("UPDATE dream_runs SET cards_created=?,cards_rejected=? WHERE run_id=?", (created, rejected, run))
    return {"run_id": run, "cards_created": created, "cards_rejected": rejected, "llm_calls": 0}


class _PreviewRollback(Exception):
    def __init__(self, result):
        self.result = result


def run_dream(db, **options):
    try:
        return _run_dream(db, **options)
    except _PreviewRollback as preview:
        return preview.result


def _run_dream(db, *, agent_id, token, bank, task_id, dry_run=False, rollback_id=None, if_changed=False):
    from cognitive_memory.retrieval.mcre_sources import scenario_scope

    with db.transaction() as conn:
        grant = require_grant(db, agent_id, token, bank, "memory.write", audit=not (dry_run or if_changed))
        if "memory.read" not in grant.permissions:
            raise PermissionError("read access required")
        if rollback_id:
            row = conn.execute(
                "SELECT run_id FROM dream_runs WHERE run_id=? AND agent_id=? AND bank_id=?",
                (rollback_id, agent_id, bank),
            ).fetchone()
            if not row:
                raise PermissionError("run unavailable")
            conn.execute("UPDATE dream_runs SET status='ROLLED_BACK' WHERE run_id=?", (rollback_id,))
            changed = conn.execute(
                "UPDATE derived_cards SET status='ROLLED_BACK' WHERE run_id=? AND status<>'ROLLED_BACK'", (rollback_id,)
            ).rowcount
            return {"run_id": rollback_id, "rolled_back": changed, "llm_calls": 0}
        scope = scenario_scope(db, grant, task_id, bank)
        sources = sources_for_bank(conn, bank, scope=scope)
        checkpoint = None
        if if_changed:
            checkpoint = digest(json.dumps(["dream_idle", bank, agent_id, task_id], ensure_ascii=False))
            version = digest(json.dumps([grant.id, grant.revision, sorted(
                (oid, item.revision) for oid, item in sources.items()
            )], ensure_ascii=False))
            prior = conn.execute(
                "SELECT response_json FROM idempotency_keys WHERE scope='dream_idle' AND key=?",
                (checkpoint,),
            ).fetchone()
            if prior and json.loads(prior[0]) == version:
                return {"skipped": "unchanged", "llm_calls": 0}
            if not sources:
                return {"skipped": "no_sources", "llm_calls": 0}
            audit(db, agent_id=grant.agent_id, action="access", decision="allow", resource="dream_idle",
                  detail={"permission": "memory.write", "bank": bank, "grant_id": grant.id})
        cards = propose(sources)
        if dry_run:
            rejected = 0
            for card in cards:
                try:
                    validate(card, sources, bank)
                except RejectedCard:
                    rejected += 1
            raise _PreviewRollback({"dry_run": True, "cards_proposed": len(cards),
                                    "cards_rejected": rejected, "llm_calls": 0})
        result = _persist(conn, bank, grant, cards, sources)
        if checkpoint:
            conn.execute(
                """INSERT INTO idempotency_keys(key,scope,response_json,created_at)
                   VALUES (?,'dream_idle',?,CURRENT_TIMESTAMP)
                   ON CONFLICT(key) DO UPDATE SET response_json=excluded.response_json""",
                (checkpoint, json.dumps(version)),
            )
        return result


def scoped_cards(conn, bank, sources):
    rows = conn.execute(
        """SELECT c.card_id, c.kind, c.entity_key, c.time_bucket, s.*
           FROM derived_cards c JOIN derived_card_sources s USING(card_id)
           WHERE c.bank_id=? AND c.status='ACTIVE' ORDER BY c.card_id,s.obs_id,s.char_start""", (bank,)
    )
    groups = defaultdict(list)
    for row in rows:
        groups[row["card_id"]].append(row)
    result = []
    for edges in groups.values():
        head = edges[0]
        evidence = []
        for edge in edges:
            item = sources.get(edge["obs_id"])
            if item is None or item.revision != edge["source_revision"]:
                break
            source = item.observation
            start, end = edge["char_start"], edge["char_end"]
            if not 0 <= start < end <= len(source.text):
                break
            text = source.text[start:end]
            ref = EvidenceRef(source.obs_id, edge["session_id"], start, end, edge["quote_sha256"])
            if digest(text) != ref.quote_sha256 or ref.session_id != source.session_id:
                break
            evidence.append((SpanCandidate(ref, text, literal_values(text)), source))
        else:
            result.append({"kind": head["kind"], "time_bucket": head["time_bucket"], "evidence": evidence})
    return result
