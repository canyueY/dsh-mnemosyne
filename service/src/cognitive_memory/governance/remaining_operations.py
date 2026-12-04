"""Target and authority bindings for additional governed Node operations."""
import json

from cognitive_memory.governance import write_permits as ledger
from cognitive_memory.governance.governed_operations import _bank, _refs, _row, _tms_effects

OPERATIONS = frozenset({
    "claim.merge", "claim.split", "claim.redirect", "grant.issue", "grant.revoke", "meta.revoke",
    "snapshot.build", "snapshot.validate", "snapshot.publish", "snapshot.rollback",
    "repair.apply", "fault.repair",
})


def normalize(operation, payload):
    if operation == "grant.issue":
        permissions = payload.get("permissions") or ["memory.read"]
        banks = payload.get("banks") or ["personal"]
        expires = payload.get("expires_in_sec", 86400 * 30)
        consent = payload.get("consent") or {"user_consent": True}
        rotate = payload.get("rotate_token", True)
        if expires is not None and (type(expires) is not int or expires <= 0):
            raise ledger.PermitError("invalid_grant_expiry")
        if not isinstance(consent, dict) or type(rotate) is not bool:
            raise ledger.PermitError("invalid_grant_intent")
        return dict(permissions=sorted(_refs(permissions)), banks=sorted(_refs(banks)),
                    expires_in_sec=expires, consent=consent, rotate_token=rotate)
    if operation in {"grant.revoke", "meta.revoke"}:
        return {"reason": str(payload.get("reason") or "")}
    if operation.startswith("claim."):
        from cognitive_memory.domain.models import ClaimMergeIn, ClaimRedirectIn, ClaimSplitIn

        models = {"claim.merge": ClaimMergeIn, "claim.split": ClaimSplitIn, "claim.redirect": ClaimRedirectIn}
        return models[operation].model_validate(payload).model_dump()
    if operation == "snapshot.build":
        bank = payload.get("bank_id")
        kind = payload.get("kind", "strategy")
        items = payload.get("items", [])
        if not isinstance(bank, str) or not bank or ":" in bank or kind not in {"memory", "strategy", "self_model"}:
            raise ledger.PermitError("target_scope_unbound")
        if not isinstance(items, list) or len(items) > 200 or not all(isinstance(item, dict) for item in items):
            raise ledger.PermitError("invalid_snapshot_items")
        if set(payload) - {"kind", "bank_id", "items", "exclusive_stable"}:
            raise ledger.PermitError("unexpected_payload")
        out = dict(bank_id=bank, kind=kind, items=items)
        if "exclusive_stable" in payload:
            if type(payload["exclusive_stable"]) is not bool:
                raise ledger.PermitError("invalid_snapshot_items")
            out["exclusive_stable"] = payload["exclusive_stable"]
        return out
    if operation == "fault.repair":
        enabled = payload.get("run_regression", True)
        if type(enabled) is not bool:
            raise ledger.PermitError("invalid_repair_intent")
        return {"run_regression": enabled}
    if payload:
        raise ledger.PermitError("unexpected_payload")
    return {}


def _all(conn, sql, params):
    rows = [dict(row) for row in conn.execute(sql, params)]
    if len(rows) > 200:
        raise ledger.PermitError("target_scope_unbound")
    return rows


def _claim_scope(conn, ref, body):
    source = _row(conn, "claims", ref)
    bank = source["bank_id"]
    chain = []
    target = body.get("target_id") or source.get("redirects_to")
    while target:
        if len(chain) >= 24 or target in {claim["id"] for claim in chain}:
            raise ledger.PermitError("target_scope_unbound")
        row = _row(conn, "claims", target)
        chain.append(row)
        target = row["redirects_to"]
    if any(claim["id"] == ref for claim in chain):
        raise ledger.PermitError("target_scope_unbound")
    if body.get("bank_id") not in (None, bank) or any(row["bank_id"] != bank for row in chain):
        raise ledger.PermitError("target_scope_unbound")
    refs = {ref, *(claim["id"] for claim in chain)}
    markers = ",".join("?" for _ in refs)
    links = _all(conn, f"SELECT * FROM claim_evidence WHERE claim_id IN ({markers}) ORDER BY id LIMIT 201",
                 sorted(refs))
    for link in links:
        evidence = conn.execute("SELECT bank_id FROM evidences WHERE id=?", (link["evidence_ref"],)).fetchone()
        if evidence and evidence["bank_id"] != bank:
            raise ledger.PermitError("target_scope_unbound")
        if not evidence and body.get("move_evidence"):
            raise ledger.PermitError("target_scope_unbound")
    tms = _tms_effects(conn, [ref], bank)
    return bank, [source, chain, links, tms]


def _grant_scope(conn, ref, body):
    principal = _row(conn, "identity_principals", ref)
    grants = _all(conn, "SELECT * FROM agent_grants WHERE agent_id=? ORDER BY id LIMIT 201", (ref,))
    banks = set(body.get("banks", []))
    for grant in grants:
        banks.update(json.loads(grant["banks_json"]))
    if not banks or any(not isinstance(bank, str) or not bank for bank in banks):
        raise ledger.PermitError("target_scope_unbound")
    return sorted(banks), [principal, grants]


