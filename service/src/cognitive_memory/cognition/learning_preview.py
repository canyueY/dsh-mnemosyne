"""U3 candidate generation over a scoped snapshot of existing cognitive data."""
import json
from datetime import datetime
from contextlib import contextmanager
from dataclasses import asdict

from cognitive_memory.cognition.revision_proposals import prediction_review, schema_route
from cognitive_memory.cognition.selective_replay import ReplayDraft, ReplayJob, ReplayPolicy, ReplayTag, replay

POLICY_VERSION = "u3-preview.v1"
MAX_EVIDENCE = 256


@contextmanager
def read_snapshot(db):
    with db.exclusive() as conn:
        if conn.in_transaction:
            yield conn
            return
        conn.execute("BEGIN")
        try:
            yield conn
        finally:
            conn.rollback()


def preview_learning(db, bank, *, after="", limit=16):
    """Return references and coverage from a complete evidence set or defer a claim."""
    if not 1 <= limit <= 32:
        raise ValueError("invalid_limit")
    with read_snapshot(db) as conn:
        if not conn.execute("SELECT 1 FROM memory_banks WHERE id=?", (bank,)).fetchone():
            raise ValueError("unknown_bank")
        claims = conn.execute(
            """SELECT id, version FROM claims WHERE bank_id=? AND id>?
               AND lifecycle NOT IN ('withdrawn','superseded','rejected','retracted','expired')
               ORDER BY id LIMIT ?""", (bank, after, limit + 1),
        ).fetchall()
        drafts = [_claim_preview(conn, bank, row["id"], row["version"]) for row in claims[:limit]]
    return {
        "policy_version": POLICY_VERSION, "candidates": drafts, "confidence_delta": 0,
        "next_cursor": claims[limit - 1]["id"] if len(claims) > limit else None,
        "evaluated_claims": len(drafts),
        "counter_evidence": {
            "covered": sum(row["counter_covered"] for row in drafts),
            "evaluated": sum(row["counter_evaluated"] for row in drafts),
            "complete": all(row["complete"] for row in drafts),
        },
    }


def _claim_preview(conn, bank, claim, revision):
    rows = conn.execute(
        """SELECT ce.evidence_ref, ce.role AS role, e.root_source_id, e.validation_state, e.provenance_status,
                  e.metadata_json,
                  EXISTS(SELECT 1 FROM memory_relations r
                         WHERE r.to_id=e.legacy_memory_id AND r.relation='depends_on' AND r.deleted_at IS NULL) AS dependency,
                  EXISTS(SELECT 1 FROM goal_plans p JOIN goals g ON p.goal_id=g.id
                         WHERE g.bank_id=e.bank_id AND g.status='active'
                           AND p.status NOT IN ('cancelled','completed','archived','rejected')
                           AND EXISTS(SELECT 1 FROM json_each(p.depends_on_json) d
                                      WHERE d.value=e.legacy_memory_id OR d.value=e.id)) AS goal_relevance
           FROM claim_evidence ce LEFT JOIN evidences e ON e.id=ce.evidence_ref AND e.bank_id=?
           WHERE ce.claim_id=? ORDER BY ce.evidence_ref, ce.role LIMIT ?""",
        (bank, claim, MAX_EVIDENCE + 1),
    ).fetchall()
    counter = {row["evidence_ref"] for row in rows if row["role"] in {"counter", "contradicts", "refutes"}}
    base = {"claim_id": claim, "revision": revision, "counter_evaluated": len(counter), "confidence_delta": 0}
    if len(rows) > MAX_EVIDENCE or any(
        not row["root_source_id"] or row["validation_state"] in {None, "invalid", "invalidated", "revoked", "withdrawn", "rejected", "expired"}
        or row["provenance_status"] in {"revoked", "withdrawn"} for row in rows
    ):
        return {**base, "state": "DEFER", "reason": "incomplete_evidence", "complete": False,
                "counter_covered": 0, "groups": []}

    groups = {}
    for row in rows:
        root = row["root_source_id"]
        group = groups.setdefault(root, {"source_root_id": root, "support": set(), "counter": set(),
                                         "other": set(), "tags": set()})
        ref, role = row["evidence_ref"], row["role"]
        bucket = "counter" if ref in counter else "support" if role in {"support", "supports"} else "other"
        group[bucket].add(ref)
        try:
            data = json.loads(row["metadata_json"] or "{}")
        except json.JSONDecodeError:
            data = {}
        tags = group["tags"]
        if bucket == "counter":
            tags.add(ReplayTag.CONFLICT)
        if revision == 1:
            tags.add(ReplayTag.NOVELTY)
        if row["validation_state"] != "verified":
            tags.add(ReplayTag.INCOMPLETE)
        if row["goal_relevance"]:
            tags.add(ReplayTag.GOAL_RELEVANCE)
        if row["dependency"]:
            tags.add(ReplayTag.DEPENDENCY)
        if isinstance(data, dict):
            if data.get("explicit_correction") is True:
                tags.add(ReplayTag.CORRECTION)
            if isinstance(data.get("prediction_outcome"), dict):
                tags.add(ReplayTag.OUTCOME)
    if not groups:
        return {**base, "state": "DEFER", "reason": "no_evidence", "complete": True,
                "counter_covered": 0, "groups": []}

    if sum(bool(group["support"]) and not group["counter"] for group in groups.values()) >= 2:
        for group in groups.values():
            if group["support"] and not group["counter"]:
                group["tags"].add(ReplayTag.GENERALIZATION)
    jobs = [ReplayJob(root, revision, root, frozenset(group["tags"])) for root, group in groups.items()]
    count = len(jobs)
    result = replay(
        jobs, ReplayPolicy(POLICY_VERSION, {ReplayTag.CONFLICT: 1}, 0, 0, True, count, count, count, 1, 1, 1),
        visible=lambda job: job.ref in groups, lease_current=lambda: True,
        executor=lambda job: ReplayDraft(job.ref, "counterevidence" if ReplayTag.CONFLICT in job.tags else "source_group"),
    )
    if len(result.drafts) != count:
        return {**base, "state": "DEFER", "reason": result.stop_reason, "complete": False,
                "counter_covered": 0, "groups": []}
    ordered = [
        {key: sorted(value) if isinstance(value, set) else value for key, value in groups[draft.source].items()}
        for draft in result.drafts
    ]
    return {**base, "state": "Candidate", "reason": "review_counterevidence" if counter else "source_groups",
            "complete": True, "counter_covered": len(counter), "groups": ordered}


