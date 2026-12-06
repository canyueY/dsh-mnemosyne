"""Bindings from existing Node mutation routes to the shared SQLite Permit ledger."""
from dataclasses import dataclass
from datetime import datetime
import json

from cognitive_memory.core.service import NotFoundError
from cognitive_memory.governance import write_permits as ledger


OPERATIONS = frozenset({
    "change_plan.apply", "change_plan.rollback", "conflict.commit", "conflict.rollback",
    "schema.apply", "learning.apply", "learning.rollback", "strategy.activate", "strategy.retire",
    "claim.verify", "evidence.assess", "knowledge.status", "execution.adopt",
})


@dataclass(frozen=True)
class Intent:
    bank: str
    snapshot: str
    authority: dict | None = None
    compensation: dict | None = None


def normalize(op, payload):
    from cognitive_memory.governance import remaining_operations as remaining
    if op.startswith("policy."):
        from cognitive_memory.strategy import policy_deployment
        if op not in policy_deployment.OPERATIONS:
            raise ledger.PermitError("unsupported_operation")
        return policy_deployment.normalize(op, payload)

    if op in remaining.OPERATIONS:
        return remaining.normalize(op, payload)
    if op not in OPERATIONS:
        raise ledger.PermitError("unsupported_operation")
    if op == "claim.verify":
        from cognitive_memory.domain.models import ClaimVerifyIn
        return ClaimVerifyIn.model_validate(payload).model_dump(exclude={"actor"})
    if op == "evidence.assess":
        return {"state": str(payload.get("state") or "unverified"),
                "provenance_chain": payload.get("provenance_chain")}
    if op == "knowledge.status":
        from cognitive_memory.domain.models import KnowledgeStatusIn
        return KnowledgeStatusIn.model_validate(payload).model_dump()
    if op == "conflict.commit":
        return {k:v for k,v in payload.items() if k not in {"actor","confirm"}}
    if payload:
        raise ledger.PermitError("unexpected_payload")
    return {}


def _row(conn, table, ref, key="id"):
    # Table and key names are fixed constants at every call site.
    row = conn.execute(f"SELECT * FROM {table} WHERE {key}=?", (ref,)).fetchone()
    if row is None:
        raise ledger.PermitError("target_unavailable")
    return dict(row)


def _refs(items):
    if not isinstance(items, list) or not 1 <= len(items) <= 200:
        raise ledger.PermitError("target_scope_unbound")
    if any(not isinstance(item, str) or not item for item in items):
        raise ledger.PermitError("invalid_target_reference")
    return list(dict.fromkeys(items))


def _bank(values):
    values = tuple(values)
    if not values or not all(isinstance(x, str) and x for x in values) or len(set(values)) != 1:
        raise ledger.PermitError("target_scope_unbound")
    return values[0]


def _memories(conn, refs):
    return [_row(conn, "memories", mid) for mid in _refs(refs)]


def _tms_effects(conn, seeds, bank):
    if not seeds:
        return []
    nodes = [item[0] for item in conn.execute(
        """WITH RECURSIVE downstream(id) AS (
               SELECT value FROM json_each(?)
               UNION
               SELECT j.conclusion_id FROM downstream d
               JOIN tms_justifications j
               JOIN json_each(j.premises_json) p ON p.value=d.id
               LIMIT 201
           ) SELECT id FROM downstream ORDER BY id""",
        (json.dumps(seeds),),
    )]
    if len(nodes) > 200:
        raise ledger.PermitError("target_scope_unbound")
    for node in set(nodes) - set(seeds):
        owners = [row[0] for row in conn.execute(
            """SELECT bank_id FROM claims WHERE id=?
               UNION SELECT bank_id FROM evidences WHERE id=?
               UNION SELECT bank_id FROM memories WHERE id=?""", (node, node, node)
        )]
        if len(owners) != 1 or owners[0] not in ({bank} if isinstance(bank, str) else bank):
            raise ledger.PermitError("target_scope_unbound")
    markers = ",".join("?" for _ in nodes)
    justifications = [dict(item) for item in conn.execute(
        f"SELECT * FROM tms_justifications WHERE conclusion_id IN ({markers}) ORDER BY id LIMIT 801", nodes
    )]
    if len(justifications) > 800:
        raise ledger.PermitError("target_scope_unbound")
    return justifications


