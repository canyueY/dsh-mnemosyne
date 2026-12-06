"""Explicit Policy IR registration, approval, and deployment bindings."""
from datetime import datetime, timezone
import json
import re

from cognitive_memory.governance import write_permits as ledger
from cognitive_memory.identity.grants import read_grant_on_connection
from cognitive_memory.strategy.policy_compiler import canonical, digest
from cognitive_memory.strategy.policy_ir import PolicyArtifact
from cognitive_memory.strategy.policy_verify import verify_policy

OPERATIONS = frozenset({"policy.approve", "policy.deploy", "policy.execute"})
_PREVIOUS = {"policy.approve": "verified_static", "policy.deploy": "approved", "policy.execute": "deployed"}


def now():
    return datetime.now(timezone.utc)


def normalize(operation, payload):
    required = {"sha256", "confirmed", "conditions", "choice_id"} if operation == "policy.execute" else {"sha256", "confirmed"}
    if set(payload) != required or payload.get("confirmed") is not True:
        raise ledger.PermitError("explicit_policy_confirmation_required")
    sha = payload["sha256"]
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ledger.PermitError("invalid_policy_digest")
    if operation == "policy.execute":
        conditions = payload["conditions"]
        if not isinstance(conditions, list) or len(conditions) > 32 or any(
            not isinstance(item, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}", item)
            for item in conditions
        ):
            raise ledger.PermitError("invalid_policy_conditions")
        choice = payload["choice_id"]
        if choice is not None and (not isinstance(choice, str) or not re.fullmatch(r"wpchoice_[0-9a-f]{64}", choice)):
            raise ledger.PermitError("invalid_choice_id")
        return {**payload, "conditions": sorted(set(conditions))}
    return dict(payload)


def register_artifact(db, artifact):
    verified = verify_policy(artifact)
    if verified["status"] != "verified_static":
        return verified
    ir = artifact.body.ir
    ref = "wpir_" + artifact.sha256
    with db.transaction() as conn:
        if conn.execute("SELECT 1 FROM memory_banks WHERE id=?", (ir.bank_id,)).fetchone() is None:
            raise ledger.PermitError("target_scope_unbound")
        row = conn.execute("SELECT * FROM cognition_runs WHERE id=?", (ref,)).fetchone()
        if row is None:
            body = {"format": "wp07.policy.v1", "phase": "verified_static",
                    "artifact": artifact.model_dump(mode="json"), "approval": None, "deployment": None, "execution": None}
            conn.execute(
                "INSERT INTO cognition_runs(id,bank_id,revision,body_json,created_at) VALUES(?,?,1,?,?)",
                (ref, ir.bank_id, canonical(body), now().isoformat()),
            )
        else:
            body, _ = decode(row, ref)
    return {"ok": True, "artifact_id": ref, "sha256": artifact.sha256, "phase": body["phase"],
            "execution_completed": body["execution"] is not None}


def decode(row, ref):
    try:
        if row is None or not ref.startswith("wpir_"):
            raise ValueError
        body = json.loads(row["body_json"])
        artifact = PolicyArtifact.model_validate(body["artifact"])
        if (body["format"] != "wp07.policy.v1" or ref != "wpir_" + artifact.sha256 or row["bank_id"] != artifact.body.ir.bank_id
                or verify_policy(artifact)["status"] != "verified_static"):
            raise ValueError
        return body, artifact
    except (ValueError, TypeError, KeyError) as exc:
        raise ledger.PermitError("target_unavailable") from exc


def load(conn, ref):
    row = conn.execute("SELECT * FROM cognition_runs WHERE id=?", (ref,)).fetchone()
    body, artifact = decode(row, ref)
    return row, body, artifact


def intent_snapshot(conn, ref):
    row, _, _ = load(conn, ref)
    return row["bank_id"], digest(dict(row))


def scope_allowed(grant, scope):
    if not grant or not grant.is_active() or scope.bank not in grant.banks or "memory.write" not in grant.permissions:
        return False
    expected = {"subject": scope.subject, "bank_id": scope.bank, "context": dict(scope.context)}
    entries = grant.consent.get("ccp_scopes")
    return grant.consent.get("user_consent") is True and isinstance(entries, list) and any(
        isinstance(entry, dict) and all(entry.get(k) == v for k, v in expected.items())
        and isinstance(entry.get("domains"), list) and "WCD" in entry["domains"] for entry in entries
    )


def sponsor(conn, access, operation, ref, payload):
    row, body, artifact = load(conn, ref)
    ir = artifact.body.ir
    if body["phase"] != _PREVIOUS[operation] or payload["sha256"] != artifact.sha256:
        raise ledger.PermitError("policy_stage_or_digest_mismatch")
    if now() >= ir.valid_until:
        raise ledger.PermitError("artifact_expired")
    if operation == "policy.execute":
        if not artifact.body.effect_manifest:
            raise ledger.PermitError("artifact_has_no_executable_effects")
        if payload["choice_id"] is not None:
            choice = conn.execute(
                "SELECT body_json FROM cognition_runs WHERE id=? AND bank_id=?", (payload["choice_id"], row["bank_id"]),
            ).fetchone()
            if choice is None or json.loads(choice[0])["selection"]["selected_action"] != ref:
                raise ledger.PermitError("choice_effect_mismatch")
    grant = ledger._authorize(conn, access, row["bank_id"])
    if not scope_allowed(grant, ir.scope()):
        raise ledger.PermitError("grant_denied")
    for metadata in (body["approval"], body["deployment"]):
        if metadata is not None and (metadata["grant_id"], metadata["grant_revision"]) != (grant.id, grant.revision):
            raise ledger.PermitError("grant_denied")
    return grant


def _binding(grant, artifact, permit_id):
    return {"grant_id": grant.id, "grant_revision": grant.revision,
            "sha256": artifact.sha256, "permit_id": permit_id, "at": now().isoformat()}


def transition(service, access, permit, *, operation, ref, payload, request_id=None):
    """Apply only inside the shared Permit transaction; no external action brokers."""
    from cognitive_memory.governance import governed_operations

    def apply():
        with service.db.transaction() as conn:
            grant = sponsor(conn, access, operation, ref, payload)
            row, state, artifact = load(conn, ref)
            if operation == "policy.approve":
                state["approval"] = _binding(grant, artifact, permit.permit_id)
                state["phase"] = "approved"
            elif operation == "policy.deploy":
                state["deployment"] = _binding(grant, artifact, permit.permit_id)
                state["phase"] = "deployed"
            else:
                from cognitive_memory.strategy.policy_executor import execute_effects
                state["execution"] = execute_effects(service.db, conn, artifact, ref, grant, payload["conditions"], request_id, at=now())
                state["execution"]["binding"] = _binding(grant, artifact, permit.permit_id)
                state["execution"]["choice_id"] = payload["choice_id"]
                state["phase"] = "executed"
            conn.execute("UPDATE cognition_runs SET revision=revision+1,body_json=? WHERE id=? AND revision=?",
                         (canonical(state), ref, row["revision"]))
            return {"ok": True, "phase": state["phase"], "plan_id": ref, "execution": state["execution"]}

    return governed_operations.execute(service, access=access, permit=permit, operation=operation,
                                       target=ref, payload=payload, mutate=apply)


def reminder_authorized(conn, scope, payload):
    grant = read_grant_on_connection(conn, payload["grant_id"])
    return scope_allowed(grant, scope) and grant.revision == payload["grant_revision"]