def _snapshot_items(conn, items, kind, bank):
    checked = []
    for item in items:
        if not isinstance(item, dict) or item.get("bank_id", bank) != bank:
            raise ledger.PermitError("target_scope_unbound")
        ref = item.get("strategy_id") or item.get("id")
        if not isinstance(ref, str) or not ref:
            raise ledger.PermitError("target_scope_unbound")
        table = {"memory": "memories", "strategy": "meta_strategy_candidates", "self_model": "meta_self_models"}[kind]
        row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (ref,)).fetchone()
        if row is None:
            raise ledger.PermitError("target_unavailable")
        if kind == "memory":
            if row["bank_id"] != bank:
                raise ledger.PermitError("target_scope_unbound")
            checked.append(dict(row))
            continue
        data = json.loads(row["body_json"])
        if data.get("bank_id", bank) != bank:
            raise ledger.PermitError("target_scope_unbound")
        if kind == "strategy":
            refs = _refs(data.get("source_experience_ids"))
            reviews = []
        else:
            reviews = [_row(conn, "meta_evaluations", key) for key in _refs(data.get("evaluation_ids"))]
            refs = [review["experience_id"] for review in reviews]
        experiences = [_row(conn, "meta_experiences", key) for key in refs]
        if any(experience["bank_id"] != bank for experience in experiences):
            raise ledger.PermitError("target_scope_unbound")
        checked.append([dict(row), reviews, experiences])
    return checked


def _snapshot_scope(conn, operation, ref, body):
    if operation == "snapshot.build":
        bank, kind = body["bank_id"], body["kind"]
        if ref != f"{bank}:{kind}":
            raise ledger.PermitError("permit_intent_mismatch")
        deps = _snapshot_items(conn, body["items"], kind, bank)
        versions = _all(conn, """
            SELECT * FROM meta_snapshots WHERE bank_id=? AND kind=?
            ORDER BY rowid DESC LIMIT 1
        """, (bank, kind))
        row = None
        fallback = None
    else:
        row = _row(conn, "meta_snapshots", ref)
        bank, kind = row["bank_id"], row["kind"]
        data = json.loads(row["body_json"])
        deps = _snapshot_items(conn, data.get("items", []), kind, bank)
        base = data.get("rollback_reference") or data.get("base_snapshot_id")
        fallback = _row(conn, "meta_snapshots", base) if base else None
        if fallback and (fallback["bank_id"], fallback["kind"]) != (bank, kind):
            raise ledger.PermitError("target_scope_unbound")
        versions = None
    head = conn.execute("SELECT * FROM meta_snapshot_heads WHERE bank_id=? AND kind=?", (bank, kind)).fetchone()
    return bank, [row, fallback, deps, versions, dict(head) if head else None]


def snapshot_dependency_digest(service, ref):
    from cognitive_memory.metacognition.store import _dumps

    with service.db.exclusive() as conn:
        bank, state = _snapshot_scope(conn, "snapshot.publish", ref, {})
        row, _, dependencies, _, _ = state
        data = json.loads(row["body_json"])
        original = {"kind": row["kind"], "bank_id": bank, "items": data.get("items", []),
                    "built_at": row["created_at"]}
        if ledger._sha(_dumps(original)) != row["manifest_hash"] or data.get("manifest_hash") != row["manifest_hash"]:
            raise ledger.PermitError("snapshot_manifest_mismatch")
        digest = ledger._sha(ledger._encode(dependencies))
        return digest, data.get("validated_dependencies_sha256")


def snapshot(service, conn, operation, ref, body):
    if operation.startswith("claim."):
        bank, state = _claim_scope(conn, ref, body)
        return bank, state, None
    if operation.startswith("grant."):
        banks, state = _grant_scope(conn, ref, body)
        return banks[0], state, {"banks": banks, "permission": "memory.admin"}
    if operation == "meta.revoke":
        state = _all(conn, "SELECT * FROM meta_revocations WHERE actor_id=? ORDER BY id LIMIT 201", (ref,))
        return "@node", state, {"banks": ["@node"], "permission": "memory.admin"}
    if operation.startswith("snapshot."):
        bank, state = _snapshot_scope(conn, operation, ref, body)
        return _bank([bank]), state, {"banks": [bank], "permission": "memory.admin"}
    if operation == "fault.repair":
        bank, state = _claim_scope(conn, ref, {})
        return bank, state, {"banks": [bank], "permission": "memory.admin"}
    row = _row(conn, "repair_proposals", ref)
    fault = _row(conn, "fault_cases", row["fault_id"])
    targets = [_claim_scope(conn, claim, {}) for claim in _refs(json.loads(fault["subject_refs_json"]))]
    bank = _bank(pair[0] for pair in targets)
    debt = _all(conn, "SELECT * FROM tech_debt WHERE title=? AND area='evolution' ORDER BY id LIMIT 201",
                (f"apply receipt {ref}",))
    return bank, [row, fault, targets, debt], {"banks": [bank], "permission": "memory.admin"}