def _evidence_effects(conn, row, state):
    if state not in {"revoked", "invalidated", "unverified"}:
        return [row]
    linked = [dict(item) for item in conn.execute(
        """WITH RECURSIVE children(id) AS (
               SELECT ?
               UNION
               SELECT e.id FROM children c
               JOIN evidences e ON e.bank_id=?
               JOIN json_each(e.metadata_json, '$.parent_evidence_ids') p ON p.value=c.id
               LIMIT 201
           )
           SELECT e.* FROM evidences e JOIN children c ON c.id=e.id ORDER BY e.id""",
        (row["id"], row["bank_id"]),
    )]
    ids = [item["id"] for item in linked]
    if len(ids) > 200:
        raise ledger.PermitError("target_scope_unbound")
    markers = ",".join("?" for _ in ids)
    claims = [dict(item) for item in conn.execute(
        f"""SELECT DISTINCT c.* FROM claims c WHERE c.id IN (
                SELECT claim_id FROM claim_evidence WHERE evidence_ref IN ({markers})
                UNION
                SELECT v.claim_id FROM verification_records v
                JOIN json_each(v.evidence_refs_json) e WHERE e.value IN ({markers})
            ) ORDER BY c.id LIMIT 201""",
        ids + ids,
    )]
    if len(claims) > 200 or any(c["bank_id"] != row["bank_id"] for c in claims):
        raise ledger.PermitError("target_scope_unbound")
    return [linked, claims, _tms_effects(conn, ids + [claim['id'] for claim in claims], row['bank_id'])]


def _plan_batch(service, conn, ref):
    plan = service.get_change_plan(ref)
    if not plan:
        raise ledger.PermitError("target_unavailable")
    change = plan.get("change_type")
    targets = _memories(conn, plan.get("target_memory_ids"))
    relation = (plan.get("expected_changes") or {}).get("relation")
    if change not in {"INVALIDATE", "SUPERSEDE", "MERGE"} or len(targets) > 2:
        raise ledger.PermitError("unbound_change_plan_effects")
    if change == "MERGE" and (len(targets) != 2 or targets[0]["bank_id"] != targets[1]["bank_id"]):
        raise ledger.PermitError("cross_bank_derivation_denied")
    if relation and (len(targets) != 2 or relation not in {"supersedes", "contradicts", "continues"}):
        raise ledger.PermitError("unbound_change_plan_effects")
    if len(targets) == 2 and change != "MERGE" and not relation:
        raise ledger.PermitError("unbound_change_plan_effects")
    target = targets[0]
    copies = []
    if change == "INVALIDATE":
        copies = service._observation_copy_rows(
            conn, json.loads(target["source_ids_json"]), target["bank_id"], target["id"], include_invalidated=True,
        )
    copy_ids = sorted({row["id"] for row in copies} - {target["id"]})
    if len(copy_ids) > 200:
        raise ledger.PermitError("target_scope_unbound")
    bound_copies = _memories(conn, copy_ids) if copy_ids else []
    relations = []
    if relation or change == "MERGE":
        note = f"change_plan_merge:{ref}" if change == "MERGE" else f"change_plan:{ref}"
        relations = [dict(row) for row in conn.execute(
            "SELECT * FROM memory_relations WHERE from_id=? AND to_id=? AND note=? ORDER BY id LIMIT 201",
            (targets[1]["id"], target["id"], note),
        )]
        if len(relations) > 200:
            raise ledger.PermitError("target_scope_unbound")
    banks = sorted({row["bank_id"] for row in targets + bound_copies})
    if not all(banks):
        raise ledger.PermitError("target_scope_unbound")
    scope = {"banks": banks, "permission": "memory.write"} if len(banks) > 1 else None
    state = [plan, targets]
    compensation = None
    if copies or relation or change == "MERGE":
        state.extend((bound_copies, relations))
        compensation = {
            "copies": {row["id"]: [row["version"], row["status"]] for row in bound_copies},
            "relations": [row["id"] for row in relations],
        }
    return Intent(target["bank_id"], ledger._sha(ledger._encode(state)), scope, compensation)


