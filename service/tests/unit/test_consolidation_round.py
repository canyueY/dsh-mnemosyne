from contextlib import closing
from hashlib import sha256
import sqlite3
from unittest.mock import patch

import pytest

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.cognition import consolidation_round as rounds
from cognitive_memory.core.service import ConflictError, MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryUpdateIn, ObservationIn
from cognitive_memory.evidence.object_store import EvidenceObjectStore
from cognitive_memory.events.bus import EventBus
from cognitive_memory.memory.banks import ensure_default_banks
from cognitive_memory.storage.db import Database


@pytest.fixture
def service(tmp_path):
    with closing(Database(tmp_path / "bank.db")) as db:
        db.ensure_schema()
        ensure_default_banks(db)
        yield MemoryService(db, EventBus())


def candidate(service, text, *, verified=True, bank="personal"):
    text = f"A喜欢{text}"
    obs = service.capture_observation(ObservationIn(source_kind="system", content=text))
    memory = service.propose_memory(MemoryProposeIn(content=text, source_ids=[obs.id], bank_id=bank))
    if verified:
        claims = ClaimStore(service.db)
        claim_id = claims.propose_from_text(text, bank_id=bank, source_memory_id=memory.id)["claim_id"]
        evidence = EvidenceObjectStore(service.db).create(
            source_type="observation", source_ref=obs.id, bank_id=bank,
            root_source_id=obs.id, validation_state="valid", provenance_status="complete",
            chain=[{"step": "fixture", "ref": obs.id}],
        )["evidence"]
        assert claims.attach_evidence(claim_id, evidence["id"], role="support")["ok"]
        result = claims.submit_verified(claim_id, evidence_refs=[evidence["id"]], actor="fixture")
        assert result["ok"], result.get("detail")
    return memory.id


def preview(service, **options):
    return rounds.preview(service, **({"bank": "personal", "limit": 8, "timeout": 20,
                                      "fail_limit": 2, "max_attempts": 3} | options))


def apply(service, plan):
    return rounds._apply_batch(service, plan, confirm=plan["round_id"])


def state(service, memory_id):
    return {k: v for k, v in service.get_memory(memory_id).items() if k not in {"version", "updated_at"}}


def test_confirmed_round_rollback_matches_all_business_fields(service):
    good = candidate(service, "甲工位存放手册")
    bad = candidate(service, "未经核验的乙工位", verified=False)
    other = candidate(service, "项目库的丙工位", bank="projects")
    before = {m: state(service, m) for m in (good, bad, other)}
    path = service.db.path
    service.db.close()
    original_sha = sha256(path.read_bytes()).hexdigest()
    with closing(Database(path, startup_read_only=True)) as readonly:
        plan = preview(MemoryService(readonly, EventBus()))
    assert sha256(path.read_bytes()).hexdigest() == original_sha
    assert [item["memory_id"] for item in plan["planned_promotions"]] == [good]
    assert plan["planned_promotions"][0]["evidence_ids"]
    assert plan["planned_discards"] == []
    assert plan["skip_reasons"] == {"no_rule": 1}
    with pytest.raises(ValueError, match="confirmed preview"):
        rounds._apply_batch(service, plan, confirm="")
    receipt = apply(service, plan)
    assert receipt["status_counts"] == {"promoted": 1}
    assert state(service, good)["status"] == "active"
    assert apply(service, plan)["results"] == receipt["results"]
    round_id = plan["round_id"]
    reversed_round = rounds._rollback_batch(service, round_id, confirm=round_id)
    assert reversed_round["execution_status"] == "rolled_back"
    assert {m: state(service, m) for m in before} == before
    assert service.get_memory(good)["version"] == 3
    assert apply(service, plan)["execution_status"] == "rolled_back"


def test_recheck_refuses_changed_target_and_revoked_evidence(service):
    changed = candidate(service, "内容修订前的记录")
    revoked = candidate(service, "来源会被撤销的记录")
    plan = preview(service)
    service.update_memory(changed, MemoryUpdateIn(content="修订后的记录"))
    ref = next(x["evidence_ids"][0] for x in plan["planned_promotions"] if x["memory_id"] == revoked)
    with service.db.transaction() as conn:
        conn.execute("UPDATE evidences SET validation_state='revoked' WHERE id=?", (ref,))
    receipt = apply(service, plan)
    assert receipt["skip_reasons"] == {"plan_preconditions_changed": 2}
    assert state(service, revoked)["status"] == "candidate"


def test_retry_and_circuit_breaker_are_durable_and_do_not_duplicate_promotion(service):
    ids = sorted(candidate(service, f"合成有效候选 {i}") for i in range(3))
    plan = preview(service, fail_limit=1)
    original = rounds.maybe_promote

    def fail_second(svc, memory_id):
        if memory_id == ids[1]:
            raise OSError("fixture failure")
        return original(svc, memory_id)

    with patch.object(rounds, "maybe_promote", side_effect=fail_second):
        partial = apply(service, plan)
    assert partial["stop"] == "circuit_open"
    assert partial["status_counts"] == {"promoted": 1, "retry_pending": 1}
    service.db.close()
    final = apply(service, plan)
    assert final["status_counts"] == {"promoted": 3}
    assert final["results"][ids[1]]["attempts"] == 2
    assert service.get_memory(ids[0])["version"] == 2


def test_rollback_conflict_is_atomic(service):
    ids = sorted(candidate(service, f"待回滚 {i}") for i in range(2))
    plan = preview(service)
    apply(service, plan)
    service.update_memory(ids[1], MemoryUpdateIn(content="另一个操作者修改内容"))
    with pytest.raises(ConflictError):
        rounds._rollback_batch(service, plan["round_id"], confirm=plan["round_id"])
    assert [state(service, mid)["status"] for mid in ids] == ["active", "active"]


def test_preview_bound_and_concurrent_lock(service):
    for i in range(3):
        candidate(service, f"待分页 {i}", verified=False)
    first = preview(service, limit=2)
    assert first["checked"] == 2 and first["cursor"]
    assert preview(service, limit=2, after_id=first["cursor"])["checked"] == 1
    with rounds._round_lock(service), pytest.raises(RuntimeError, match="round_busy"):
        preview(service)
    with patch.object(rounds.time, "monotonic", side_effect=[0, 30, 30]):
        timed = preview(service)
    assert timed["stop"] == "timeout" and timed["checked"] == 0


def test_periodic_command_only_writes_preview_reports(service, tmp_path):
    mid = candidate(service, "供定时预演的记录")
    service.db.close()
    start = sha256(service.db.path.read_bytes()).hexdigest()
    reports = tmp_path / "receipts"
    assert rounds.main([
        "--db", str(service.db.path), "--reports", str(reports), "watch",
        "--bank", "personal", "--limit", "5", "--timeout", "20",
        "--fail-limit", "2", "--max-attempts", "3", "--interval", "0.01", "--rounds", "2",
    ]) == 0
    assert len(list(reports.glob("*.preview.json"))) == 2
    assert sha256(service.db.path.read_bytes()).hexdigest() == start
    with closing(sqlite3.connect(service.db.path)) as conn:
        assert conn.execute("SELECT status FROM memories WHERE id=?", (mid,)).fetchone()[0] == "candidate"
        assert conn.execute("SELECT count(*) FROM change_plans").fetchone()[0] == 0
