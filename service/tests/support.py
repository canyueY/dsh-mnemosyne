"""Explicit synthetic evidence fixtures, stored in each test's scratch database."""
from cognitive_memory.evidence.object_store import EvidenceObjectStore


def seed_evidence(db, reference, *, root=None, bank="personal"):
    ev = EvidenceObjectStore(db).create(
        source_type="test_fixture", source_ref=f"fixture:{reference}",
        bank_id=bank, producer="test", root_source_id=root or reference,
        validation_state="valid", provenance_status="complete",
        chain=[{"step":"synthetic_fixture","ref":reference}],
    )["evidence"]
    with db.transaction() as conn:
        conn.execute("UPDATE evidences SET id=? WHERE id=?", (reference, ev["id"]))
    return reference

def issue_node_grant(db, client, node_headers, agent_id, **payload):
    """Exercise the public grant workflow with an independent synthetic sponsor."""
    from uuid import uuid4

    from cognitive_memory.identity.grants import issue_grant, register_agent
    from cognitive_memory.sdk.client import MnemosyneClient

    sponsor = "synthetic-authorizer-" + uuid4().hex
    register_agent(db, agent_id=sponsor)
    banks = payload.get("banks") or ["personal"]
    permissions = sorted(set(payload.get("permissions", ["memory.read"])) | {"memory.admin"})
    issued = issue_grant(db, sponsor, banks=banks, permissions=permissions)
    access = dict(agent_id=sponsor, grant_id=issued["grant"]["id"], agent_token=issued["agent_token"])
    headers = node_headers | MnemosyneClient._permit_headers(access)
    minted = client.post("/api/v1/write-permits", headers=headers, json={
        "operation": "grant.issue", "target_id": agent_id, "payload": payload,
    })
    assert minted.status_code == 200, minted.text
    return client.post(f"/api/v1/agents/{agent_id}/grants",
                       headers=node_headers | MnemosyneClient._permit_headers(access | minted.json()), json=payload)