def preview_correction(db, bank, claim_id, *, explicit):
    if explicit is not True:
        raise ValueError("explicit_correction_required")
    with read_snapshot(db) as conn:
        row = conn.execute("SELECT version FROM claims WHERE bank_id=? AND id=?", (bank, claim_id)).fetchone()
        if row is None:
            raise ValueError("unknown_claim")
    review = prediction_review(correction=True)
    return {**asdict(review), "claim_id": claim_id, "revision": row["version"],
            "status": "NeedsReview", "confidence_delta": 0, "approval_required": True}


def preview_schema(db, bank, claim_id, *, target, entity_compatible, time_compatible,
                   novel, applicability_changed, loss_notes, samples=()):
    from cognitive_memory.cognition.change_detect import classify_series

    with read_snapshot(db) as conn:
        claim = conn.execute("SELECT version FROM claims WHERE bank_id=? AND id=?", (bank, claim_id)).fetchone()
        if claim is None:
            raise ValueError("unknown_claim")
        data = _claim_preview(conn, bank, claim_id, claim["version"])
        schema = conn.execute(
            """SELECT version FROM cognitive_schemas WHERE id=? AND state NOT IN ('ARCHIVED','REVOKED')
               AND json_extract(payload_json,'$.bank_id')=?""", (target, bank),
        ).fetchone() if target else None
    groups = data["groups"]
    support = frozenset(row["source_root_id"] for row in groups if row["support"])
    counter = frozenset(row["source_root_id"] for row in groups if row["counter"])
    refs = tuple(sorted({ref for row in groups for key in ("support", "counter", "other") for ref in row[key]}))
    signal = classify_series(samples)
    proposal = schema_route(
        target=target, entity_compatible=entity_compatible, time_compatible=time_compatible,
        novel=novel if data["complete"] else None, applicability_changed=applicability_changed,
        support=support, counter=counter, refs=refs, min_support=2, loss_notes=tuple(loss_notes),
    )
    # A review can retain observations from a cycle or context switch without merging them.
    receipt = asdict(proposal)
    if target and schema is None:
        receipt.update(route="DEFER", reason="unavailable_schema_revision")
    receipt["target_revision"] = schema["version"] if schema else None
    if signal["signal"] in {"periodic", "context_switch"}:
        receipt.update(route="DEFER", reason=signal["signal"])
    receipt["loss_notes"] = tuple(loss_notes) or ("No source evidence is removed by this preview.",)
    return {**receipt, "signal": signal, "status": "proposed", "approval_required": True,
            "confidence_delta": 0, "claim_revision": claim["version"]}


def preview_prediction_error(db, bank, prediction_id, observation_id):
    """Score a sealed probability against a later, matching source observation."""
    from cognitive_memory.cognition.policy import load_cognition_policy
    from cognitive_memory.prediction.loop import score_error

    with read_snapshot(db) as conn:
        row = conn.execute("SELECT body_json FROM cognition_predictions WHERE bank_id=? AND id=?",
                           (bank, prediction_id)).fetchone()
        obs = conn.execute(
            """SELECT metadata_json,occurred_at FROM observations WHERE id=? AND json_valid(metadata_json)
               AND json_extract(metadata_json,'$.bank_id')=?""", (observation_id, bank),
        ).fetchone()
        if row is None or obs is None:
            raise ValueError("prediction_or_observation_unavailable")
        prediction = json.loads(row["body_json"])
        reported = json.loads(obs["metadata_json"]).get("prediction_outcome")
    receipt = {"prediction_id": prediction_id, "observation_id": observation_id, "status": "DEFER",
               "confidence_delta": 0, "error": None, "approval_required": True}
    if not isinstance(reported, dict) or reported.get("prediction_id") != prediction_id or prediction.get("sealed") is not True:
        return {**receipt, "reason": "unmatched_outcome"}
    probability, value = prediction.get("probability"), reported.get("value")
    if type(probability) not in {int, float} or not 0 <= probability <= 1 or type(value) is not bool or not prediction.get("calibration_version"):
        return {**receipt, "reason": "uncalibrated_outcome"}
    try:
        source_time = datetime.fromisoformat((obs["occurred_at"] or "").replace("Z", "+00:00"))
        prediction_time = datetime.fromisoformat(prediction["registered_at"].replace("Z", "+00:00"))
        later = bool(source_time.tzinfo and prediction_time.tzinfo and source_time > prediction_time)
    except (AttributeError, KeyError, ValueError):
        later = False
    if not later:
        return {**receipt, "reason": "outcome_time_unavailable"}
    threshold = float(load_cognition_policy()["schedule"]["severe_error_at"])
    score = score_error(prediction, {"value": value, "severe_at": threshold})
    return {**receipt, "error": score["error"], "threshold": threshold,
            "reason": "prediction_error" if score["severe"] else "below_threshold",
            "status": "NeedsReview" if score["severe"] else "DEFER"}
