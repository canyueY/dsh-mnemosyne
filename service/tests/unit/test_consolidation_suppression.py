"""F6: a rule summary inherits its source's existing retrieval restrictions."""

from contextlib import closing
from datetime import datetime, timedelta, timezone

import pytest

from cognitive_memory.cognition.consolidate import consolidate_observation
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryUpdateIn, ObservationIn, SearchQuery
from cognitive_memory.events.bus import EventBus
from cognitive_memory.retrieval.pipeline import run_retrieve
from cognitive_memory.storage.db import Database


EXPIRED = "2020-01-01T00:00:00Z"
TEXT = "蓝色试验箱临时封签"


@pytest.fixture
def service(tmp_path):
    with closing(Database(tmp_path / "memory.db")) as db:
        db.ensure_schema()
        yield MemoryService(db, EventBus())


def seed(service, *, kind="user_statement", **kwargs):
    obs = service.capture_observation(ObservationIn(source_kind=kind, content=TEXT))
    source = service.propose_memory(MemoryProposeIn(content=TEXT, source_ids=[obs.id], **kwargs))
    return obs.id, source


def current_ids(service):
    pack = run_retrieve(service, query=TEXT, force=True, mode="current")
    return {row["id"] for key in ("items", "fragments") for row in pack.get(key, [])}


@pytest.mark.parametrize("summary_first", [False, True])
def test_rule_summary_inherits_expiry_in_either_order(service, summary_first):
    oid, source = seed(service)
    if summary_first:
        summary = consolidate_observation(service, oid)
    service.update_memory(source.id, MemoryUpdateIn(expires_at=EXPIRED))
    if not summary_first:
        summary = consolidate_observation(service, oid)

    assert service.get_memory(summary)["expires_at"] == EXPIRED
    assert summary not in current_ids(service)
    assert summary in {row.id for row in service.search(SearchQuery(query=TEXT, mode="historical"))}


@pytest.mark.parametrize("summary_first", [False, True])
def test_rule_summary_does_not_revive_after_source_invalidation(service, summary_first):
    oid, source = seed(service, kind="system")
    if summary_first:
        summary = consolidate_observation(service, oid)
    service.update_memory(source.id, MemoryUpdateIn(status="invalidated"))
    if not summary_first:
        summary = consolidate_observation(service, oid)

    assert service.get_memory(summary)["status"] == "invalidated"
    assert summary not in current_ids(service)
    assert consolidate_observation(service, oid) == summary


def test_earliest_expiry_wins_and_clear_does_not_revive_summary(service):
    later = (datetime.now(timezone.utc) + timedelta(days=20)).isoformat()
    oid, source = seed(service, expires_at=later)
    summary = consolidate_observation(service, oid)
    assert service.get_memory(summary)["expires_at"] == later
    service.update_memory(source.id, MemoryUpdateIn(expires_at=EXPIRED))
    service.update_memory(source.id, MemoryUpdateIn(expires_at=None))
    assert service.get_memory(summary)["expires_at"] == EXPIRED


def test_hard_forget_before_rule_summary_protects_system_observation(service):
    oid, source = seed(service, kind="system")
    service.forget_memory(source.id, hard=True)
    summary = consolidate_observation(service, oid)
    assert service.get_memory(summary)["status"] == "invalidated"
    assert summary not in current_ids(service)


def test_legacy_summary_stays_out_of_current_results_without_read_writes(service):
    oid, source = seed(service)
    summary = consolidate_observation(service, oid)
    service.update_memory(source.id, MemoryUpdateIn(expires_at=EXPIRED))
    with service.db.transaction() as conn:
        conn.execute("UPDATE memories SET expires_at=NULL WHERE id=?", (summary,))
    related = service.propose_memory(MemoryProposeIn(content="另一条记忆"))
    service.link_memories(from_id=related.id, to_id=summary, relation="depends_on")
    before = service.get_memory(summary)
    assert summary not in current_ids(service)
    historical = service.search(SearchQuery(query=TEXT, mode="historical"))
    assert next(row for row in historical if row.id == summary).expires_at == EXPIRED
    assert service.query_related_for_context([related.id]) == []
    assert service.get_memory(summary) == before


def test_scope_is_limited_to_same_bank_rule_summaries(service):
    oid, source = seed(service)
    summary = consolidate_observation(service, oid)
    other_bank = service.propose_memory(MemoryProposeIn(
        type="semantic", content=TEXT, source_ids=[oid], bank_id="projects",
    ))
    unrelated_episode = service.propose_memory(MemoryProposeIn(
        type="episodic", content=TEXT, source_ids=[oid],
    ))
    service.update_memory(other_bank.id, MemoryUpdateIn(status="invalidated"))
    assert service.get_memory(summary)["status"] == "candidate"
    service.update_memory(source.id, MemoryUpdateIn(status="invalidated"))
    assert service.get_memory(summary)["status"] == "invalidated"
    assert service.get_memory(unrelated_episode.id)["status"] == "candidate"