def _plan_compensation(before, after):
    if not before.compensation:
        return {}
    previous, current = before.compensation, after.compensation or {}
    changed = []
    for ref, (version, status) in previous["copies"].items():
        now = current.get("copies", {}).get(ref)
        if now and now == [version + 1, "invalidated"] and status in {"active", "candidate"}:
            changed.append({"id": ref, "version": now[0], "status": status})
    created = sorted(set(current.get("relations", [])) - set(previous["relations"]))
    return {"copies": changed, "relation_ids": created}


def _conflict_evidence(conn, sides, specs):
    targets = {row["id"]: row for row in sides}
    evidence = []
    for spec in specs:
        if not isinstance(spec, dict) or spec.get("memory_id") not in targets:
            raise ledger.PermitError("target_scope_unbound")
        if set(spec) - {"memory_id", "observation_id", "relation", "note"}:
            raise ledger.PermitError("unbound_conflict_targets")
        ref = spec.get("observation_id")
        row = targets[spec["memory_id"]]
        observation = _row(conn, "observations", ref)
        canonical = conn.execute(
            "SELECT * FROM evidences WHERE source_type='observation' AND source_ref=? AND bank_id=? ORDER BY id LIMIT 1",
            (ref, row["bank_id"]),
        ).fetchone()
        if not canonical:
            raise ledger.PermitError("target_scope_unbound")
        link = conn.execute(
            "SELECT * FROM memory_evidence WHERE memory_id=? AND observation_id=? AND relation=?",
            (row["id"], ref, spec["relation"]),
        ).fetchone()
        evidence.append([observation, dict(canonical), dict(link) if link else None])
    return evidence


def _conflict_specs(body, journal):
    result = []
    for key in ("evidence_attach", "evidence_detach"):
        specs = body.get(key) or []
        if not isinstance(specs, list) or len(specs) > 24:
            raise ledger.PermitError("unbound_conflict_targets")
        for spec in specs:
            if not isinstance(spec, dict):
                raise ledger.PermitError("unbound_conflict_targets")
            relation = spec.get("relation") or "supports"
            if not isinstance(relation, str):
                raise ledger.PermitError("unbound_conflict_targets")
            result.append({**spec, "relation": relation})
    return result or journal.get("evidence_specs", [])


def _conflict_scope(service, conn, ref, body):
    from cognitive_memory.cognition.conflict_governance import ConflictGovernance

    row = _row(conn, "conflict_cases", ref)
    sides = _memories(conn, [row["from_id"], row["to_id"]])
    bank = sides[0]["bank_id"]
    if body.get("scheme") == "merge" and (
        sides[1]["bank_id"] != bank or not str(body.get("merged_content") or "").strip()
    ):
        raise ledger.PermitError("cross_bank_derivation_denied")
    related = ConflictGovernance(service)._impact(row["from_id"], row["to_id"]).get("knowledge_revalidate", [])
    neighbors = _memories(conn, related) if related else []
    copies = {}
    for target in sides:
        rows = service._observation_copy_rows(
            conn, json.loads(target["source_ids_json"]), target["bank_id"], target["id"], include_invalidated=True,
        )
        for item in rows:
            if item["id"] not in {side["id"] for side in sides}:
                copies[item["id"]] = _row(conn, "memories", item["id"])
        if len(copies) > 200:
            raise ledger.PermitError("target_scope_unbound")
    relation = _row(conn, "memory_relations", row["relation_id"])
    event = conn.execute("SELECT * FROM conflict_events WHERE case_id=? ORDER BY rowid DESC LIMIT 1", (ref,)).fetchone()
    history = [dict(event)] if event else []
    journal = json.loads(history[0].pop("permit_effects_json") or "{}") if history else {}
    derived = None
    generated_links = []
    if journal.get("derived_id"):
        derived = _row(conn, "memories", journal["derived_id"])
        generated_links = [_row(conn, "memory_relations", key) for key in journal["derived_links"]]
    banks = {target["bank_id"] for target in sides + neighbors + list(copies.values())}
    if not all(banks) or (derived and derived["bank_id"] != bank):
        raise ledger.PermitError("target_scope_unbound")
    if body.get("scheme") == "merge" and len({r["bank_id"] for r in sides}) != 1:
        raise ledger.PermitError("cross_bank_derivation_denied")
    tms = _tms_effects(conn, [item["id"] for item in sides], banks)
    specs = _conflict_specs(body, journal)
    evidence = _conflict_evidence(conn, sides, specs)
    state = [row, sides, history, neighbors, relation, tms]
    if specs:
        state.extend((specs, evidence))
    if copies or journal:
        state.extend((list(copies.values()), journal, derived, generated_links))
    if journal:
        tms_refs = sorted({side["id"] for side in sides} | {item["conclusion_id"] for item in tms})
        markers = ",".join("?" for _ in tms_refs)
        state.append([dict(item) for item in conn.execute(
            f"SELECT * FROM tms_beliefs WHERE node_id IN ({markers}) ORDER BY node_id", tms_refs
        )])
    authority = {"banks": sorted(banks), "permission": "memory.write"} if len(banks) > 1 else None
    compensation = {
        "memory_status": {obj["id"]: [obj["version"], obj["status"]] for obj in copies.values()},
        "memory_relation": relation,
        "neighbors": neighbors,
        "evidence_specs": specs,
        "evidence_rows": [entry[2] for entry in evidence],
        "source_ids": {obj["id"]: obj["source_ids_json"] for obj in sides} if specs else {},
        "journal": journal,
    }
    return Intent(bank, ledger._sha(ledger._encode(state)), authority, compensation)


