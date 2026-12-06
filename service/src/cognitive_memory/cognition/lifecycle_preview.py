"""Read-only lifecycle ChangePlan preview. This module has no apply entry point."""
import json

from cognitive_memory.cognition.change_plan import _new_plan_id
from cognitive_memory.cognition.expression_policy import ContentState
from cognitive_memory.cognition.learning_preview import POLICY_VERSION, read_snapshot
from cognitive_memory.cognition.promote import inspect_promotion
from cognitive_memory.memory.shallow import stage_at


def active_dependencies(conn, bank, memory_id):
    """Look through canonical Claim evidence, memory relations, and active plans."""
    claim = conn.execute(
        """SELECT 1 FROM claims c WHERE c.bank_id=? AND c.lifecycle IN ('active','supported','qualified','verified','disputed')
           AND (c.source_memory_id=? OR EXISTS (
               SELECT 1 FROM claim_evidence ce LEFT JOIN evidences e ON e.id=ce.evidence_ref AND e.bank_id=c.bank_id
               WHERE ce.claim_id=c.id AND (ce.evidence_ref=? OR e.legacy_memory_id=? OR EXISTS (
                   SELECT 1 FROM memories m, json_each(m.source_ids_json) src
                   WHERE m.id=? AND (src.value=ce.evidence_ref OR src.value=e.source_ref)
               ))
           )) LIMIT 1""", (bank, memory_id, memory_id, memory_id, memory_id),
    ).fetchone()
    relation = conn.execute(
        """SELECT 1 FROM memory_relations r JOIN memories m ON m.id=r.from_id
           WHERE r.to_id=? AND r.relation='depends_on' AND r.deleted_at IS NULL
             AND r.status NOT IN ('deleted','soft_deleted','archived') AND m.status='active' LIMIT 1""", (memory_id,),
    ).fetchone()
    plan = conn.execute(
        """SELECT 1 FROM goal_plans p JOIN goals g ON g.id=p.goal_id
           WHERE g.bank_id=? AND g.status='active' AND p.status NOT IN ('cancelled','completed','archived','rejected')
             AND EXISTS (SELECT 1 FROM json_each(p.depends_on_json) d WHERE d.value=?) LIMIT 1""",
        (bank, memory_id),
    ).fetchone()
    return tuple(label for label, found in (("claim", claim), ("relation", relation), ("plan", plan)) if found)


def _axes(data):
    metadata = data.get("metadata") or {}
    shallow = metadata.get("shallow_memory") or {}
    expression = metadata.get("expression", "normal")
    access = "revoked" if metadata.get("access_revoked") is True else "unknown"
    existence = "deleted" if metadata.get("deleted_at") else "withdrawn" if data["status"] == "invalidated" else "present"
    state = ContentState(data["id"], existence, data.get("confidence"), None, expression)
    retention = metadata.get("retention_stage") or shallow.get("stage") or data["status"]
    return {"retention": retention, "expression": state.expression, "access": access,
            "existence": state.existence, "confidence": state.confidence}


def preview_lifecycle(service, bank, items):
    if not 1 <= len(items) <= 32 or len({item["memory_id"] for item in items}) != len(items):
        raise ValueError("invalid_lifecycle_batch")
    with read_snapshot(service.db) as conn:
        rows = [_entry(service, conn, bank, item) for item in items]
    return {"change_id": _new_plan_id(), "status": "proposed", "policy_version": POLICY_VERSION,
            "approval_required": True, "bank_id": bank, "evaluated": len(rows),
            "blocked": sum(bool(row["blocked"]) for row in rows), "items": rows, "confidence_delta": 0}


def _entry(service, conn, bank, item):
    memory_id, action = item["memory_id"], item["action"]
    if action not in {"promote", "archive", "suppress", "restore"}:
        raise ValueError("invalid_lifecycle_action")
    row = conn.execute("SELECT * FROM memories WHERE bank_id=? AND id=?", (bank, memory_id)).fetchone()
    if not row:
        raise ValueError("unknown_memory")
    data = service._row_memory(row).model_dump(mode="json")
    before = _axes(data)
    source = data["metadata"].get("source_ref")
    roots = data["source_ids"] + ([source["root_source_id"]] if isinstance(source, dict) and source.get("root_source_id") else [])
    source_removed = conn.execute(
        """SELECT 1 FROM source_revision_tombstones WHERE bank_id=? AND root_source_id IN
           (SELECT value FROM json_each(?)) LIMIT 1""", (bank, json.dumps(roots)),
    ).fetchone()
    after = dict(before)
    blocked = []
    if source_removed or before["access"] == "revoked" or before["existence"] != "present":
        blocked.append("unavailable")
    elif action == "archive":
        blocked.extend(active_dependencies(conn, bank, memory_id))
        shallow = (data.get("metadata") or {}).get("shallow_memory") or {}
        captured = shallow.get("captured_at")
        if not captured or stage_at(captured) != "archived" or shallow.get("formal_long_term") is True:
            blocked.append("not_archive_eligible")
        after["retention"] = "archived"
    elif action == "promote":
        _, decision = inspect_promotion(service, memory_id)
        if not decision["promote"] or decision["claim_bank"] != bank:
            blocked.append("promotion_evidence_required")
        after["retention"] = "active"
    elif action == "suppress":
        after["expression"] = "withhold"
    else:
        axis = item.get("axis")
        if axis not in {"retention", "expression"}:
            raise ValueError("restore_requires_reversible_axis")
        historic = item.get("from_version")
        if type(historic) is not int or not 1 <= historic < row["version"]:
            raise ValueError("restore_requires_prior_version")
        previous = conn.execute(
            "SELECT snapshot_json FROM memory_versions WHERE memory_id=? AND version=?", (memory_id, historic),
        ).fetchone()
        if previous is None:
            blocked.append("snapshot_missing")
        else:
            old = _axes(json.loads(previous["snapshot_json"]))
            after[axis] = old[axis]
            if axis == "retention" and after[axis] == "archived":
                blocked.extend(active_dependencies(conn, bank, memory_id))
    if blocked:
        after = before.copy()
    changed = {key: value for key, value in after.items() if before[key] != value}
    return {"memory_id": memory_id, "action": action, "expected_version": row["version"],
            "before": before, "after": after, "blocked": blocked,
            "compensation": {"expected_version": row["version"] + 1,
                             "expected_axes": changed, "restore_axes": {key: before[key] for key in changed}}
            if changed else None}
