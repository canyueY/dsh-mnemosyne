from datetime import datetime, timezone

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.claims.temporal_projection import ClaimVersionRef, TimeInterval, project_claim_versions
from cognitive_memory.evidence.lineage import LineageNode, LineageRef, independent_origins
from cognitive_memory.evidence.source_contract import SourceRef, SourceRole
from cognitive_memory.identity.grants import AgentAccessError, authenticate_agent, issue_grant, register_agent, revoke_grant
from cognitive_memory.security.context import SecurityContext
from cognitive_memory.tracing.cca_trace import CCATraceReceipt
from test_consolidation_round import service


def test_cca_projection_reuses_claim_and_current_grant_on_temporary_bank(service):
    claims = ClaimStore(service.db)
    cid = claims.propose_from_text("Alice likes tea", validity_from="2026-01-01T00:00:00Z")["claim_id"]
    security = SecurityContext(bank_id="personal")
    stored = claims.get(cid, principal=security)
    projected = ClaimVersionRef.from_claim_snapshot(stored, transaction=TimeInterval(None))
    query_time = datetime(2026, 1, 5, tzinfo=timezone.utc)
    result = project_claim_versions([projected], valid_at=query_time, known_at=query_time,
                                    authorized_now=lambda c: security.allows_bank(c.bank_id),
                                    recheck_snapshot=lambda: True)
    assert result[0].status == "unknown"
    future = ClaimVersionRef.from_claim_snapshot(stored, transaction=TimeInterval(
        datetime(2026, 1, 6, tzinfo=timezone.utc)))
    assert project_claim_versions([future], valid_at=query_time, known_at=query_time,
                                  authorized_now=lambda _: True, recheck_snapshot=lambda: True) == ()

    register_agent(service.db, agent_id="cca-reader")
    token = issue_grant(service.db, "cca-reader", permissions=["memory.read"], banks=["personal"])["agent_token"]
    start_grant = authenticate_agent(service.db, "cca-reader", token)

    def fresh():
        try:
            current = authenticate_agent(service.db, "cca-reader", token)
        except AgentAccessError:
            return False
        return (current.id, current.revision) == (start_grant.id, start_grant.revision)

    origin = LineageRef("evidence-1", "personal", "1")
    source = SourceRef(source_id="original", root_source_id="root", certified_root=True,
                       source_role=SourceRole.USER_STATEMENT, bank_id="personal")
    leaf = LineageNode.from_validated_source(origin, source)
    summary = source.model_copy(update={"source_role": SourceRole.DERIVED_SUMMARY})
    assert LineageNode.from_validated_source(origin, summary).origin_group is None
    def read():
        return independent_origins(origin, {origin: leaf}.get, fresh, max_nodes=1, max_depth=0, max_edges=0)
    assert read().groups == {"root"}
    revoke_grant(service.db, "cca-reader")
    denied = read()
    assert denied.groups is None and denied.reason == "lineage_unavailable"
    trace = CCATraceReceipt(request_id="cca-isolated-1", policy_version="prototype-1",
                            stage="lineage", outcome="unavailable", budget_units=1, spent_units=1)
    assert "root" not in trace.model_dump_json()
