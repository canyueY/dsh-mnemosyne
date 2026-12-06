"""Static, fail-closed verification of artifacts from either host."""
from datetime import timedelta
import secrets

from cognitive_memory.cognition.cross_domain_gate import evaluate_gate
from cognitive_memory.cognition.domain_router import route_domain
from cognitive_memory.strategy.policy_compiler import compile_policy

_ALLOWED_EFFECTS = {"reminder": "reminder.schedule", "procedure": "checkpoint.create"}


def verify_policy(artifact):
    ir = artifact.body.ir
    try:
        expected = compile_policy(ir)
    except (ValueError, OverflowError):
        return {"status": "rejected", "reason": "invalid_procedure"}
    if not secrets.compare_digest(expected.sha256, artifact.sha256) or expected.body != artifact.body:
        return {"status": "rejected", "reason": "artifact_integrity"}
    source = route_domain(ir.scope(), bank_id=ir.bank_id, task_id=ir.task_id)
    if ir.domain != "WCD" or source != "WCD":
        return {"status": "rejected", "reason": "wcd_scope_required"}
    manifest = {entry.effect_id: entry for entry in artifact.body.effect_manifest}
    actions = [step.action for step in ir.steps if step.action is not None]
    if (len(manifest) != len(artifact.body.effect_manifest) or len(manifest) != len(actions)
            or {action.effect_id: action for action in actions} != manifest or len({action.target_id for action in actions}) != len(actions)):
        return {"status": "rejected", "reason": "effect_manifest_mismatch"}
    for effect in actions:
        if _ALLOWED_EFFECTS.get(ir.kind) != effect.operation:
            return {"status": "rejected", "reason": "effect_operation_denied"}
        gate = evaluate_gate(source=source, target=effect.domain, operation="write", kind="expression",
                             scope=ir.scope(), authorized=effect.bank_id == ir.bank_id)
        if not gate.allowed:
            return {"status": "rejected", "reason": gate.code}
        if effect.operation == "reminder.schedule":
            if (effect.due_at is None or effect.expires_at is None or not effect.due_at < effect.expires_at
                    or effect.expires_at - effect.due_at > timedelta(days=30)
                    or effect.due_at >= ir.valid_until):
                return {"status": "rejected", "reason": "reminder_timing"}
        elif effect.due_at is not None or effect.expires_at is not None:
            return {"status": "rejected", "reason": "unexpected_effect_timing"}
    return {"status": "verified_static", "sha256": artifact.sha256, "effects": len(actions),
            "manual_approval_required": True, "deploy_allowed": False, "execution_completed": False}