def _journal_conflict(conn, result, before):
    info = before.compensation
    journal = {
        "relation": info["memory_relation"],
        "neighbors": info["neighbors"],
        "copies": info["memory_status"],
        "evidence_specs": info["evidence_specs"],
        "evidence_rows": info["evidence_rows"],
        "source_ids": info["source_ids"],
    }
    derived = [item for item in result.get("applied", []) if item.get("op") == "create_derived"]
    if derived:
        ref = derived[0]["id"]
        journal["derived_id"] = ref
        journal["derived_links"] = [row[0] for row in conn.execute(
            "SELECT id FROM memory_relations WHERE from_id=? AND note='conflict_merge' ORDER BY id", (ref,)
        )]
    conn.execute("UPDATE conflict_events SET permit_effects_json=? WHERE id=?",
                 (ledger._encode(journal), result["event_id"]))


def _restore_conflict(service, conn, before):
    journal = before.compensation.get("journal") or {}
    if not journal:
        # Legacy 040 receipts only bound the original per-side compensation.
        return
    original = journal["relation"]
    conn.execute(
        """UPDATE memory_relations SET relation=?,note=?,valid_from=?,valid_until=?,confidence=?,
           metadata_json=?, status=?,audit_ref=?,scope=?,deleted_at=?,version=version+1 WHERE id=?""",
        tuple(original[key] for key in (
            "relation", "note", "valid_from", "valid_until", "confidence", "metadata_json",
            "status", "audit_ref", "scope", "deleted_at", "id",
        )),
    )
    service._emit(conn, "memory.relation_updated", {"id": original["id"], "relation": original["relation"]})
    for ref, (version, status) in journal["copies"].items():
        current = _row(conn, "memories", ref)
        if status in {"active", "candidate"} and current["status"] == "invalidated":
            service.restore_governed_copy_status(conn, ref, from_version=version + 1, status=status)
    for spec, original_link in zip(journal.get("evidence_specs", []), journal.get("evidence_rows", []), strict=True):
        key = (spec["memory_id"], spec["observation_id"], spec["relation"])
        conn.execute("DELETE FROM memory_evidence WHERE memory_id=? AND observation_id=? AND relation=?", key)
        if original_link:
            fields = ("id", "memory_id", "observation_id", "relation", "note", "created_at", "confidence",
                      "evidence_kind", "validation_state", "producer", "metadata_json")
            conn.execute(
                """INSERT INTO memory_evidence(
                   id,memory_id,observation_id,relation,note,created_at,confidence,evidence_kind,
                   validation_state,producer,metadata_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                tuple(original_link[field] for field in fields),
            )
    for ref, source_ids in journal.get("source_ids", {}).items():
        service.restore_governed_source_ids(conn, ref, source_ids=source_ids)
    if journal.get("derived_id"):
        from cognitive_memory.domain.models import MemoryStatus, MemoryUpdateIn
        derived = _row(conn, "memories", journal["derived_id"])
        service.update_memory(derived["id"], MemoryUpdateIn(status=MemoryStatus.INVALIDATED, expected_version=derived["version"]))
        for relation_id in journal["derived_links"]:
            service.delete_relation(relation_id)
    for row in journal["neighbors"]:
        current = _row(conn, "memories", row["id"])
        if current["metadata_json"] != row["metadata_json"]:
            from cognitive_memory.domain.models import MemoryUpdateIn
            service.update_memory(row["id"], MemoryUpdateIn(
                metadata=json.loads(row["metadata_json"]), status=row["status"], expected_version=current["version"],
            ))


def _snapshot(service, conn, op, ref, body):
    from cognitive_memory.governance import remaining_operations as remaining
    if op.startswith("policy."):
        from cognitive_memory.strategy.policy_deployment import intent_snapshot
        bank, snapshot = intent_snapshot(conn, ref)
        return Intent(bank, snapshot)

    if op in remaining.OPERATIONS:
        bank, state, authority = remaining.snapshot(service, conn, op, ref, body)
        return Intent(bank, ledger._sha(ledger._encode(state)), authority)
    group = op.split(".", 1)[0]
    if group == "change_plan":
        return _plan_batch(service, conn, ref)
    if group == "conflict":
        return _conflict_scope(service, conn, ref, body)
    if group == "schema":
        plan = service.get_cognitive_change_plan(ref)
        if not plan:
            raise ledger.PermitError("target_unavailable")
        p = plan.get("payload") or {}
        ids = plan.get("targetSchemaIds") or plan.get("target_schema_ids") or p.get("source_ids") or (
            [p["parent_id"]] if p.get("parent_id") else [])
        targets = [service.get_cognitive_schema(sid) for sid in _refs(ids)]
        if not all(targets):
            raise ledger.PermitError("target_unavailable")
        bank = _bank(s.get("bank_id") for s in targets)
        declared = plan.get("bank_id") or p.get("bank_id")
        patch = plan.get("proposed_patch") or p.get("proposed_patch") or {}
        if (declared is not None and declared != bank) or patch.get("bank_id", bank) != bank:
            raise ledger.PermitError("target_scope_unbound")
        evidence_ids = list(plan.get("evidenceRefs") or plan.get("evidence_refs") or [])
        operation = str(plan.get("operation", "")).upper()
        if operation == "SPLIT":
            if len(ids) != 1 or p.get("parent_id") not in (None, ids[0]):
                raise ledger.PermitError("unbound_schema_effects")
            specs = p.get("child_specs") or []
            if not specs or len(specs) > 20 or not all(isinstance(spec, dict) for spec in specs):
                raise ledger.PermitError("unbound_schema_effects")
            for spec in specs:
                if spec.get("bank_id", bank) != bank:
                    raise ledger.PermitError("target_scope_unbound")
                evidence_ids.extend(spec.get("memory_ids") or [])
        if operation == "MERGE":
            if len(set(ids)) < 2 or (p.get("source_ids") is not None and p["source_ids"] != ids):
                raise ledger.PermitError("unbound_schema_effects")
            for target in targets:
                prior = target.get("evidence") or {}
                evidence_ids.extend((prior.get("supporting") or []) + (prior.get("counter") or []))
        evidence = _memories(conn, evidence_ids) if evidence_ids else []
        if any(item["bank_id"] != bank for item in evidence):
            raise ledger.PermitError("target_scope_unbound")
        state = [plan, targets, evidence]
    elif group == "learning":
        row = _row(conn,"cognitive_learning_updates",ref)
        bank = _bank([row["bank_id"]])
        state = [row, _row(conn,"cognitive_schemas",row["schema_id"]),
                 _row(conn,"cognitive_validation_suites",row["suite_id"])]
    elif group == "strategy":
        row = _row(conn,"strategies",ref)
        bank = _bank([json.loads(row["scope_json"]).get("bank_id")])
        state = [row]
    elif group == "claim":
        row = _row(conn,"claims",ref)
        bank = _bank([row["bank_id"]])
        inputs = [_row(conn,"evidences",eid) for eid in _refs(body["evidence_refs"])]
        if any(r["bank_id"] != bank for r in inputs):
            raise ledger.PermitError("target_scope_unbound")
        state = [row, inputs, _tms_effects(conn, [ref], bank)]
    elif group == "evidence":
        row = _row(conn,"evidences",ref)
        bank = _bank([row["bank_id"]])
        state = _evidence_effects(conn, row, body["state"])
    elif group == "knowledge":
        row = _row(conn,"knowledge_nodes",ref)
        claims = [_row(conn,"claims",cid) for cid in _refs(json.loads(row["claim_ids_json"]))]
        scope = json.loads(row["scope_json"])
        bank = _bank([c["bank_id"] for c in claims] + ([scope["bank_id"]] if "bank_id" in scope else []))
        state = [row,claims]
    else:
        row = _row(conn,"execution_actions",ref,"proposal_id")
        bank = _bank([row["bank_id"]])
        state = [row]
    return Intent(bank,ledger._sha(ledger._encode(state)))


def _prepared(service, conn, operation, target, payload):
    body = normalize(operation,payload)
    try:
        if operation == "schema.apply":
            plan = service.get_cognitive_change_plan(target)
            if plan and plan.get("status") != "APPLIED":
                for ref, version in (plan.get("expected_versions") or {}).items():
                    current = service.get_cognitive_schema(ref)
                    if not current or current["version"] != version:
                        raise ledger.PermitError("schema_plan_revision_changed")
        if operation == "change_plan.apply":
            plan = service.get_change_plan(target)
            if plan and plan.get("execution_status") != "applied":
                rows = _memories(conn, plan.get("target_memory_ids"))
                if any(row["status"] == "invalidated" for row in rows):
                    raise ledger.PermitError("target_already_invalidated")
        intent = _snapshot(service,conn,operation,target,body)
    except NotFoundError as exc:
        raise ledger.PermitError("target_unavailable") from exc
    request = ledger._sha(ledger._encode(body))
    binding = (operation, target, intent.bank, intent.snapshot, request)
    if intent.authority:
        binding += (intent.authority,)
    digest = ledger._sha(ledger._encode(binding))
    return body,intent,request,digest


def _verify_sponsor(conn, access, operation, target, body, intent):
    if operation.startswith("policy."):
        from cognitive_memory.strategy.policy_deployment import sponsor
        sponsor(conn, access, operation, target, body)
    if intent.authority:
        ledger._authorize(conn, access, intent.bank, **intent.authority)
    if operation.startswith("grant."):
        if access.agent_id == target:
            raise ledger.PermitError("self_authority_change_denied")
        if operation == "grant.issue":
            sponsor = ledger._authorize(conn, access, intent.bank, **intent.authority)
            if not set(body["permissions"]).issubset(sponsor.permissions):
                raise ledger.PermitError("grant_permission_expansion")


def issue(service, *, access, operation, target, payload, ttl_seconds=300):
    service.db.ensure_schema()
    with service.db.transaction() as conn:
        body,intent,request,digest = _prepared(service,conn,operation,target,payload)
        _verify_sponsor(conn, access, operation, target, body, intent)
        if operation in {"change_plan.rollback","conflict.rollback"}:
            commit_op="change_plan.apply" if operation=="change_plan.rollback" else "conflict.commit"
            _compensation_origin(conn,target,commit_op,intent.snapshot)
        return ledger._issue_row(conn,access=access,bank=intent.bank,operation=operation,target=target,
                                 intent=digest,request=request,ttl_seconds=ttl_seconds,authority=intent.authority)


def _compensation_origin(conn, target, operation, snapshot):
    records = conn.execute(
        """SELECT * FROM change_permits WHERE round_id=? AND operation=? AND consumed_at IS NOT NULL
           ORDER BY consumed_at DESC LIMIT 1""",(target,operation),
    ).fetchone()
    if not records or ledger._receipt(records)["receipt"].get("after_sha256") != snapshot:
        raise ledger.PermitError("compensation_revision_changed")
    return ledger._receipt(records)["receipt"]


class BusinessRejected(Exception):
    def __init__(self, result):
        self.result=result


def execute(service, *, access, permit, operation, target, payload, mutate):
    """Mutate via an existing Node handler within the same transaction as Permit consumption."""
    service.db.ensure_schema()
    body = normalize(operation,payload)
    request = ledger._sha(ledger._encode(body))
    try:
        with service.db.transaction() as conn:
            row = ledger._load(conn,access,permit)
            if (row["operation"],row["round_id"],row["request_sha256"]) != (operation,target,request):
                raise ledger.PermitError("permit_intent_mismatch")
            recorded = ledger._receipt(row)
            if recorded:
                receipt=recorded["receipt"]
                return {**receipt["summary"],"write_permit":{"status":"committed","replayed":True,**recorded}}
            if ledger._now() >= datetime.fromisoformat(row["expires_at"]):
                raise ledger.PermitError("permit_expired")
            _,before,_,digest = _prepared(service,conn,operation,target,body)
            _verify_sponsor(conn, access, operation, target, body, before)
            if (before.bank,digest) != (row["bank_id"],row["intent_sha256"]):
                raise ledger.PermitError("target_revision_changed")
            origin = None
            if operation in {"change_plan.rollback","conflict.rollback"}:
                commit_op="change_plan.apply" if operation=="change_plan.rollback" else "conflict.commit"
                origin = _compensation_origin(conn,target,commit_op,before.snapshot)
            result = mutate()
            if not result.get("ok") and not (
                operation=="evidence.assess" and result.get("evidence_committed") is True
            ):
                raise BusinessRejected(result)
            if operation == "change_plan.rollback" and origin:
                compensation = origin.get("compensation") or {}
                for item in compensation.get("copies", []):
                    service.restore_governed_copy_status(
                        conn, item["id"], from_version=item["version"], status=item["status"],
                    )
                for relation_id in compensation.get("relation_ids", []):
                    service.delete_relation(relation_id)
            if operation == "conflict.commit":
                if any(item.get("ok") is False for item in result.get("applied", [])):
                    raise ledger.PermitError("conflict_effect_incomplete")
                _journal_conflict(conn, result, before)
            if operation == "conflict.rollback":
                _restore_conflict(service, conn, before)
            after = _snapshot(service,conn,operation,target,body)
            if (after.bank, after.authority) != (before.bank, before.authority) or after.snapshot == before.snapshot:
                raise ledger.PermitError("no_bound_business_effect")
            if operation == "conflict.commit":
                tms = result.get("tms", {})
                if not tms.get("ok") or any(not item.get("ok") for item in tms.get("changed", [])):
                    raise ledger.PermitError("conflict_propagation_incomplete")
            if operation == "fault.repair":
                patch = result.get("patch") or {}
                if not patch.get("ok") or (patch.get("tms") and not patch["tms"].get("ok")):
                    raise ledger.PermitError("fault_repair_incomplete")
                if body["run_regression"] and (result.get("fault") or {}).get("status") != "validated":
                    raise ledger.PermitError("fault_repair_regression_failed")
            nested_tms = result.get("tms") or (result.get("redirect") or {}).get("tms")
            if operation in {"claim.redirect", "claim.merge", "claim.split"} and nested_tms and not nested_tms.get("ok"):
                raise ledger.PermitError("claim_propagation_incomplete")
            ledger.authorize_row(conn, access, row)
            summary = {k:result[k] for k in ("ok","operation_status","evaluation_status","evidence_committed",
                       "propagation_completed","revalidation_required","status","phase","event_id","plan_id","fault_id","grant_id","revoked_at","actor_id","rolled_back_from","_actor") if k in result}
            if operation == "grant.issue" and result.get("grant"):
                summary["grant_id"] = result["grant"]["id"]
                summary["token_recoverable"] = False
            compensation = _plan_compensation(before, after) if operation == "change_plan.apply" else {}
            receipt = ledger._consume(
                conn,row,effects=[{"target":target,"after_sha256":after.snapshot}],now=ledger._now(),
                extra={"request_sha256":request,"before_sha256":before.snapshot,"after_sha256":after.snapshot,
                       "summary": summary, **({"compensation": compensation} if compensation else {})},
            )
            return {**result,"write_permit":receipt}
    except BusinessRejected as exc:
        # A business failure must not leave either partial effects or a consumption record.
        return exc.result
